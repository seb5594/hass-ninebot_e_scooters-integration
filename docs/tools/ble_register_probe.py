#!/usr/bin/env python3
"""Read a Ninebot scooter's registers over a bare LE link, for reverse engineering.

Runs a minimal LE central on the HCI *user channel*: BlueZ is bypassed, so no
SMP pairing is ever started. That is how the E2 Pro was read (BlueZ's
HID-over-GATT plugin makes it drop every normal connection). The adapter is
powered off through BlueZ's D-Bus API for the duration and powered on again
at the end; Home Assistant's Bluetooth watchdog recovers by itself.

What it does, in order:
  1. connect to --address and enable notifications on the Nordic UART service;
  2. 0x5B on the handshake board, then either log in with --password-file
     (0x5D, no button press) or pair (0x5C, short press of the power button)
     and save the new session password to --password-file with mode 0600;
  3. probe which boards answer;
  4. for each --write INDEX=VALUE, write one ESC word with an acknowledged
     write (0x02), but only while the speed register reads 0, then read it
     back;
  5. with --poll, read a register map the way the integration's first poll
     does, decoded by the integration's own code, and time it;
  6. read every register 0x00-0xFF of the boards given with --dump, 16 words
     at a time.

Without --write, only reads are sent after the handshake. The dashboard (0x21) is never
dumped unless --dump names it: its "registers" are raw memory that holds the
session password in clear text. Never publish a dump of it.

Requirements: Linux, root (or CAP_NET_ADMIN), Python 3.12+, dbus-fast, and
this repository (the crypto comes from custom_components/). In a Home
Assistant container:

    docker exec -i homeassistant python3 -u - --address E0:6A:14:xx:xx:xx \\
        --name "E2 Pro 1234" --password-file /tmp/e2.key \\
        --package /config/custom_components/ninebot_e_scooters < ble_register_probe.py

Pairing replaces the password the vendor app uses; the app has to pair again
afterwards. Ask the scooter's owner before running it.
"""

from __future__ import annotations

import argparse
import asyncio
import importlib.util
import os
from pathlib import Path
import socket
import struct
import sys
import time

NUS_SERVICE = "6e400001-b5a3-f393-e0a9-e50e24dcca9e"
NUS_NOTIFY = "6e400003-b5a3-f393-e0a9-e50e24dcca9e"
NUS_WRITE = "6e400002-b5a3-f393-e0a9-e50e24dcca9e"
PROBE_BOARDS = (0x20, 0x21, 0x22, 0x23, 0x24, 0x25, 0x01, 0x02, 0x04, 0x05, 0x06, 0x07, 0x09, 0x0D, 0x11, 0x16)
ATT_CID, SIGNAL_CID, SMP_CID = 4, 5, 6
START = time.monotonic()


def log(*parts: object) -> None:
    print(f"{time.monotonic() - START:7.3f}", *parts, flush=True)


def load_ninebot(package: Path):
    """Import the integration's protocols package without Home Assistant."""
    base = package / "protocols"
    spec = importlib.util.spec_from_file_location("nbproto", base / "__init__.py",
                                                  submodule_search_locations=[str(base)])
    module = importlib.util.module_from_spec(spec)
    sys.modules["nbproto"] = module
    spec.loader.exec_module(module)
    import nbproto.ninebot.crypto
    import nbproto.ninebot.packet
    import nbproto.ninebot.registers
    return nbproto.ninebot.crypto, nbproto.ninebot.packet, nbproto.ninebot.registers


async def set_powered(adapter: str, powered: bool) -> None:
    from dbus_fast import BusType, Message, Variant
    from dbus_fast.aio import MessageBus

    bus = await MessageBus(bus_type=BusType.SYSTEM).connect()
    try:
        for _ in range(20):
            reply = await bus.call(Message(
                destination="org.bluez", path=f"/org/bluez/{adapter}",
                interface="org.freedesktop.DBus.Properties", member="Set", signature="ssv",
                body=["org.bluez.Adapter1", "Powered", Variant("b", powered)]))
            if reply.error_name is None:
                log("adapter powered", powered)
                return
            log("adapter power", powered, reply.error_name)
            await asyncio.sleep(1)
    finally:
        bus.disconnect()


