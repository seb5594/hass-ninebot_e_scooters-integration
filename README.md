<!-- header:begin (generated from project metadata) -->
<h1 align="center">
  <img src="https://raw.githubusercontent.com/seb5594/hass-ninebot_e_scooters-integration/main/custom_components/ninebot_e_scooters/brand/logo@2x.png" alt="Ninebot E-Scooters" width="160" height="160">
  <br>
  Ninebot E-Scooters
</h1>

<p align="center">
  <a href="https://my.home-assistant.io/redirect/hacs_repository/?owner=seb5594&amp;repository=hass-ninebot_e_scooters-integration&amp;category=integration"><img src="https://img.shields.io/static/v1?label=HACS%20%C2%B7%20Marketplace&amp;message=Add%20integration&amp;color=41BDF5&amp;logo=homeassistantcommunitystore&amp;logoColor=white&amp;style=for-the-badge" alt="HACS · Marketplace" height="28"></a>
  <a href="https://github.com/seb5594/hass-ninebot_e_scooters-integration/actions/workflows/compat.yml"><img src="https://img.shields.io/static/v1?label=home%20assistant&amp;message=%E2%89%A5%202023.2.0&amp;color=1877A5&amp;style=for-the-badge" alt="home assistant" height="28"></a><br>
  <a href="https://github.com/seb5594/hass-ninebot_e_scooters-integration/releases/tag/2026.12.23.1"><img src="https://img.shields.io/static/v1?label=integration%20version&amp;message=2026.12.23.1&amp;color=1877A5&amp;style=for-the-badge" alt="integration version" height="28"></a>
  <a href="https://github.com/seb5594/hass-ninebot_e_scooters-integration/releases"><img src="https://img.shields.io/github/downloads/seb5594/hass-ninebot_e_scooters-integration/2026.12.23.1/total?label=downloads&amp;color=1877A5&amp;style=for-the-badge" alt="downloads" height="28"></a><br>
  <a href="https://github.com/seb5594/hass-ninebot_e_scooters-integration/stargazers"><img src="https://img.shields.io/github/stars/seb5594/hass-ninebot_e_scooters-integration?label=stars&amp;style=flat" alt="stars" height="20"></a>
  <a href="https://github.com/seb5594/hass-ninebot_e_scooters-integration/forks"><img src="https://img.shields.io/github/forks/seb5594/hass-ninebot_e_scooters-integration?label=forks&amp;style=flat" alt="forks" height="20"></a>
  <a href="https://github.com/seb5594/hass-ninebot_e_scooters-integration/actions/workflows/ci.yml"><img src="https://img.shields.io/github/actions/workflow/status/seb5594/hass-ninebot_e_scooters-integration/ci.yml?branch=main&amp;label=checks&amp;style=flat" alt="checks" height="20"></a>
  <img src="https://img.shields.io/static/v1?label=tests&amp;message=662%20passed&amp;color=2F855A&amp;style=flat" alt="tests" height="20">
  <a href="https://github.com/seb5594/hass-ninebot_e_scooters-integration/issues"><img src="https://img.shields.io/github/issues/seb5594/hass-ninebot_e_scooters-integration?label=issues&amp;style=flat" alt="issues" height="20"></a><br>
  <a href="https://paypal.me/seb5594"><img src="https://img.shields.io/static/v1?label=Support&amp;message=PayPal&amp;color=0070BA&amp;logo=paypal&amp;logoColor=white&amp;style=for-the-badge" alt="PayPal" height="24"></a>
  <a href="https://buymeacoffee.com/seb5594"><img src="https://raw.githubusercontent.com/seb5594/Home-Assistant-Apps/473dc258f963096745aac327df54950eb9b59066/.github/assets/support-beer.svg" alt="Buy me a beer" height="24"></a><br>
  <a href="https://github.com/seb5594/hass-ninebot_e_scooters-integration#license"><img src="https://img.shields.io/github/license/seb5594/hass-ninebot_e_scooters-integration?label=license&amp;style=flat" alt="license" height="20"></a>
