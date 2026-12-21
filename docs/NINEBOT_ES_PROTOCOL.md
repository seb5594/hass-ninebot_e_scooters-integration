# Ninebot ES serial protocol (reference transcription)

Source: "Ninebot ES Communication Protocol", released by ScooterHacking.org
([wiki](https://wiki.scooterhacking.org/doku.php?id=nbdocs),
[PDF](https://wiki.scooterhacking.org/lib/exe/fetch.php?media=ninebot_es_scooter_protocol_918.pdf)),
first released 2019-09-27, updated 2021-01-04.

This file is a cleaned-up transcription for quick lookup. Section numbers follow
the PDF. Where the PDF contradicts itself, the correction is marked **Errata**;
every example frame below was recomputed and its checksum verified.

Scope: the ES generation (ES1–ES4) over the physical serial bus, and the same
frames tunnelled over BLE. It is **not** a register map for newer generations
(E2, F2, Max G2, F3, ...). See [E2_PRO_RESEARCH.md](E2_PRO_RESEARCH.md) for
what differs on the E2 Pro.

## 1. Overview

- Multi-node bus shared by the ESC (master control), the dashboard/BLE module,
  the batteries and an external host.
- Serial port: 115200 baud, 8 data bits, no parity, 1 stop bit.
  (**Errata:** the PDF says "8 bytes".)
- Everything is done by reading and writing a per-board **memory control
  table**. Its unit is a 16-bit signed word (`short`).
- Multi-byte values are **little endian** ("low-priority transmission" in the
  PDF means low byte first).
- Data indexes address **words**: index `n` covers bytes `2n` and `2n+1` of the
  table. A read of length `L` bytes starting at index `n` returns `L/2` words.

## 2. Frame format

### 2.1 Serial frame

| Offset | Size | Field | Value |
| --- | --- | --- | --- |
| 0 | 1 | Header 1 | `0x5A` |
| 1 | 1 | Header 2 | `0xA5` |
| 2 | 1 | Length `N` | Number of data bytes only |
| 3 | 1 | Source ID | `0x00`–`0x3F` |
| 4 | 1 | Target ID | `0x00`–`0x3F` |
| 5 | 1 | Command | `0x00`–`0xFF` |
| 6 | 1 | Data index | `0x00`–`0xFF` |
| 7 | N | Data | |
| 7+N | 2 | Checksum | low byte, then high byte |

Total frame size: `N + 9`.

### 2.2 Node IDs

| ID | Node |
| --- | --- |
| `0x00` | Broadcast to the whole network |
| `0x20` | Master control (ESC) |
| `0x21` | Bluetooth module / dashboard ("BLE instrument") |
| `0x22` | Built-in battery (BMS) |
| `0x23` | External battery |
| `0x3D` | PC host / CAN debugger / IoT box |
| `0x3E` | Phone over BLE |

A reply swaps source and target of the request.

### 2.3 Packet length

`N` is the length of the data segment only (not header, IDs, command, index or
checksum).

### 2.4 Commands

Control table access:

| Name | Value | Meaning |
| --- | --- | --- |
| `CMD_CMAP_RD` | `0x01` | Read table |
| `CMD_CMAP_WR` | `0x02` | Write table, with reply |
| `CMD_CMAP_WR_NR` | `0x03` | Write table, no reply |
| `CMD_CMAP_ACK_RD` | `0x04` | Reply to a read |
| `CMD_CMAP_ACK_WR` | `0x05` | Reply to a write |

Firmware download (IAP):

| Name | Value | Meaning |
| --- | --- | --- |
| `CMD_IAP_BEGIN` | `0x07` | Start, scooter replies |
| `CMD_IAP_TRANS` | `0x08` | Data, scooter replies |
| `CMD_IAP_VERIFY` | `0x09` | Checksum, scooter replies |
| `CMD_MCU_RESET` | `0x0A` | Reset chip, no reply |
| `CMD_IAP_ACK` | `0x0B` | Reply to IAP frames |

External equipment:

| Name | Value | Meaning |
| --- | --- | --- |
| `CMD_SCO_HEARTBEAT` | `0x55` | Two-way heartbeat (rental/IoT) |

Heartbeat: the scooter expects index `0x7C` with data `0x7C`. After 30 s
without it the scooter alarms; after 1 min the motor locks. Example rate: IoT
sends every 4 s. The scooter itself sends a 13-byte status every 500 ms:

| Byte | Name | Unit |
| --- | --- | --- |
| 0 | `LOCK_STATUS` | |
| 1 | `CHARGE_STATUS` | |
| 2 | `BAT1_VOLT` | V |
| 3 | `BAT2_VOLT` | V |
| 4 | `BAT1_SOC` | % |
| 5 | `BAT2_SOC` | % |
| 6 | `BODY_VOLT_SOC` | total SoC % |
| 7 | `DRY_VOLT` | V |
| 8 | `ES_SPEED` | 0.1 km/h |
| 9 | `BAT1_TEMP1` | °C + 20 |
| 10 | `BAT1_TEMP2` | °C + 20 |
| 11 | `BAT2_TEMP1` | °C + 20 (external battery) |
| 12 | `BAT2_TEMP2` | °C + 20 (external battery) |

### 2.5 Data index

- Read/write requests and read replies: index = word offset in the table.
- Write reply (`0x05`): index `0` = success; otherwise an error:

| Name | Value | Meaning |
| --- | --- | --- |
| `CMD_CMAP_WRERROR_AUTH` | `0x01` | No write permission at that address |
| `CMD_CMAP_WRERROR_BUSY` | `0x02` | Table busy, write refused |
| `CMD_CMAP_WRERROR_SIZE` | `0x03` | Data out of range |
| `CMD_CMAP_WRERROR_FORM` | `0x04` | Data in wrong format |

**Errata:** the example in section 3.2 shows a successful write reply with
index = written address (`0x74`) and data `01`, not index `0`. Trust the data
byte (`1` = success, `0` = failure), not the index.

- IAP: index = sequence number of the data packet. In IAP replies, index `0` =
  success; otherwise:

| Name | Value | Meaning |
| --- | --- | --- |
| `IAPERROR_SIZE` | `0x01` | Firmware too large |
| `IAPERROR_ERASE` | `0x02` | Flash erase failed |
| `IAPERROR_WRITEFLASH` | `0x03` | Flash write failed |
| `IAPERROR_UNLOCK` | `0x04` | Scooter unlocked / firmware can be updated |
| `IAPERROR_INDEX` | `0x05` | Wrong data index |
| `IAPERROR_BUSY` | `0x06` | IAP busy (e.g. writing flash) |
| `IAPERROR_FORM` | `0x07` | Data length not a multiple of 8 |
| `IAPERROR_CRC` | `0x08` | Verification failed |
| `IAPERROR_RESET` | `0x09` | Other error |

### 2.6 Data segment

| Command | Data | N |
| --- | --- | --- |
| `CMD_CMAP_RD` | Number of **bytes** to read (max 255) | 1 |
| `CMD_CMAP_WR` / `CMD_CMAP_WR_NR` | Bytes to write (max 255) | 0–N |
| `CMD_CMAP_ACK_WR` | `1` = written, `0` = failed | 1 (**Errata:** the PDF says 0) |
| `CMD_CMAP_ACK_RD` | Bytes read | 0–N |
| `CMD_IAP_BEGIN` | `u32` firmware length | 4 |
| `CMD_IAP_TRANS` | Firmware bytes, multiple of 8 (128 by default) | 0–N |
| `CMD_IAP_VERIFY` | `u32` checksum of the downloaded data | 4 |
| `CMD_MCU_RESET` | none | 0 |

### 2.7 Checksum

Sum every byte from the **length byte to the last data byte** (offsets
`2 .. 6+N`, i.e. everything except the `5A A5` header and the checksum itself),
invert it and keep the low 16 bits. Sent low byte first.

```python
def checksum(frame_without_header_and_checksum: bytes) -> bytes:
    value = ~sum(frame_without_header_and_checksum) & 0xFFFF
    return value.to_bytes(2, "little")
```

Reference C from the PDF (appendix 1):

```c
uint16_t CheckSum1ByteIn2ByteOut(uint8_t *data, int len)
{
    uint16_t checksum = 0;
    for (int i = 0; i < len; i++) {
        checksum += data[i];
    }
    return ~checksum;
}
```

## 3. Worked examples (all checksums verified)

Read ESC temperature (index `0x3E`, 2 bytes), PC host `0x3D` → ESC `0x20`:

```text
5A A5 01 3D 20 01 3E 02 60 FF        request: N=1, read, index 3E, len 2
5A A5 02 20 3D 04 3E 36 01 27 FF     reply:   N=2, 0x0136 = 310 -> 31.0 °C
```

**Errata:** the text says the reply command is `0x05` and the value 318
(31.8 °C); the bytes show command `0x04` (correct for a read reply) and
`0x0136` = 310. It also says "refer to section 2.3" for IDs (it is 2.2).

Read the 14-byte serial number (indexes `0x10`–`0x16`, 7 words):

```text
5A A5 01 3D 20 01 10 0E 82 FF        request: read 14 bytes from index 10
```

Write the speed-limit-mode limit, 10.0 km/h = 100 = `0x0064`, to index `0x74`:

```text
5A A5 02 3D 20 03 74 64 00 C5 FE     request (command 03 in the PDF)
5A A5 01 20 3D 05 74 01 27 FF        reply: write ACK, data 01 = success
```

**Errata:** the text asks for a write *with* reply (`0x02`), but the bytes use
`0x03` (no reply) and a reply is shown anyway. Use `0x02` when a reply is
wanted.

Write BLE pairing code `123456` (3 words at index `0x17`):

```text
5A A5 06 3D 20 03 17 01 02 03 04 05 06 6D FF
```

## 4. ESC memory control table (target `0x20`)

R = read-only, R/W = read-write, W = write-only. Types are per word unless
noted. `0xB0`–`0xBF` is a "quick" block mirroring the most-used values of
`0x10`–`0x6F`, so one read returns them all.

| Index | Name | Meaning / unit | Type | Perm | Default |
| --- | --- | --- | --- | --- | --- |
| `0x00`–`0x0F` | — | Reserved | | | |
| `0x10`–`0x16` | `NB_INF_SN` | Serial number, 14 ASCII bytes | 7×2 U8 | R | |
| `0x17`–`0x19` | `NB_INF_BTPASSWORD` | BLE pairing code, 6 bytes [2] | 3×2 U8 | R/W | `000000` |
| `0x1A` | `NB_INF_FW_VERSION` | ESC firmware version [3] | U16 | R | |
| `0x1B` | `NB_INF_ERROR` | Error code (appendix 2) | U16 | R | 0 |
| `0x1C` | `NB_INF_ALERM` | Alarm code [9] | U16 | R | 0 |
| `0x1D` | `NB_INF_BOOL` | Status bits [4] | U16 | R | |
| `0x1E` | `NB_INF_WORK_SYS` | Active system, 1 or 2 | | | |
| `0x1F` | `NB_INF_WORKMODE` | Mode: 0 normal, 1 eco, 2 sport | U16 | R | |
| `0x20` | `NB_INF_BTC_1` | Battery 1 level | U16 | R | |
| `0x21` | `NB_INF_BTC_2` | Battery 2 level | S16 | R | |
| `0x22` | `NB_INF_BTC` | Total battery, 0–100 % | S16 | R | |
| `0x23` | — | Reserved | S16 | R | |
| `0x24` | `NB_INF_ACTUAL_MIL` | Actual remaining range, 10 m | S16 | R | |
| `0x25` | `NB_INF_PRD_RID_MIL` | Predicted remaining range, 10 m | S16 | R | |
| `0x26` | `NB_INF_SPEED` | Speed, 0.1 km/h | S16 | R | |
| `0x27`–`0x28` | — | Reserved | | | |
| `0x29` | `NB_INF_RID_MIL_L` | Total distance, low word, m | S16 | R | |
| `0x2A` | `NB_INF_RID_MIL_H` | Total distance, high word, m | S16 | R | |
| `0x2B`–`0x2E` | — | Reserved | S16 | R | |
| `0x2F` | `NB_INF_RID_MIL_SIG` | Trip distance, 10 m | S16 | R | |
| `0x30`–`0x31` | — | Reserved | S16 | R | |
| `0x32` | `NB_INF_RUN_TIM_L` | Total power-on time, low word, s | S16 | R | |
| `0x33` | `NB_INF_RUN_TIM_H` | Total power-on time, high word, s | S16 | R | |
| `0x34` | `NB_INF_RID_TIM_L` | Total riding time, low word, s | S16 | R | |
| `0x35` | `NB_INF_RID_TIM_H` | Total riding time, high word, s | S16 | R | |
| `0x36`–`0x39` | — | Reserved | | | |
| `0x3A` | `NB_INF_RUN_TIM_SIG` | Trip power-on time, s | S16 | R | |
| `0x3B` | `NB_INF_RID_TIM_SIG` | Trip riding time, s | S16 | R | |
| `0x3C`–`0x3D` | — | Reserved | S16 | R | |
| `0x3E` | `NB_INF_BODY_TEMP` | Frame/ESC temperature, 0.1 °C | S16 | R | |
| `0x3F` | `NB_INF_BAT1_TEMP` | Battery 1 temperature, 0.1 °C | S16 | R | |
| `0x40` | `NB_INF_BAT2_TEMP` | Battery 2 temperature, 0.1 °C | S16 | R | |
| `0x41` | `NB_INF_MOS_TEMP` | MOSFET temperature (unit not given) | S16 | R | |
| `0x42`–`0x46` | — | Reserved | | | |
| `0x47` | `NB_INF_DRV_VOLT` | System/drive voltage, 0.01 V | S16 | R | |
| `0x48`–`0x4F` | — | Reserved | S16 | R | |
| `0x50` | `NB_INF_BAT2_TEMP2` | External battery temperature 2, **1 °C** | S16 | R | |
| `0x51`–`0x52` | — | Reserved | S16 | R | |
| `0x53` | `NB_INF_MOT11_CURT_P` | Motor phase current, 0.01 A | S16 | R | |
| `0x54` | — | Reserved | S16 | R | |
| `0x55`–`0x64` | — | Reserved | | | |
| `0x65` | `NB_INF_AVRSPEED` | Average speed, 0.1 km/h | S16 | R | |
| `0x66` | `NB_INF_VER_BMS2` | External BMS version [3] | U16 | R | |
| `0x67` | `NB_INF_VER_BMS` | Built-in BMS version [3] | U16 | R | |
| `0x68` | `NB_INF_VER_BLE` | Dashboard/BLE firmware version [3] | U16 | R | |
| `0x69`–`0x6F` | — | Reserved | | | |
| `0x70` | `NB_CTL_LOCK` | Write 1 to lock [5] | S16 | R/W | 0 |
| `0x71` | `NB_CTL_UNLOCK` | Write 1 to unlock [5] | S16 | R/W | 0 |
| `0x72` | `NB_CTL_LIMIT_SPD` | Speed limit on / released | S16 | R/W | 250 |
| `0x73` | `NB_CTL_NOMALSPEED` | Limit in normal mode, 0.1 km/h | S16 | R/W | 150 |
| `0x74` | `NB_CTL_LITSPEED` | Limit in speed-limit mode, 0.1 km/h | S16 | R/W | 60 |
| `0x75` | `NB_CTL_WORKMODE` | Mode: 0 normal, 1 eco, 2 sport | S16 | R/W | 0 |
| `0x76` | — | Reserved | S16 | R/W | 0 |
| `0x77` | `NB_CTL_ENGINE` | Start / stop the motor | S16 | R/W | 0 |
| `0x78` | `NB_CTL_REBOOT` | Write 1 to reboot [6] | S16 | R/W | 0 |
| `0x79` | `NB_CTL_POWEROFF` | Write 1 to power off [6] | S16 | R/W | 0 |
| `0x7A`–`0x7B` | — | Reserved | S16 | R/W | 0 |
| `0x7C` | `NB_CTL_CRUICE` | Cruise control: 0 off, 1 on | S16 | R/W | 0 |
| `0x7D` | `NB_CTL_FUN_BOOL` | Function bits [11] | S16 | W | 0 |
| `0x7E` | (find scooter) | 1 = flash lights and beep once (rental) | S16 | W | 0 |
| `0x80` | `NB_CTL_FUN_BOOL_1` | Function bits [7] (rental) | S16 | R/W | 0 |
| `0x81` | `NB_CTL_FUN_BOOL_2` | Function bits [7] (rental) | S16 | R/W | 0 |
| `0x90` | `NB_CTL_HEADLIGHT_IOT_SW` | Headlight on/off (rental) | S16 | R/W | 1 |
| `0x91` | `NB_CTL_BEEP_ALARM_SW` | Alarm beep on/off (rental) | S16 | R/W | 1 |
| `0x92` | `NB_CTL_BEEP_TOTAL_SW` | Buzzer master switch (rental) | S16 | R/W | 1 |
| `0xB0` | `NB_QUK_ERROR` | Error code [10] | S16 | R | 0 |
| `0xB1` | `NB_QUK_ALERM` | Alarm code [9] | S16 | R | 0 |
| `0xB2` | `NB_QUK_BOOL` | Status bits [4] | S16 | R | 0 |
| `0xB3` | `NB_QUK_BTC_BAT1_2` | Low byte battery 1 %, high byte battery 2 % | S16 | R | 0 |
| `0xB4` | `NB_QUK_BTC` | Total battery, 0–100 % | S16 | R | 0 |
| `0xB5` | `NB_QUK_SPEED` | Speed, 0.1 km/h | S16 | R | 0 |
| `0xB6` | `NB_QUK_AVRSPEED` | Average speed, 0.1 km/h | S16 | R | 0 |
| `0xB7` | `NB_QUK_RID_MIL_L` | Total distance, low word, m | S16 | R | 0 |
| `0xB8` | `NB_QUK_RID_MIL_H` | Total distance, high word, m | S16 | R | 0 |
| `0xB9` | `NB_QUK_RID_MIL_SIG` | Trip distance, 10 m | S16 | R | 0 |
| `0xBA` | `NB_QUK_RUN_TIM_SIG` | Trip power-on time | S16 | R | 0 |
| `0xBB` | `NB_QUK_BODY_TEMP` | Frame temperature, 0.1 °C | S16 | R | 0 |
| `0xBC` | `NB_QUK_CRT_LIT_SPEED` | Low byte current limit, high byte full-range value, 0.1 km/h | S16 | R | |
| `0xBD` | `NB_QUK_SYS_POWER` | Power, W | S16 | R | |
| `0xBE` | `NB_QUK_ALERM_DELAY` | Alarm code, delayed reset | S16 | R | |
| `0xBF` | `NB_QUK_PRD_RID_MIL` | Predicted remaining range, 10 m | S16 | R | |
| `0xC0`–`0xC5` | — | Reserved | S16 | R | 0 |
| `0xC6` | `NB_ONE_LED_MODE` | Deck light strip mode [8] | | | |
| `0xC7` | — | Reserved | S16 | R/W | 0 |
| `0xC8` | `NB_LED_COLOR1` | Strip colour 1 [8] | 2×S16 | R/W | `0xA0F0` blue |
| `0xCA` | `NB_LED_COLOR2` | Strip colour 2 [8] | 2×S16 | R/W | `0x50F0` green |
| `0xCC` | `NB_LED_COLOR3` | Strip colour 3 [8] | 2×S16 | R/W | `0x00F0` red |
| `0xCE` | `NB_LED_COLOR4` | Strip colour 4 [8] | 2×S16 | R/W | `0xC8F0` purple |
| `0xD0`–`0xD9` | — | Reserved | S16 | R | 0 |
| `0xDA`–`0xDF` | `NB_CPUID_A`…`F` | MCU unique ID, 6 words | U16 | R | 0 |
| `0xE0`–`0xFF` | — | Reserved | | | |

32-bit values: `value = low_word | (high_word << 16)`; read both words in one
request (e.g. 4 bytes from `0x29`) so they are consistent.

### Notes

**[2] Pairing code.** Default `000000` means no code is asked. After writing a
non-zero code, set "reinitialize Bluetooth" (index `0x4D`) to 1; the code takes
effect on the next power-on. Not needed for a PC BLE dongle.

**[3] Version words.** Four nibbles: the top nibble is an internal PCB version,
the other three are the firmware version. `0x1101` → PCB 1, firmware V1.0.1.

**[4] Status bits (`0x1D`, `0xB2`).** 1 = active.

| Bit mask | Name | Meaning |
| --- | --- | --- |
| `0x0001` | `NB_BOOLMARK_LIMITSPEED` | Speed limit active |
| `0x0002` | `NB_BOOLMARK_LOCK` | Locked |
| `0x0004` | `NB_BOOLMARK_BEEP` | Buzzer alarm |
| `0x0200` | `NB_BOOLMARK_BAT2_IN` | External battery inserted |
| `0x0800` | `NB_BOOLMARK_ACT` | Scooter activated |

Every other bit is reserved.

**[5] Lock/unlock** and **[6] reboot/power off** only work while not riding.
The flag resets itself when the action is done.

**[7] Function bits, `0x80` (rental).**

| Bit mask | Name | Meaning | Default |
| --- | --- | --- | --- |
| `0x0001` | `HEADLED_ALWAYS_ON` | Headlight always on | 0 |
| `0x0002` | `HEADLED_FLASH` | Headlight flashing | 0 |
| `0x0004` | `BACKLED_ALWAYS_ON` | Tail light always on | 0 |
| `0x0008` | `BACKLED_FLASH` | Tail light flashing | 0 |
| `0x0010` | `BAT2LED_ALWAYS_ON` | External battery light | 1 |
| `0x0020` | `NO_ALARM_AT_LOCK` | No alarm while locked | 0 |
| `0x0040` | `SPEED_IN_MPH` | Show mph | 0 |
| `0x0080` | `UNIT_SW` | Show unit | 1 |
| `0x0100` | `SPEED_ICON_SW` | Show speed | 1 |
| `0x0200` | `PANNEL_SW` | Dashboard display on | 1 |
| `0x0400` | `BLUETOOTH_SW` | BLE broadcast. On: BT icon not controllable; off: icon set by the next two bits | 0 |
| `0x0800` | `BT_ICON_ALWAYS_SW` | BT icon always on | 0 |
| `0x1000` | `BT_ICON_FLASH_SW` | BT icon flashing | 0 |
| `0x2000` | `FAULT_ICON_SW` | Error icon | 1 |
| `0x4000` | `TEMP_ICON_SW` | Temperature error icon | 1 |
| `0x8000` | `BAT_ICON_SW` | Battery level display | 1 |

`0x81` (rental): `0x0001` `BUTTON_SPDMODE_SW` button can change mode (default
1); `0x0002` `MODE_ICON_SW` show speed mode (default 1).

All names above carry the prefix `NB_FUN_BOOLMARK_`.

**[8] Deck light strip (`0xC6`).**

| Value | Name | Mode | Colours used |
| --- | --- | --- | --- |
| 0 | `MINI_BLED_MODE_CLOSE` | Off | — |
| 1 | `MINI_BLED_MODE_1COLOR` | Single colour breathing | 1 |
| 2 | `MINI_BLED_MODE_ALLCOLOR` | All colours breathing | fixed |
| 3 | `MINI_BLED_MODE_2C_APART` | Two colours apart | 1, 2 |
| 4 | `MINI_BLED_MODE_ALLC_APART` | All colours apart | fixed |
| 5 | `MINI_BLED_MODE_1C_STAR` | Single colour flash | 1 |
| 6 | `MINI_BLED_MODE_ALLC_STAR` | All colours flash | fixed |
| 7 | `MINI_BLED_MODE_POLICE` | Alarm mode 1 | 1, 2 |
| 8 | `MINI_BLED_MODE_POLICE_2` | Alarm mode 2 | 1, 2 |
| 9 | `MINI_BLED_MODE_POLICE_3` | Alarm mode 3 | 1–4 |

**[9] Alarm codes.** 9 `ALARM_CODE_LOCKED`: pushed while locked.
12 `ALARM_CODE_HIGH_VOL`: high regenerative voltage while braking.

**[10] Error codes:** see appendix 2.

**[11] `0x7D` function bits.** `0x0002` `BACKLED_ALWAYS_ON` tail light always
on (default 0); `0x0010` `SPEED_IN_MPH` show mph (default 0).

## 5. BMS memory control table (targets `0x22` built-in, `0x23` external)

| Index | Name | Meaning / unit | Type | Perm |
| --- | --- | --- | --- | --- |
| `0x00`–`0x0F` | — | Reserved | | |
| `0x10`–`0x16` | `BAT_SN` | Battery serial, 14 ASCII bytes | 7×2 U8 | R |
| `0x17` | `BAT_SW_VER` | Hardware + firmware version | U16 | R |
| `0x18` | `BAT_CAPACITY` | Design capacity, mAh | U16 | R |
| `0x19` | `BAT_TOTAL_CAPACITY` | Full-charge capacity, mAh | U16 | R |
| `0x1A` | `BAT_DESIGN_VOLTAGE` | Design voltage, 10 mV | U16 | R |
| `0x1B` | `BAT_CYCLE_TIMES` | Cycle count | U16 | R |
| `0x1C` | `BAT_CHARGE_TIMES` | Charge count | U16 | R |
| `0x1D` | `BAT_CHARGE_CAP_L` | Lifetime charged capacity, low word, 10 mAh | U16 | R |
| `0x1E` | `BAT_CHARGE_CAP_H` | Lifetime charged capacity, high word, 10 mAh | U16 | R |
| `0x1F` | `BAT_OVER_DISCHARGE_TIMES` | Low byte over-charge count, high byte over-discharge count | U16 | R |
| `0x20`–`0x2F` | — | Reserved | U16 | R |
| `0x30` | `BAT_FUN_BOOLEAN` | Status bits (below) | S16 | |
| `0x31` | `BAT_REMAINING_CAP` | Remaining capacity, mAh | U16 | R |
| `0x32` | `BAT_REMAINING_CAP_PERCENT` | Remaining capacity, 0–100 % | S16 | R |
| `0x33` | `BAT_CURRENT_CUR` | Current, 10 mA (signed) | S16 | R |
| `0x34` | `BAT_VOLTAGE_CUR` | Voltage, 10 mV | S16 | R |
| `0x35` | `BAT_TEMP_CUR` | Two sensors, one per byte; raw 0–119 = −20–99 °C (°C = raw − 20) | S16 | R |
| `0x36` | `BAT_BALANCE_STATU` | Balancing state of the protection board | S16 | R |
| `0x37` | `BAT_ODIS_STATE` | Cell under-voltage state | S16 | R |
| `0x38` | `BAT_OCHG_STATE` | Cell over-voltage state | S16 | R |
| `0x39` | `BAT_CAP_COULO` | Coulomb-counter capacity | S16 | R |
| `0x3A` | `BAT_CAP_VOL` | Voltage-based capacity | S16 | R |
| `0x3B` | `BAT_HEALTHY` | Health | S16 | R |
| `0x3C`–`0x3F` | — | Reserved | S16 | R |
| `0x40`–`0x4F` | `BAT_CORE_VOLT_1`…`16` | Cell voltages (unit not given; mV in practice) | S16 | R |

`BAT_FUN_BOOLEAN` bits:

| Bit mask | Name | Meaning |
| --- | --- | --- |
| `0x0001` | `BMS_BOOLMARK_PASSWORD` | Battery check code correct |
| `0x0002` | `BMS_BOOLMARK_ACT` | Battery activated |
| `0x0004` | `BMS_BOOLMARK_CHG_PROTECT` | Charge protection active |
| `0x0008` | `BMS_BOOLMARK_CMOS` | Charge MOSFET open |
| `0x0010` | `BMS_BOOLMARK_WRITE_CMD` | Write lock open |
| `0x0020` | `BMS_BOOLMARK_DISCHARGE` | Discharging |
| `0x0040` | `BMS_BOOLMARK_CHARGE` | Charging |
| `0x0080` | `BMS_BOOLMARK_CHARGERIN` | Charger connected |
| `0x0100` | `BMS_BOOLMARK_DISOVER` | Over-discharged |
| `0x0200` | `BMS_BOOLMARK_CHGOVER` | Over-charged |
| `0x0400` | `BMS_BOOLMARK_VOERTEMP` | Over temperature |
| `0x0800` | `BMS_BOOLMARK_TEST_MODE` | Test mode |

Bits `0x1000`–`0x8000` are reserved.

## 6. Appendix 2: error codes

| Code | Meaning / action |
| --- | --- |
| 10 | Dashboard ↔ ESC communication fault; check wiring |
| 11 | Motor phase A current sensing fault; check ESC |
| 12 | Motor phase B current sensing fault; check ESC |
| 13 | Motor phase C current sensing fault; check ESC |
| 14 | Throttle Hall sensor fault; check throttle, dashboard, wiring |
| 15 | Brake Hall sensor fault; check brake lever, dashboard, wiring |
| 16 | Built-in battery MOSFET fault; check ESC |
| 17 | External battery MOSFET fault; check ESC |
| 18 | Motor Hall sensor fault; check motor, ESC, wiring |
| 19 | Built-in battery voltage sensing fault |
| 20 | External battery voltage sensing fault |
| 21 | Built-in battery communication fault |
| 22 | Built-in battery password wrong; replace battery |
| 23 | Built-in battery has the default serial; replace battery |
| 24 | System voltage sensing fault; check ESC |
| 25 | Undefined |
| 26 | Flash save error; check ESC |
| 27 | ESC password wrong; replace ESC |
| 28 | Short circuit in the motor's upper MOSFET bridge; check ESC |
| 29 | Fault in the motor's lower MOSFET bridge; check ESC |
| 30 | Undefined |
| 31 | Program skip error; check ESC |
| 32–34 | Undefined |
| 35 | Vehicle has the default serial; replace ESC |
| 36 | 2+4 connector or external battery charge wire fault |
| 37 | Charge port or built-in battery charge wire fault |
| 38 | Undefined |
| 39 | Built-in battery temperature sensor fault; replace battery |
| 40 | ESC temperature sensor fault; check ESC |
| 41 | External battery temperature sensor fault; replace battery |
| 42 | External battery communication fault |
| 43 | External battery password wrong; replace battery |
| 44 | External battery has the default serial; replace battery |