def uuid_of(raw: bytes) -> str:
    if len(raw) == 2:
        return f"{int.from_bytes(raw, 'little'):04x}"
    text = raw[::-1].hex()
    return f"{text[:8]}-{text[8:12]}-{text[12:16]}-{text[16:20]}-{text[20:]}"


class Central:
    """Just enough HCI, L2CAP and ATT for one GATT client link."""

    def __init__(self, sock: socket.socket) -> None:
        self.sock = sock
        self.handle: int | None = None
        self.disconnect_reason: int | None = None
        self.partial = b""

    def command(self, opcode: int, params: bytes = b"") -> None:
        self.sock.send(struct.pack("<BHB", 1, opcode, len(params)) + params)

    def l2cap(self, cid: int, payload: bytes) -> None:
        frame = struct.pack("<HH", len(payload), cid) + payload
        self.sock.send(struct.pack("<BHH", 2, self.handle, len(frame)) + frame)

    def att(self, pdu: bytes) -> None:
        self.l2cap(ATT_CID, pdu)

    def pump(self, until, timeout: float):
        end = time.monotonic() + timeout
        while time.monotonic() < end and self.disconnect_reason is None:
            self.sock.settimeout(max(0.01, end - time.monotonic()))
            try:
                packet = self.sock.recv(4096)
            except socket.timeout:
                break
            event = self._handle(packet)
            if event is not None and until(event):
                return event
        return None

    def _handle(self, packet: bytes):
        if packet[0] == 4:
            code, params = packet[1], packet[3:]
            if code == 0x0E:
                return ("complete", struct.unpack_from("<H", params, 1)[0], params[3:])
            if code == 0x0F:
                return ("status", struct.unpack_from("<H", params, 2)[0], params[0])
            if code == 0x05:
                self.disconnect_reason = params[3]
                log(f"disconnected, reason {params[3]:#04x}")
                return ("disconnected",)
            if code == 0x3E and params[0] in (0x01, 0x0A):
                return ("connected", params[1], struct.unpack_from("<H", params, 2)[0])
            return None
        if packet[0] != 2:
            return None
        flags_handle, length = struct.unpack_from("<HH", packet, 1)
        data = packet[5:5 + length]
        self.partial = self.partial + data if (flags_handle >> 12) & 3 == 1 else data
        if len(self.partial) < 4:
            return None
        size, cid = struct.unpack_from("<HH", self.partial)
        if len(self.partial) - 4 < size:
            return None
        payload = self.partial[4:4 + size]
        if cid == SMP_CID:
            log("scooter asked for SMP, refused:", payload.hex(" "))
            self.l2cap(SMP_CID, bytes([0x05, 0x05]))  # Pairing Failed: pairing not supported
        elif cid == SIGNAL_CID and payload[0] == 0x12:
            self.l2cap(SIGNAL_CID, bytes([0x13, payload[1], 2, 0, 0, 0]))  # accept parameter update
        elif cid == ATT_CID:
            return self._on_att(payload)
        return None

    def _on_att(self, pdu: bytes):
        opcode = pdu[0]
        if opcode in (0x1B, 0x1D):
            if opcode == 0x1D:
                self.att(b"\x1e")
            return ("notification", struct.unpack_from("<H", pdu, 1)[0], pdu[3:])
        if opcode == 0x02:
            self.att(b"\x03" + struct.pack("<H", 23))
            return None
        if opcode in (0x04, 0x06, 0x08, 0x0A, 0x0C, 0x10, 0x12, 0x18):
            handle = struct.unpack_from("<H", pdu, 1)[0] if len(pdu) >= 3 else 0
            self.att(bytes([0x01, opcode]) + struct.pack("<H", handle) + b"\x0a")
            return None
        return ("att", opcode, pdu)

    def request(self, pdu: bytes, timeout: float = 3.0):
        self.att(pdu)
        return self.pump(lambda event: event[0] in ("att", "disconnected"), timeout)

    def characteristics(self) -> dict[str, tuple[int, int]]:
        """UUID -> (value handle, CCCD handle guess) for the whole database."""
        found, start = [], 1
        while start <= 0xFFFF:
            reply = self.request(b"\x08" + struct.pack("<HH", start, 0xFFFF) + b"\x03\x28")
            if not reply or reply[0] != "att" or reply[1] != 0x09:
                break
            pdu = reply[2]
            size = pdu[1]
            for offset in range(2, len(pdu), size):
                entry = pdu[offset:offset + size]
                declaration = struct.unpack_from("<H", entry)[0]
                value_handle = struct.unpack_from("<H", entry, 3)[0]
                found.append((uuid_of(entry[5:]), value_handle))
                start = declaration + 1
        return {uuid: (handle, handle + 1) for uuid, handle in found}


