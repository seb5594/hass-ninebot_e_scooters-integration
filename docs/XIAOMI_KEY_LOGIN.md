# Xiaomi scooters that ask for their owner's key

Working notes for the Xiaomi Electric Scooter 4 Ultra, 4 Pro (2nd Gen), 5, 5 Pro and 5 Max.
This project has not read any of them itself yet. Everything below comes from public sources,
and where something is a conclusion instead of an observation, it says so.

## What is known about each model

| Model | Cloud model | Product number | Read on a real scooter by |
| --- | --- | --- | --- |
| 4 Ultra | `dreame.scooter.p2301`, `dreame.scooter.p2301g` (Germany) | `0x191A`, `0x2F2B` | nobody who published it |
| 4 Pro (2nd Gen) | `xiaomi.scooter.t2336` | `0x403D` | [mehesbalazs](https://github.com/mehesbalazs/xiaomi-scooter-4-pro-2) |
| 5 | `xiaomi.scooter.0005` | `0x5196` | [desperado0044](https://github.com/desperado0044/xiaomi-scooter-link) |
| 5 Pro | `xiaomi.scooter.5pro` | `0x50D3` | [KuziaMother](https://github.com/KuziaMother/SCOOTER_5_PRO), desperado0044 |
| 5 Max | `xiaomi.scooter.5max` | `0x52AE` | [adrisg](https://github.com/adrisg/ha-scooter), [Gadgetbridge](https://gadgetbridge.org/gadgets/scooters/xiaomi/), desperado0044 |

Cloud models and product numbers are listed on
[home.miot-spec.com](https://home.miot-spec.com/en/p/dreame.scooter.p2301).

### Why the 4 Ultra is on this list

Nobody has published a reading of a 4 Ultra so far. This is what speaks for it working like
the others:

- [M365 Dashboard](https://play.google.com/store/apps/details?id=adriandp.m365dashboard), an
  Android app without public source code, has supported it as a beta since November 2026. Its
  store page says that newer scooters "require their cloud key", and that the app warns "if
  your Xiaomi isn't linked to Mi Home or the PIN is wrong". Key and PIN are exactly what the
  login below asks for. The app itself was not taken apart.
- robocoffee.de counts it [among the scooters made by Brightway](https://robocoffee.de/?p=424),
  like the [4 Pro (2nd Gen)](https://robocoffee.de/?p=897), and describes
  [the Bluetooth module they share](https://robocoffee.de/?p=436): a Realtek RTL8762C next to
  Xiaomi's security chip MJA1.
- The [firmware version of a 4 Ultra](https://github.com/argusblack/mi-fw-info/issues/5),
  `2.5.3_0037.0018`, is built like the `2.7.0_0015.0016` of a 5 Max.
- Xiaomi's public specification of it ends after the device information, as it does for the
  other four. The Elite, the 5 Plus and most of the 6 series, which number their values
  differently, have a complete one.

That is a good reason to try it, not a proof. The scooter names a type along with every value,
so a value of another type, or one that no scooter can have, is dropped instead of shown. And
nothing is ever written to these scooters.

## Recognition

Every Xiaomi device broadcasts service data under `0xFE95`. Bytes 2 and 3 are the product
number, little-endian. The Bluetooth name says less: a 5 Max calls itself
`xiaomi.scooter.5max`, a 4 Pro (2nd Gen) only `dreame scooter`. So the integration looks the
product number up first (`models/xiaomi_products.py`) and falls back to a name that is a cloud
model.

## The key

There is no pairing with a button. A scooter that was added in Mi Home belongs to that Xiaomi
account, and the account keeps a key of 32 bytes for it. Whoever has the key may log in.

- `POST /share/askbluetoothkey` with `{"type": "own", "did": …, "keyid": 0}` returns the key and
  its `encrypt_type`. Every region has its own servers.
- `encrypt_type` 1 means that the key is protected with the PIN the owner chose in Mi Home:
  AES-128-CBC without padding, with MD5 of the PIN as key and a fixed IV. 0 means that it is not.
- Other tools call the protected key "encrypted BLE key" and the unlocked one "LTMK". The
  "beacon key" (or bindkey) of the same account is shorter and does not open a scooter.
- Adding the scooter in Mi Home again changes the key. The scooter then answers a login with
  `0x22`.

Home Assistant fetches the key once during setup. The owner signs in on Xiaomi's own page, by QR
code or link, so the password never passes through Home Assistant. What Xiaomi hands out in
return stays in memory while the dialog is open. Whoever would rather not sign in can paste a
key that another tool has read. The entry keeps the unlocked key and the cloud model, neither the
PIN nor the sign-in. After two refusals in a row Home Assistant asks for the current key.

## Login

Characteristics of the service `0xFE95`:

| Characteristic | Purpose |
| --- | --- |
| `0x0004` | Version of the Bluetooth module, readable without a login |
| `0x0010` | Start of the login and its result |
| `0x0016` | Login messages |
| `0x001A` | Requests to the scooter |
| `0x001B` | Replies of the scooter |

```text
to 0x0010     A4                            ask for the transfer limits
from 0x0016   00 00 04 kind packets size    the limits, about 1.5 s after the connection
to 0x0016     00 00 05 kind packets size    accepted
              pause of 0.6 s or more, an earlier start is ignored
to 0x0010     20 00 00 00                   start
to 0x0016     channel 3, 64 bytes           X and Y of a new P-256 key
from 0x0016   channel 3, 64 bytes           the same of the scooter
to 0x0016     channel 5, 8 bytes            proof of knowing the key
from 0x0010   21 accepted, 22 wrong key, 23 failed
```

Both sides derive 64 bytes with HKDF-SHA256 from the ECDH secret followed by the key of the
account, salt `smartcfg-login-salt`, info `smartcfg-login-info`:

| Bytes | Use |
| --- | --- |
| 0–15 | AES-CCM key of the scooter |
| 16–31 | AES-CCM key of the host |
| 32–35 | First four bytes of every nonce of the scooter |
| 36–39 | First four bytes of every nonce of the host |

The proof is the CRC-32 of the scooter's 64 bytes, encrypted with the key of the host and the
nonce `10 11 … 1B`. All tags are four bytes long. Later messages start with a counter of two
bytes; their nonce is the four bytes from above, four zeros and the counter as four bytes.

This is not the exchange of the older models described as P4 in
[PROTOCOL_SOURCES.md](PROTOCOL_SOURCES.md). There both sides agree on a key while pairing; here
the key comes from the account.

## Reading

```text
request   length | 0x2000 (u16)  number (u16)  02  count   then per value: service u8, property u16
reply     length | 0x2000 (u16)  number (u16)  03  count   then per value: service u8, property u16,
          status u16 and, if the status is 0, type << 12 | length (u16) and the value
```

Status `0xF05D` stands for an unknown service, `0xF05F` for an unknown property.

**An address takes three bytes, and one request can ask for several.** Some projects append an
empty value to every address, five bytes in all, and found that the scooter answers the first
one only. A reply of a 5 Max in the tests of adrisg/ha-scooter shows what happens: six
properties were asked for and six answers came back, but from the second one on they belong to
the addresses that result from reading the same bytes in steps of three. Gadgetbridge, which
follows recorded traffic of Mi Home, sends three bytes as well. The integration therefore asks
for eight properties at a time and goes back to single ones if a scooter stays silent.

The scooter also reports changes on its own. Such messages have to be acknowledged, or it stops
answering; their content is not used.

## Values

| Property | Reading | Type | Unit |
| --- | --- | --- | --- |
| 1.1 | Ride mode: 2 Drive, 3 Sport, 11 Walk | uint8 | |
| 1.2 | Battery level | uint8 | % |
| 1.3 | Remaining capacity | uint16 | mAh |
| 1.4 | Voltage | float | 0.01 V |
| 1.5 | Current, negative while charging | float | 0.01 A |
| 1.7 | Remaining range | float | 0.01 km |
| 1.8 | Error code | uint8 | |
| 1.9 | Trip distance | float | 0.01 km |
| 2.1 | Average speed | float | 0.01 km/h |
| 2.6 | Odometer | float | 0.01 km |
| 3.2, 3.3 | Temperature of the battery and of the scooter | int8 | °C |
| 3.10 | Charging | bool | |
| 3.11 | Charge cycles | uint8 | |
| 3.12 | Battery health | uint8 | % |
| 4.3, 4.4, 4.5 | Battery firmware, serial number, firmware | text | |
| 4.7 | Battery history; the first six hex digits are the energy taken from it | text | Wh |

The current speed is not among them. The 5 knows none of the properties of service 4, as
desperado0044 found out, so its serial number and versions stay unknown.

Two properties must never be asked for or written, not even in a test on hardware: **3.6 is the
pairing secret of the owner, and 4.6 resets the scooter.** The code of this integration only
knows how to read, and a test makes sure that neither of them is in the list.

## Behaviour that shaped the integration

Observed on a 5 Max by adrisg, unless noted otherwise:

- It takes one connection at a time and stops advertising meanwhile. As long as Home Assistant is
  connected, Mi Home cannot be, and the other way round.
- It advertises around the clock, even switched off. It then still accepts a login, but every
  reading is a snapshot from the moment it was switched off. Not even a charger changes that.
- No property tells whether it is switched on. Only readings that move do, and two of them 20
  seconds apart can be the same on a running scooter.
- Reading does not wake it up. Switching it on ends an open connection, and for about half a
  minute it accepts the login without answering.

Hence the short visits: the integration connects, reads, and stays connected only as long as the
readings move. If they stand still for a minute it hangs up and comes back every five minutes, so
Mi Home can connect in between. The price is that charging a scooter that is switched off goes
unnoticed until it is switched on.

## What is missing

A 4 Ultra. If you own one, set it up and
[tell how it went](https://github.com/seb5594/hass-ninebot_e_scooters-integration/issues/new?template=scooter-report.yml&model=Xiaomi%20Electric%20Scooter%204%20Ultra).
The diagnostics file answers most questions: `stage` and `last_error` show how far the login
got, `properties` lists what the scooter answered for every address, with its type and whether
the value was used. Of texts only the length is noted, because they may be serial numbers.
