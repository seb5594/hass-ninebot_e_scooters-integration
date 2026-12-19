# Ninebot E2 Pro: reverse-engineering notes

Working notes for adding the E2 Pro. Facts are marked with where they come
from. Addresses and the serial are partly redacted, as in issue #18.

Base protocol reference: [NINEBOT_ES_PROTOCOL.md](NINEBOT_ES_PROTOCOL.md).

## Summary (confirmed on hardware, 2026-12-19)

- The E2 Pro speaks the **chained AES crypto** of `protocols/ninebot/crypto.py`
  (not the XOR scheme the vendor device table suggests), with the handshake on
  the dashboard board `0x21` and the phone host `0x3E`.
- Once authenticated, the ESC at `0x20` answers the **classic ES register map**
  (battery, voltage, odometer, range, temperatures, quick block `0xB0`).
  The battery board answers at `0x07` with the VCU generation's layout
  (capacity, cycles, current, temperatures, cell voltages, lifetime totals),
  but only while the scooter is switched on.
- **On a host with a local BlueZ adapter it can never connect**: the scooter
  exposes HID over GATT, BlueZ's input plugin raises the link security right
  after connecting, the scooter refuses every pairing request, and the kernel
  drops the link. This is the cause of every failure in issue #18, not the
  protocol.

## Advertisement

| Field | Value |
| --- | --- |
| Local name | `E2 Pro 0776`, padded with three `\x00` bytes. The four digits are the last four of the serial |
| Address type | random (static) |
| Manufacturer ID | `0x424E` (16974, bytes "NB") |
| Manufacturer data | `8d 02 00 00 00 70` (identical on two scooters) |
| Service UUIDs | `6e400001-b5a3-f393-e0a9-e50e24dcca9e` (Nordic UART) |
| Appearance | 961 (`0x03C1`, HID keyboard) |

- byte 0 `0x8D` = 141, the vendor app's hardware ID for the "eKickScooter E2
  Pro". E2 / E2 Plus is 125 (`0x7D`). Bytes 1–5: unknown.
- The integration's name matchers (`Ninebot*`, `NBScooter*`, `Segway*`,
  `MIScooter*`) miss this name; only manufacturer ID `0x424E` matches.
  "Manufacturer `0x424E` with first byte `0x8D`" identifies the model.
- Serial format: `N2ADA25xxxxxxx` (14 ASCII characters).

## GATT database (full discovery over a raw ATT link)

| Handles | Service | Notes |
| --- | --- | --- |
| `0x0001`–`0x000B` | `1800` Generic Access | `2a00` name readable: `E2 Pro 0776\0\0\0` |
| `0x000C`–`0x000F` | `1801` Generic Attribute | Service Changed `0x000E`, CCCD `0x000F` |
| `0x0033`–`0x0035` | `180a` Device Information | PnP ID `0x0035` = `01 f7 04 34 12 10 01` (SIG source, vendor `0x04F7`, product `0x1234`, version `0x0110`) |
| `0x0036`–`0x0051` | `1812` HID over GATT | Protocol mode, 4 reports, report map `0x0048`, boot report `0x004A`, HID info `0x004F`, control point `0x0051`. Reads return ATT error `0x05` (insufficient authentication) |
| `0x0052`–`0x0058` | `a6ed0801-d344-460a-8075-b9e8ec90d71b` | `a6ed0802` notify (value `0x0054`, CCCD `0x0055`); `a6ed0803` write + indicate (value `0x0057`, CCCD `0x0058`). Purpose unknown, silent so far |
| `0x0059`–`0x005E` | `6e400001` Nordic UART | RX `6e400003` notify (value `0x005B`, CCCD `0x005C`); TX `6e400002` write / write without response (value `0x005E`) |

## Why the integration fails on BlueZ (HCI capture)

```text
+0.000 LE Connection Complete
+0.010 host -> SMP Pairing Request 01 03 00 28 10 08 0a   (IO NoInputNoOutput, no bonding)
+0.100 scooter -> SMP Pairing Failed 05 08                (unspecified reason)
+0.100 host -> HCI Disconnect reason 0x05                 (authentication failure)
```

With the adapter pairable the request carries bonding (`01 03 00 29 10 0d 0f`)
and is refused the same way. The scooter beeps twice on each refusal.

- The request comes from BlueZ's HID-over-GATT plugin (`LEAutoSecurity`,
  default on). With a cached GATT database it fires ~10 ms after connecting;
  without a cache it fires right after service discovery.