def connect(address: str) -> Central | None:
    sock = socket.socket(socket.AF_BLUETOOTH, socket.SOCK_RAW, socket.BTPROTO_HCI)
    for _ in range(10):
        try:
            sock.bind((0, socket.HCI_CHANNEL_USER))
            break
        except OSError as err:
            log("waiting for the adapter:", err)
            time.sleep(1)
    else:
        return None
    central = Central(sock)
    central.command(0x0C03)  # reset
    central.pump(lambda event: event[0] == "complete" and event[1] == 0x0C03, 5)
    central.command(0x0C01, bytes.fromhex("fffffbff07f8bf3d"))  # event mask
    central.pump(lambda event: event[0] == "complete", 2)
    peer = bytes.fromhex(address.replace(":", ""))[::-1]
    # LE Create Connection; scooters use a random static address (type 1).
    central.command(0x200D, struct.pack("<HHBB6sBHHHHHH", 0x60, 0x60, 0, 1, peer, 0, 0x18, 0x28, 0, 0x1F4, 0, 0))
    central.pump(lambda event: event[0] == "status", 2)
    event = central.pump(lambda event: event[0] == "connected", 20)
    if not event or event[1] != 0:
        log("no connection:", event)
        central.command(0x200E)  # cancel
        return None
    central.handle = event[2]
    return central


class Link:
    """Encrypted 5A A5 frames over the Nordic UART characteristics."""

    def __init__(self, central: Central, crypto, write_handle: int, notify_handle: int) -> None:
        self.central, self.crypto = central, crypto
        self.write_handle, self.notify_handle = write_handle, notify_handle
        self.buffer = b""

    def send(self, logical: bytes) -> None:
        wire = self.crypto.encrypt(logical)
        for start in range(0, len(wire), 20):
            self.central.att(b"\x52" + struct.pack("<H", self.write_handle) + wire[start:start + 20])

    def receive(self, seconds: float, wanted=None) -> list[bytes]:
        frames, end = [], time.monotonic() + seconds
        while time.monotonic() < end and self.central.disconnect_reason is None:
            event = self.central.pump(lambda event: event[0] == "notification", end - time.monotonic())
            if not event or event[1] != self.notify_handle:
                continue
            self.buffer += event[2]
            while (start := self.buffer.find(b"\x5a\xa5")) >= 0:
                self.buffer = self.buffer[start:]
                if len(self.buffer) < 3 or len(self.buffer) < self.buffer[2] + 13:
                    break
                size = self.buffer[2] + 13
                raw, self.buffer = self.buffer[:size], self.buffer[size:]
                logical = self.crypto.decrypt(raw)
                if logical is None:
                    log("  frame not readable:", self.crypto.last_rejection_reason)
                    continue
                frames.append(logical)
                if wanted and wanted(logical):
                    return frames
            else:
                self.buffer = b""
        return frames


ESC = 0x20
SPEED_REGISTER = 0x26
# Bit 0x0002 is set while the scooter is locked.
STATUS_REGISTER = 0x1D
# Serial and BLE pairing code: never written by this tool.
PROTECTED_REGISTERS = range(0x10, 0x1A)


def word(data: bytes | None) -> str:
    return "none" if data is None else f"{int.from_bytes(data[:2], 'little'):#06x}"


def write_request(text: str) -> tuple[int, int]:
    index, value = (int(part, 0) for part in text.split("="))
    if index in PROTECTED_REGISTERS or not 0 <= index <= 0xFF or not 0 <= value <= 0xFFFF:
        raise argparse.ArgumentTypeError(f"refusing to write {text}")
    return index, value