</p>
<!-- header:end -->

[🇬🇧 English](README.md) · [🇩🇪 Deutsch](docs/README.de.md) · [🇧🇷 Português](docs/README.pt-BR.md) · [🇮🇹 Italiano](docs/README.it.md)

> [!IMPORTANT]
> **Only 3 of 14 model groups have been verified on real hardware so far.** Do you own another
> one? Please [tell me in two minutes whether it works](https://github.com/seb5594/hass-ninebot_e_scooters-integration/issues/new?template=scooter-report.yml).
> It is a short form, and a report that everything works helps as much as a bug report.

Local Home Assistant integration for Ninebot/Segway e-scooters and compatible Xiaomi models.
Everything runs over Bluetooth, without a cloud. Only the newest Xiaomi scooters need their key
from the Xiaomi account of the owner once, during setup.

The reference device is a Xiaomi 1S with BLE 1.29 and DRV 1.28. A Xiaomi Pro 2 (telemetry only) and
a Ninebot E2 Pro (with the lock as its only control) are verified on hardware as well. Other
profiles are experimental and need hardware feedback. The integration keeps a working Bluetooth
session alive and reuses stored keys.

## Models and firmware

| Model / family | Protocol / firmware | Features | Status |
| --- | --- | --- | --- |
| Xiaomi 1S | 5A A5, BLE129 / DRV1.28 | Telemetry and guarded controls | Reference device |
| Xiaomi Pro 2 | 5A A5, BLE129 | Telemetry | Verified on hardware · [report](https://github.com/seb5594/hass-ninebot_e_scooters-integration/issues/new?template=scooter-report.yml&model=Xiaomi%20Mi%20Electric%20Scooter%20Pro%202) |
| Xiaomi Essential | 5A A5, BLE129 | Telemetry | Hardware test pending · [report](https://github.com/seb5594/hass-ninebot_e_scooters-integration/issues/new?template=scooter-report.yml&model=Xiaomi%20Mi%20Electric%20Scooter%20Essential) |
| Xiaomi M365, four-dot display | Unencrypted 55 AA | Telemetry | Hardware test pending · [report](https://github.com/seb5594/hass-ninebot_e_scooters-integration/issues/new?template=scooter-report.yml&model=Xiaomi%20M365%20%28four-dot%20display%29) |
| Xiaomi M365 Pro | 5A A5, BLE110/122 | Telemetry | Hardware test pending · [report](https://github.com/seb5594/hass-ninebot_e_scooters-integration/issues/new?template=scooter-report.yml&model=Xiaomi%20M365%20Pro) |
| Xiaomi 4 Ultra | Key from the Xiaomi account ([notes](docs/XIAOMI_KEY_LOGIN.md)) | Read-only telemetry | Experimental, no report yet · [report](https://github.com/seb5594/hass-ninebot_e_scooters-integration/issues/new?template=scooter-report.yml&model=Xiaomi%20Electric%20Scooter%204%20Ultra) |
| Xiaomi 4 Pro (2nd Gen) / 5 / 5 Pro / 5 Max | Key from the Xiaomi account ([notes](docs/XIAOMI_KEY_LOGIN.md)) | Read-only telemetry | Experimental, no report yet · [report](https://github.com/seb5594/hass-ninebot_e_scooters-integration/issues/new?template=scooter-report.yml&model=Xiaomi%20Electric%20Scooter%204%20Pro%20%282nd%20Gen%29%20%2F%205%20%2F%205%20Pro%20%2F%205%20Max) |
| Ninebot ES1 / ES2 / ES3 / ES4 | 5A A5, BLE109/110 | Read-only word registers | Experimental · [report](https://github.com/seb5594/hass-ninebot_e_scooters-integration/issues/new?template=scooter-report.yml&model=Ninebot%20ES1%20%2F%20ES2%20%2F%20ES3%20%2F%20ES4) |
| Ninebot Max G30 / G30P / G30D / G30E / G30LP / G30LE / G30LD | 5A A5, BLE110/113/114 | Read-only word registers | Experimental · [report](https://github.com/seb5594/hass-ninebot_e_scooters-integration/issues/new?template=scooter-report.yml&model=Ninebot%20Max%20G30%20family) |
| Ninebot E22 / E25 / E45 | 5A A5, BLE209/213 | Read-only word registers | Experimental · [report](https://github.com/seb5594/hass-ninebot_e_scooters-integration/issues/new?template=scooter-report.yml&model=Ninebot%20E22%20%2F%20E25%20%2F%20E45) |
| Ninebot E2 Pro | 5A A5, dashboard handshake, ESC and battery registers ([notes](docs/E2_PRO_RESEARCH.md)) | Word registers and lock; local BlueZ needs `LEAutoSecurity=false` or an active ESPHome proxy | Verified on hardware · [report](https://github.com/seb5594/hass-ninebot_e_scooters-integration/issues/new?template=scooter-report.yml&model=Ninebot%20E2%20Pro) |
| Ninebot F20 / F25 / F30 / F40 / F65 | 5A A5, BLE307, PC address | Read-only word registers | Experimental · [report](https://github.com/seb5594/hass-ninebot_e_scooters-integration/issues/new?template=scooter-report.yml&model=Ninebot%20F20%20%2F%20F25%20%2F%20F30%20%2F%20F40) |
| Ninebot Max G2 / D18 / D28 / D38 | 5A A5, Ninebot serial service | Read-only word registers | Experimental, no report yet · [report](https://github.com/seb5594/hass-ninebot_e_scooters-integration/issues/new?template=scooter-report.yml&model=Ninebot%20Max%20G2%20%2F%20D18%20%2F%20D28%20%2F%20D38) |
| Ninebot F3 / F3 Pro / Max G3 | 5A A5, VCU board numbering | Read-only VCU registers | Experimental, no report yet · [report](https://github.com/seb5594/hass-ninebot_e_scooters-integration/issues/new?template=scooter-report.yml&model=Ninebot%20F3%20%2F%20F3%20Pro%20%2F%20Max%20G3) |

These BLE versions come from public implementations. They do not guarantee compatibility with
every region, dashboard or firmware variant. Not supported are Xiaomi BLE132 with 5A AB, every
other Xiaomi of the 3, 4 and 6 series, the Xiaomi Elite and 5 Plus, and the Ninebot F2, E2 and
E2 Plus, ZT3, GT and P series. Model notes in the research catalog do not mean support.

Ninebot scooters report battery level, current, voltage, battery temperatures and the status
word. Range, odometer, firmware, errors and battery health are queried step by step. Current speed
(except on the E2 Pro), external ES batteries and write control for Ninebot (except the E2 Pro's
lock) are not implemented yet. Sensors that a Ninebot model cannot fill are not created; a value
the scooter does not answer stays unknown.

### Ninebot F3, F3 Pro and Max G3

This generation numbers its boards differently and keeps its values on a vehicle control unit.
The integration reads battery level, remaining range and odometer on every poll; temperature,
error codes and, where the pack has its own board (F3), voltage, current, capacity and charge
cycles follow step by step. A scooter set to **Automatic** is recognized by the board that
answers and shown as "Ninebot F3 / Max G3".

The scooter remembers **one** session password. There are two ways to connect:

- **Pair with the power button.** Home Assistant sets its own password. The Segway app then has
  to be paired again, which in turn replaces the password of Home Assistant. Owners report that
  this generation often ignores the button press, so several attempts can be necessary.
- **Use the password of the Segway app.** Enter it as **Scooter password** during setup or later
  under **Configure** (32 hex characters). Home Assistant then logs in like the app does and both
  keep working.
  The password never leaves the phone, so it has to be read from a Bluetooth capture or a phone
  backup; [ha-ninebot](https://github.com/BobMcGlobus/ha-ninebot) and
  [ha-segway-ninebot](https://github.com/camilo-sx/ha-segway-ninebot) publish tools for that.

### Xiaomi 4 Ultra, 4 Pro (2nd Gen), 5, 5 Pro and 5 Max

These scooters cannot be paired with a button. They only answer someone who has their key, and
that key is kept in the Xiaomi account of the owner. Add the scooter in the Mi Home app first. The
setup dialog of Home Assistant then fetches the key once:

1. Scan the QR code or open the link, and allow the sign-in with the account that added the
   scooter. Home Assistant never sees your password and forgets the sign-in afterwards.
2. Enter the PIN you set for the scooter in Mi Home. It unlocks the key and is not stored.

From then on everything stays local. If you already have the key from another tool, you can enter
it instead. When the scooter is added in Mi Home again, its key changes, and Home Assistant asks
for the new one.

- **Read-only:** battery, range, odometer, voltage, current, temperatures, battery health, charge
  cycles, trip, ride mode and error code are read; nothing can be switched. The scooter does not
  tell its current speed.
- **Mi Home keeps working:** the scooter takes only one connection at a time. Home Assistant
  therefore stays connected only while the values change, and checks on a parked scooter every
  five minutes.
- **Switched off, it repeats old values:** the scooter still answers, but with what it measured
  last. Values that have not changed for ten minutes are therefore
  [marked as remembered](#connection-and-values). Charging is only noticed while it is switched on.

Other projects have shown on real scooters that this works for all of them but the 4 Ultra.
Everything known about the 4 Ultra points to the same protocol, but nobody has confirmed it yet.
If you own one, please
[tell me how it went](https://github.com/seb5594/hass-ninebot_e_scooters-integration/issues/new?template=scooter-report.yml&model=Xiaomi%20Electric%20Scooter%204%20Ultra).
What is proven and what is not is written down in [XIAOMI_KEY_LOGIN.md](docs/XIAOMI_KEY_LOGIN.md).

## Installation

Requirements: **Home Assistant 2023.2 or newer** and a Bluetooth adapter or an active ESPHome
Bluetooth proxy. Disconnect other scooter apps before setup. Home Assistant before 2026.6 cannot
request a one-shot active scan, and before 2026.8 it cannot replay the newest sighting. The
integration then waits for the scooter's next advertisement, so connecting can take a little longer.

1. Install through HACS or the Marketplace (see below), or manually from the Home Assistant
   terminal (SSH or Terminal app). These commands fetch the newest release:

   ```bash
   cd /config
   mkdir -p custom_components/ninebot_e_scooters
   wget -O /tmp/ninebot_e_scooters.zip \
     https://github.com/seb5594/hass-ninebot_e_scooters-integration/releases/latest/download/ninebot_e_scooters.zip
   unzip -o /tmp/ninebot_e_scooters.zip -d custom_components/ninebot_e_scooters
   rm /tmp/ninebot_e_scooters.zip
   ```

   Then restart Home Assistant. Older versions are listed under
   [releases](https://github.com/seb5594/hass-ninebot_e_scooters-integration/releases).
2. Switch the scooter on. Home Assistant usually finds it by itself and offers it under
   **Settings → Devices & services**. If it does not, choose **Add integration** there and search
   for **Ninebot E-Scooters**. Select the matching model and tick any additional sensors you want
   (see below).
3. Press the power button once, briefly, only when the centered pairing prompt appears. Newer
   Xiaomi scooters ask for [their key](#xiaomi-4-ultra-4-pro-2nd-gen-5-5-pro-and-5-max) instead.

HACS and Marketplace: search for **Ninebot E-Scooters** in HACS (Home Assistant 2026.10 and older)
or in **Settings → Marketplace** (2026.11 and newer), or use the **HACS · Marketplace** button above,
then download it; the newest release is installed. If the search does not find it, add
`https://github.com/seb5594/hass-ninebot_e_scooters-integration` as a custom repository (category
**Integration**) in the same place first. `ninebot_e_scooters.zip` contains the integration directly
in the ZIP root and serves HACS and manual installs alike.

**Migrating from `xiaomi_scooter`:** the new technical domain is `ninebot_e_scooters`. This is
not an automatic update of the old config entry. Create a Home Assistant backup first, note your
current entity IDs and remove the old integration. Remove the old component folder, install the
new one and set the scooter up again. Pairing has to be confirmed again. Afterwards check entity
IDs and automations. Both integrations must not connect to the same scooter at the same time.
Do not edit files under `.storage` by hand.

Scooters are recognized by the data their Bluetooth module broadcasts and not only by their name,
so a renamed scooter is discovered as well. If no device is found: search again, or enter the
Bluetooth address and the exact advertised Bluetooth name. The name is part of the encryption and
can differ from the device name you chose yourself.

If another scooter takes the place of the current one, choose **Reconfigure** in the menu of the
integration (Home Assistant 2024.4 or newer). The polling interval and the additional sensors stay
as they are.

## Connection and values

The default polling interval is ten seconds; the options allow five to 120 seconds. For a parked
scooter 20–30 seconds is often enough.

A working session stays open, except with the
[newer Xiaomi scooters](#xiaomi-4-ultra-4-pro-2nd-gen-5-5-pro-and-5-max). After an interruption
the next attempt needs a fresh Bluetooth sighting. A Ninebot that still knows the password from the
first pairing is logged in with it, without pressing the power button. Other stored sessions are
checked with an encrypted read first. Timeouts do not replace the app key. Repeated failures
lengthen the pause; an unconfirmed pairing is retried after one minute at the earliest. This is
meant to reduce unnecessary reconnects. Connection tones triggered by the firmware can still occur.

Battery level, capacity, voltage, current and power, the odometer, the range reported by the
scooter, the charging state and the connection are always created. Further sensors come in groups
that start switched off, because they barely change while the scooter is parked: riding data
(including the 1S reference range estimate), temperatures, battery health, device information and
raw status codes. Tick them during setup or later under **Configure**; unticking a group removes
its sensors again. With the Xiaomi models that need no key, the reported range, the cell voltages
and the serial number start disabled; you can enable them on the device page.

The device page also shows the model and the firmware. Versions, the serial number and the
manufacture date of the battery are read again after every new connection, with the newer Xiaomi
scooters once a day. A firmware update or a new battery therefore shows up by itself.

Every measured value carries `value_is_cached`, which is `false` as long as the scooter delivers
readings. When the connection is lost or nothing new has arrived for ten minutes, the last values
stay visible: `value_is_cached` turns `true` and `last_live_telemetry` tells when they were read.
The state "Charging" is the only exception: ten minutes after the last reading it becomes unknown,
because the scooter may have been unplugged in the meantime. The 1S reference range is a simple
estimate from the battery percentage.

Lock, tail light, recuperation, ride mode and cruise control stay limited to the confirmed
Xiaomi 1S profile. The Ninebot E2 Pro can be locked and unlocked as well; all other models are
read-only and get no controls. Controls need current standstill telemetry and confirmed read-back.

### Ninebot E2 Pro with BlueZ

The E2 Pro also presents itself as a Bluetooth keyboard (HID). BlueZ asks it to pair as soon as
it sees that, the scooter refuses and the connection drops. The integration then shows a repair
notice. Use one of these:

- an ESPHome Bluetooth proxy with `active: true`, closer to the scooter than the adapter; or
- on the Bluetooth host, `LEAutoSecurity=false` in the `[General]` section of
  `/etc/bluetooth/input.conf`, then restart the Bluetooth service.

Details in [E2_PRO_RESEARCH.md](docs/E2_PRO_RESEARCH.md).

In standby the E2 Pro keeps Bluetooth on, but its controller stops answering. The integration
then keeps the connection open and asks again every 30 seconds, because every new connection
makes the scooter beep. The last values stay shown until it wakes up.

## When the connection hangs

- Disconnect other Bluetooth apps; keep the scooter switched on and close to the adapter while pairing.
- Check the exact Bluetooth name, model and firmware.
- Press the button only after the prompt and wait out the retry pause.
- Do not reload repeatedly or delete the stored key.
- Download the diagnostics from the integration menu and state model, BLE/DRV, adapter/proxy and what happened.

Enable debug logging if needed:

```yaml
logger:
  logs:
    custom_components.ninebot_e_scooters: debug
```

## Check compatibility and help out

1. Note model, region and BLE/DRV/BMS version in the manufacturer app.
2. Pick the matching profile and check telemetry only at first. Compare battery level, voltage,
   temperature and odometer with the manufacturer app; use the apps one after the other.
3. Test a Home Assistant restart, a scooter restart and a brief range interruption.
4. [Create a model report](https://github.com/seb5594/hass-ninebot_e_scooters-integration/issues/new?template=model-support.yml):
   attach the result, firmware, adapter/proxy and sanitized diagnostics.

If your model has not been verified yet, Home Assistant asks you once for a short report after three
days of readings: with a notice under **Repairs**, which you can ignore.

An identical Bluetooth name or a successful GATT connection does not prove protocol
compatibility. Missing values, repeated pairing prompts or a differing frame are helpful
feedback as well.

[Detailed test procedure](docs/COMPATIBILITY.md) ·
[Development and model templates](docs/CONTRIBUTING.md) ·
[Architecture](docs/ARCHITECTURE.md) · [Release guide](docs/RELEASING.md) ·
[Changelog](CHANGELOG.md)

## Acknowledgements

Many thanks to **ScooterHacking** for the reverse engineering, the
[wiki](https://wiki.scooterhacking.org/doku.php?id=nbdocs) and the detailed
[Ninebot ES Scooter Protocol PDF](https://wiki.scooterhacking.org/lib/exe/fetch.php?media=ninebot_es_scooter_protocol_918.pdf)
(transcribed in [NINEBOT_ES_PROTOCOL.md](docs/NINEBOT_ES_PROTOCOL.md)).
This documentation is the project's most important protocol source. The newer Xiaomi scooters
work thanks to [adrisg](https://github.com/adrisg/ha-scooter),
[mehesbalazs](https://github.com/mehesbalazs/xiaomi-scooter-4-pro-2),
[wajo666](https://github.com/wajo666/homeassistant-xiaomi-scooter-elite),
[KuziaMother](https://github.com/KuziaMother/SCOOTER_5_PRO),
[desperado0044](https://github.com/desperado0044/xiaomi-scooter-link) and
[Gadgetbridge](https://gadgetbridge.org/gadgets/scooters/xiaomi/), who published what they found
out about their own scooters. Where the code originates and which third-party licenses apply is
listed in the [provenance notes](docs/THIRD_PARTY.md).

<!-- support:begin (generated, shared text) -->
## Say thanks ☕

I spend a lot of my free time building these projects because I genuinely enjoy turning new Home Assistant ideas into something useful and sharing them with the community. Many of the smart home gadgets I buy end up here sooner or later – preferably local and cloud-free! As much as I enjoy it, there is still a lot of time and work behind each project.

If you like one of my projects or it makes your everyday life a little easier, a GitHub star ⭐, feedback or a hot drink for my next sleepless night would mean a lot to me. Every bit of support keeps me motivated to bring more ideas to life!

[![PayPal](https://img.shields.io/static/v1?label=Support&message=PayPal&color=0070BA&logo=paypal&logoColor=white&style=for-the-badge)](https://paypal.me/seb5594) [![Buy me a beer](https://raw.githubusercontent.com/seb5594/Home-Assistant-Apps/473dc258f963096745aac327df54950eb9b59066/.github/assets/support-beer.svg)](https://buymeacoffee.com/seb5594)
<!-- support:end -->

<!-- license:begin (generated from the license file) -->
## License

[![license](https://img.shields.io/static/v1?label=license&message=MIT&color=5B6770&style=flat)](LICENSE)

Published under the [MIT License](LICENSE).
<!-- license:end -->