- bleak then reports `failed to discover services, device disconnected`,
  `Not connected`, `Failed to register notify session` or
  `Failed to initiate write`, depending on the phase that was running.
- A link that the kernel dropped this way can stay `Connected: true` on
  D-Bus; `Disconnect` and `RemoveDevice` then hang. Powering the adapter off
  and on cleared it.
- Without SMP (HCI user channel, own minimal central) the link is stable for
  as long as wanted.

Possible fixes, to evaluate: `LEAutoSecurity=false` in BlueZ's `input.conf`
(host setting, not reachable from an integration); an ESPHome Bluetooth proxy
in active mode (it never starts pairing on its own); finding whether the
scooter accepts bonding after some command (the vendor list has `0x6E` "HID
bond").

## Handshake (confirmed)

Library: `protocols/ninebot/crypto.py`, name `"E2 Pro 0776"`, host `0x3E`,
board `0x21`.

1. `0x5B` with counter 0 (key = SHA1(name | firmware seed)). Reply
   `21 → 3E 5B idx 01`, 30 bytes: 16-byte challenge **all zeros**, then the
   14-byte serial. `idx 01` = a session password is already stored.
   Boards `0x04`, `0x20`, `0x01` do not answer.
2. `0x5C` with a new 16-byte password: replies `idx 00` (pending) until the
   power button is pressed briefly, then `idx 01`. Send it once and poll
   slowly; resending on every pending reply floods the link and the
   following `0x5D` went unanswered.
3. With a stored password: new link, `0x5B`, then
   `resume_with_password(password)`, then `0x5D` with the serial → reply
   `idx 01`. No button press needed.

Right after `0x5D` the scooter sent two frames on its own: counter 4
(rejected by `decrypt` as a replay, since the host counter was already 4) and
`21 → 3E cmd 0x21 idx 00 data 02 4d 01 00`. Meaning unknown. The serial read
sent at the same moment got no reply of its own; probably the reply was the
rejected frame. The shared send/receive counter in `NinebotCrypto` needs a
look.

## Registers read (ESC `0x20`, after authentication)

Scooter parked, switched on for ~5 minutes.

| Index | Raw | Meaning (ES map) |
| --- | --- | --- |
| `0x1A` | `0x012B` | ESC firmware |
| `0x1B`–`0x1D` | `0`, `0`, `0x0800` | no error, no alarm, status "activated" |
| `0x20`–`0x23` | `0`, `0`, `79`, `0` | total battery 79 % |
| `0x24`–`0x26` | `2212`, `2765`, `0` | range 22.12 km, predicted 27.65 km, speed 0 |
| `0x29`–`0x2A` | `0xD90F`, `0x0001` | odometer 121 103 m |
| `0x3E`–`0x41` | `160`, `11`, `0`, `0` | frame 16.0 °C; battery `11` (0.1 °C or 1 °C?) |
| `0x47` | `3942` | 39.42 V |
| `0x66`–`0x68` | `0`, `0x0142`, `0x0127` | external BMS none, BMS 1.4.2, BLE 1.2.7 |
| `0xB0`–`0xBF` | see below | quick block, consistent with the above |

Quick block: error 0, alarm 0, status `0x0800`, battery 1/2 `0`, battery 79,
speed 0, average 0, odometer 121 103 m, trip 0, power-on time 318 s, frame
temperature 160, speed limit word `0x0001`, power 0, delayed alarm 0,
predicted range 0.

Dashboard `0x21` index `0x68` answered `54 53` ("TS"); not a version there.
BMS `0x22`: no answer to any read.

## Full register sweep (2026-12-19)

Every index `0x00`–`0xFF` of the ESC `0x20` and the dashboard `0x21` was read
one word at a time over the authenticated link. Reads of other boards (`0x01`,
`0x02`, `0x04`–`0x07`, `0x09`, `0x0D`, `0x11`, `0x16`, `0x22`–`0x25`) got no
answer. That sweep ran with the scooter in standby; switched on, the battery
board answers at `0x07` (see below).

ESC `0x20`, beyond the table above:

| Index | Raw | Reading |
| --- | --- | --- |
| `0x10`–`0x16` | ASCII | serial (14 characters) |
| `0x17`–`0x19` | ASCII `000000` | controller password area; never read by the integration |
| `0x1F` | `0`–`3` | follows the work mode |
| `0x32`–`0x33` | `0x0088355B` | total power-on time, seconds (ES map) |
| `0x34`–`0x35` | `21231` | total ride time, seconds (ES map) |
| `0x3F` | `11` | battery temperature? Unit unconfirmed |
| `0x42`, `0x43` | `14`, `13` | unknown, close to `0x3F` |
| `0x48`, `0x49` | `39`, `39` | unknown, possibly the voltage in whole volts |
| `0x4A` | `190` | unknown |
| `0x4C` | `11` | unknown, same as `0x3F` |
| `0x54`–`0x57` | `0x07EF…` | unknown |
| `0x65` | `0` | average speed (ES map); always 0 while parked |
| `0x74` | `150` | unknown |
| `0x75` | `0`–`3` | work mode: `0` Walk, `1` Drive, `2` Sport, `3` Eco |
| `0xC8`–`0xCB` | small values | LED / ambient light colours |
| `0xDA`–`0xDF` | binary | MCU unique ID |
| `0xE4`–`0xE6` | ASCII `LM2sY3` | unknown identifier |

`0xBC` also follows the work mode. The values were read with the scooter in
each mode the Segway app shows (Walk, Drive, Sport, Eco), switched with a double
press of the power button.

Voltage `0x47` drifted between 39.37 V and 39.42 V while parked, so it is live.

Dashboard `0x21` does not have a register map: its indexes read raw memory.
**It returns the stored session password in clear text at `0x0E`–`0x15`**, and
certificate-like data from `0x60`. The integration never reads the dashboard,
and dumps of it must never go into fixtures, diagnostics or issues.

## Battery board `0x07` (2026-12-19, scooter switched on)

The layout matches the VCU generation's battery board, compared field by field
with the Segway app's battery details screen:

| Index | Raw | Reading | App |
| --- | --- | --- | --- |
| `0x02`–`0x08` | ASCII | battery serial | same |
| `0x0A` | `0x32A5` | manufacture date, packed: year 7 bits from 2000, month 4 bits, day 5 bits → 2025-05-05 | same |
| `0x0E` | `0x0142` | battery firmware 1.4.2 | |
| `0x13` | `765` | designed capacity, 10 mAh → 7.65 Ah | 7650 mAh |
| `0x59` | `5` | charge cycles | 5 |
| `0x5A` | `765` | full capacity, 10 mAh | 7650 mAh |
| `0x5B` | `602` | remaining capacity, 10 mAh → 6.02 Ah | 6020 mAh |
| `0x8C` | `3914` | pack voltage, 10 mV | 39.1 V |
| `0x8D` | `4` | current, 10 mA, positive while discharging | |
| `0x8F` | `78` | charge, % | 78 % |
| `0x96`, `0x97` | `15`, `15` | two battery temperatures, °C (signed words, not the VCU's packed bytes) | 15 °C |
| `0xA0`–`0xA9` | ~`3910` | cell voltages, mV | |
| `0xB0` | `10` | cell count | |
| `0xE1`–`0xE2` | `34968` | capacity delivered over the battery's life, mAh | 34.97 Ah |
| `0xE3`–`0xE4` | `1258` | energy delivered over the battery's life, Wh | 1.26 kWh |

The current sign and unit are inferred from the idle reading and the VCU map;
they were not checked while charging.

### Link behaviour

- Switched off, the scooter keeps its Bluetooth module on: it advertises,
  completes `0x5B` and `0x5D`, and the dashboard `0x21` answers, but the ESC
  `0x20` stays silent until the power button wakes it. Confirmed 2026-12-19
  with `docs/tools/ble_register_probe.py` after the scooter had switched
  itself off.
- The dashboard sends `21 → 3E cmd 0x21 idx 00 data 02 4d 01|00 00` on its own
  every 5–12 s while the link is open. Meaning unknown; the integration
  ignores frames that do not answer a pending request.
- Both sides count on one shared counter, so a frame the scooter sends on its
  own can carry the same counter as a request crossing it. `NinebotCrypto`
  used to reject such a frame as a replay. On 2026-12-19 this dropped the
  power-button confirmation of a pairing: the scooter stored the key, but
  Home Assistant waited out the 35-second window and asked for a second
  press. A frame now counts as a replay only when its counter is not above
  the newest one received from the scooter.

## Writes (2026-12-19, scooter switched on and parked)

Acknowledged writes (`0x02`) to the ESC, each followed by a readback:

| Index | Value | Reply | Effect |
| --- | --- | --- | --- |
| `0x70` | `1` | write reply, index `0` | locked: status `0x1D` became `0x0802`, the dashboard shows the lock |
| `0x71` | `1` | write reply, index `0` | unlocked: status back to `0x0800` |
| `0x75` | `2` | write reply, index `0` | ignored: the mode stayed `3` (Eco), also with `0x03` (no reply) |

The write reply carries index `0` and no data, not the written index the ES
document's example shows. A frame with an already used counter follows the
lock and unlock replies; it is dropped as a replay. The work mode can only be
changed with the power button; where the Segway app writes it, if it does,
is unknown.

## Integration support

What was added:

- Model `Ninebot E2 Pro`, recognised by its advertised name (`E2 Pro` and
  four digits, `\x00` padding stripped) or by the serial prefix `N2AD`.
- Transport `ninebot_e2_pro`: Nordic UART, host `0x3E`, handshake on `0x21`,
  stored-password resume (`0x5B` → `0x5D` without `0x5C`).
- Register map `E2_PRO_REGISTERS`, ESC and battery board: battery %, status,
  voltage, speed, work mode and battery current every poll; serial, firmware, errors, warnings, range, odometer, total
  run and ride time, frame temperature, average speed (`0x65`), BMS and BLE
  versions, trip distance (`0xB9`, 10 m) and trip power-on time (`0xBA`, s),
  and from the battery board its manufacture date, designed and remaining
  capacity, charge cycles, two temperatures, ten cell voltages and the
  lifetime capacity and energy delivered as optional reads. The work mode
  uses the E2 Pro's own numbering (Walk, Drive, Sport, Eco); replies are decoded with
  the map of the scooter they came from, since the VCU map reads the same
  battery addresses differently. Shared addresses use the same register specs
  as the classic map. Frame temperature (`0x3E`) is now decoded as signed tenths of a degree
  on both maps.
- On a local BlueZ adapter, a connection that drops right after connecting
  raises a repair issue (`bluez_link_security`) that explains the two fixes
  below. The first live reading removes it.
- A lock entity writes `0x70`/`0x71`, only after a fresh read of the speed
  `0x26` shows 0, and reports success only once the status word shows the
  new state. The work mode stays a sensor.
- Only entities the map can fill are created. The E2 Pro gets no other
  controls and no manufacturer reference range; entries an earlier release created for
  them are removed from the registry.
- The setup flow pairs it like the other chained-crypto scooters (`0x5B` and
  `0x5C` on `0x21`, `0x5D` with the serial); covered against the simulator in
  `.github/tests/test_flow_pairing_runtime.py`.

### Standby

Seen in Home Assistant on 2026-12-19. A few minutes after the last use the
scooter goes to standby. It keeps advertising, and the dashboard still answers
`0x5B` and accepts `0x5D` with the stored password. The ESC answers no read
(`0x22`, `0x1D`, `0x47`, `0x26` all time out). The scooter beeps on every new
connection. An integration that drops the link after two empty polls and logs
in again on the next advertisement therefore makes it beep about once a minute.

The transport sets `esc_sleeps_in_standby`. An authenticated session whose ESC
stays silent keeps the link open and polls every 30 seconds
(`STANDBY_POLL_INTERVAL`). The last values stay shown, marked as cached after
ten minutes. Reads succeed again as soon as the ESC wakes up, with no new
connection.

### Making it connect

One of the two:

1. An ESPHome Bluetooth proxy with `active: true`. It does not start pairing
   on its own.
2. On the Bluetooth host, in `/etc/bluetooth/input.conf`:

   ```ini
   [General]
   LEAutoSecurity=false
   ```

   then restart the Bluetooth service. This stops BlueZ from raising the
   security of HID-over-GATT devices on connect, so check other LE keyboards
   or remotes on that adapter afterwards.

After the first pairing (short press of the power button when asked) the
scooter stores the integration's password. The Segway app then has to pair
again, which replaces it.

## Open questions

1. Values to confirm: the ESC's `0x3F` and `0x42`/`0x43`, average speed
   while riding, and the battery current while charging.
2. Whether a paced `0x5C` → `0x5D` first pairing works end to end on
   hardware through Home Assistant (tested on hardware with the probe tool
   and with a stored password; the flow itself only against the simulator).
3. The unsolicited `cmd 0x21` frame and a counter scheme that tolerates it.
4. The `a6ed0801` service.
5. Whether the scooter ever powers off completely while Home Assistant holds
   the link in standby, and how much battery the held link costs.
6. Where the battery board keeps the deep-discharge count the Segway app
   shows.
7. How, if at all, the Segway app changes the work mode.