def poll_like_the_integration(read, packet_module, registers_module, map_name: str, host: int) -> None:
    """Read every register of a map as the integration's first poll does, and decode it."""
    from dataclasses import fields

    registers = getattr(registers_module, f"{map_name.upper()}_REGISTERS")
    data = registers_module.ScooterData()
    requests, missing, started = 0, [], time.monotonic()
    for spec in (*registers.core, *registers.optional):
        if registers.reads_whole_blocks:
            parts = [(spec.index, spec.words * 2)]
        else:
            parts = [(spec.index + offset, 2) for offset in range(spec.words)]
        block = b""
        for index, length in parts:
            requests += 1
            reply = read(spec.target, index, length)
            if reply is None or len(reply) != length:
                block = None
                break
            block += reply
        if block is None:
            missing.append(f"{int(spec.target):#04x}:{spec.index:#04x}")
            continue
        packet = packet_module.NinebotPacket(spec.target, host, packet_module.CMD_READ_ACK, spec.index, block)
        registers_module.apply_packet(data, packet, registers)
    log(f"poll: {requests} requests in {time.monotonic() - started:.1f} s, "
        f"unanswered: {' '.join(missing) or 'none'}")
    for field in fields(data):
        value = getattr(data, field.name)
        if value in (None, (), "") or field.name == "raw_packets":
            continue
        if field.name == "serial":
            value = f"{str(value)[:7]}xxxxxxx"
        log(f"  {field.name} = {value}")


def run(args: argparse.Namespace, crypto_module, packet_module, registers_module) -> None:
    Packet = packet_module.NinebotPacket
    central = connect(args.address)
    if central is None:
        return
    try:
        handles = central.characteristics()
        write_handle = handles[NUS_WRITE][0]
        notify_handle, cccd = handles[NUS_NOTIFY]
        central.request(b"\x12" + struct.pack("<H", cccd) + b"\x01\x00")
        crypto = crypto_module.NinebotCrypto(args.name)
        link = Link(central, crypto, write_handle, notify_handle)
        host, board = args.host, args.handshake_board

        link.send(Packet(host, board, 0x5B, 0, b"").pack())
        reply = link.receive(3, lambda frame: frame[5] == 0x5B)
        if not reply:
            log("no 0x5B reply: wrong name, host or handshake board")
            return
        init = reply[-1][7:]
        serial = init[16:30]
        log(f"0x5B idx {reply[-1][6]:#04x}: password stored={reply[-1][6] == 1}, serial {serial[:7].decode(errors='replace')}xxxxxxx")

        if args.password_file.exists():
            crypto.resume_with_password(bytes.fromhex(args.password_file.read_text().strip()))
        else:
            password = os.urandom(16)
            log("pairing: press the power button briefly")
            # One 0x5C every few seconds: answering each pending reply at once
            # floods the link, and the 0x5D after it then went unanswered.
            confirmed, end, sent_at = False, time.monotonic() + 60, 0.0
            while time.monotonic() < end and not confirmed:
                if time.monotonic() - sent_at >= 3:
                    link.send(Packet(host, board, 0x5C, 0, password).pack())
                    sent_at = time.monotonic()
                frames = link.receive(1.0, lambda frame: frame[5] == 0x5C and frame[6] == 1)
                confirmed = any(frame[5] == 0x5C and frame[6] == 1 for frame in frames)
            if not confirmed:
                log("no button press within a minute")
                return
            args.password_file.touch(mode=0o600)
            args.password_file.write_text(password.hex())
            log("password saved to", args.password_file)
        link.send(Packet(host, board, 0x5D, 0, serial).pack())
        if not any(frame[5] == 0x5D and frame[6] == 1 for frame in link.receive(3, lambda frame: frame[5] == 0x5D)):
            log("0x5D not confirmed")
            return
        # The dashboard sends frames of its own right after 0x5D; a read sent
        # into them goes unanswered, so let them pass first.
        for frame in link.receive(2):
            log("  unsolicited:", frame[3:7].hex(" "), frame[7:].hex(" "))
        log("session ready")

        def read(target: int, index: int, length: int) -> bytes | None:
            link.send(Packet(host, target, 0x01, index, bytes([length])).pack())
            frames = link.receive(1.2, lambda frame: frame[5] == 0x04 and frame[6] == index and frame[3] == target)
            replies = [frame[7:] for frame in frames if frame[5] == 0x04 and frame[6] == index and frame[3] == target]
            return replies[-1] if replies else None

        answering = [target for target in PROBE_BOARDS
                     if read(target, 0x10, 2) is not None or read(target, 0x10, 2) is not None]
        log("boards that answer:", " ".join(f"{target:#04x}" for target in answering))
        if answering == [board]:
            log("only the dashboard answers: the scooter is switched off (its Bluetooth stays on in standby)")
        if args.poll:
            if args.handshake_board not in answering or len(answering) > 1:
                poll_like_the_integration(read, packet_module, registers_module, args.poll, host)
        for index, value in args.write:
            if ESC not in answering:
                log("ESC silent: switch the scooter on before writing")
                break
            speed = read(ESC, SPEED_REGISTER, 2)
            if speed is None or int.from_bytes(speed[:2], "little", signed=True) != 0:
                log("not writing: speed unknown or not zero")
                break
            before = read(ESC, index, 2)
            link.send(Packet(host, ESC, args.write_command, index, value.to_bytes(2, "little")).pack())
            frames = link.receive(1.5, lambda frame: frame[5] == 0x05 and frame[3] == ESC)
            acks = [frame for frame in frames if frame[5] == 0x05 and frame[3] == ESC]
            ack = f"idx {acks[-1][6]:#04x} data {acks[-1][7:].hex()}" if acks else "no ack"
            time.sleep(0.5)
            after = read(ESC, index, 2)
            status = read(ESC, STATUS_REGISTER, 2)
            log(f"write {index:#04x} = {value:#06x}: before {word(before)}, ack {ack}, "
                f"after {word(after)}, status {word(status)}")
        for target in args.dump:
            if target not in answering:
                continue
            for base in range(0x00, 0x100, 0x10):
                data = read(target, base, 32)
                if data is None:
                    log(f"{target:#04x}:{base:#04x} no reply")
                    continue
                words = [int.from_bytes(data[i:i + 2], "little") for i in range(0, len(data) - 1, 2)]
                text = "".join(chr(b) if 32 <= b < 127 else "." for b in data)
                log(f"{target:#04x}:{base:#04x}", " ".join(f"{word:04x}" for word in words), "|", text)
    finally:
        if central.disconnect_reason is None:
            central.command(0x0406, struct.pack("<HB", central.handle, 0x13))
            central.pump(lambda event: event[0] == "disconnected", 3)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("--address", required=True, help="scooter Bluetooth address")
    parser.add_argument("--name", required=True, help="exact advertised name, without trailing NUL bytes")
    parser.add_argument("--password-file", type=Path, required=True,
                        help="session password (hex); created by pairing when missing")
    parser.add_argument("--package", type=Path,
                        help="the integration's folder (default: the one in this repository)")
    parser.add_argument("--adapter", default="hci0")
    parser.add_argument("--host", type=lambda value: int(value, 0), default=0x3E, help="0x3E phone, 0x3D PC")
    parser.add_argument("--handshake-board", type=lambda value: int(value, 0), default=0x21)
    parser.add_argument("--dump", type=lambda value: int(value, 0), nargs="*", default=[0x20],
                        help="boards to read 0x00-0xFF of (default: ESC 0x20 only)")
    parser.add_argument("--write", type=write_request, action="append", default=[],
                        metavar="INDEX=VALUE", help="ESC word to write while stationary, e.g. 0x75=2")
    parser.add_argument("--poll", choices=("classic", "vcu", "e2_pro"),
                        help="read a register map as the integration's first poll does and decode it")
    parser.add_argument("--write-command", type=lambda value: int(value, 0), choices=(0x02, 0x03),
                        default=0x02, help="0x02 acknowledged write (default), 0x03 write without reply")
    args = parser.parse_args()
    if args.package is None:
        args.package = Path(__file__).resolve().parents[2] / "custom_components" / "ninebot_e_scooters"

    # Loaded before the adapter goes down, so a wrong path costs no outage.
    crypto_module, packet_module, registers_module = load_ninebot(args.package)

    async def with_adapter_released() -> None:
        await set_powered(args.adapter, False)
        await asyncio.sleep(1)
        try:
            await asyncio.to_thread(run, args, crypto_module, packet_module, registers_module)
        finally:
            await asyncio.sleep(2)
            await set_powered(args.adapter, True)

    asyncio.run(with_adapter_released())


if __name__ == "__main__":
    main()
