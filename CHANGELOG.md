# Changelog

## 2026.12.19.5

- **Lock the E2 Pro from Home Assistant.** The E2 Pro gets a lock entity. It only acts when
  a fresh reading shows the scooter standing still, and only reports success once the
  scooter's status shows the new state. The work mode stays read-only: the scooter
  acknowledges a written mode but keeps its own, so it only changes with the power button.
- **Entities sorted by what they are for.** Average speed and frame temperature are now
  sensors; voltage, current, remaining capacity, charge cycles, charge count and the
  connection state moved to diagnostics.
- The register probe tool can write one ESC word at a standstill (`--write INDEX=VALUE`),
  never the serial or pairing code area.

## 2026.12.19.4

- **E2 Pro work mode fixed.** The E2 Pro numbers its modes Walk (0), Drive (1), Sport (2) and
  Eco (3), not like the 1S, so Drive showed as Eco. Work mode now shows the right mode and is
  read on every poll, so a double press of the power button shows up right away.
- **E2 Pro battery entities.** The battery board answers at `0x07` while the scooter is on.
  The E2 Pro now gets battery current and power, a charging sensor, remaining and designed
  capacity, charge cycles, manufacture date, two battery temperatures, the ten cell
  voltages, and two new lifetime totals: capacity delivered (Ah) and energy delivered (kWh).
  All values were compared with the Segway app.

## 2026.12.19.3

- The counter fix of 2026.12.19.2 also accepted the integration's own frame if someone in
  Bluetooth range sent it back. A frame with a counter the integration already used is now
  accepted only when it comes from the scooter.

## 2026.12.19.2

- **One button press is enough again.** The scooter's confirmation of the power button
  could cross the next pairing request with the same message counter. It was rejected as
  a replay, so the scooter stored the key while Home Assistant kept waiting and asked for
  a second press. Only a counter the scooter itself already used now counts as a replay.
- **Notices in your language.** The pairing and connection notices were always in German.
  They now follow the language of Home Assistant (English, German, Portuguese, Italian).
  The power-button dialog recognises a request by its animation, not by a German title.
- **Status codes start hidden.** Error, warning and status flags no longer show on
  dashboards by default. Their changes still appear in the logbook.
- Battery voltage shows one decimal, as the Segway app does, and total run and ride time
  show in hours instead of seconds.

## 2026.12.19.1

- **Every E2 Pro sensor starts enabled.** A register map lists only what the scooter
  fills, so remaining range and serial no longer start disabled. The manufacturer
  reference range, which only has a value for the 1S, is no longer created for scooters
  read through a register map, and an existing one is removed.
- **No more beeping in standby.** A few minutes after the last ride the E2 Pro goes
  to standby: Bluetooth stays on, but the controller stops answering. The integration
  used to drop the connection and log in again about once a minute, and the scooter
  beeped each time. It now keeps the connection open and asks every 30 seconds until the
  scooter wakes up.
- **The E2 Pro counts as verified on hardware.** The README model table and notice say
  so, and the invitation to report the model no longer appears for it.
- **Password field in the setup form.** Setup now takes the scooter's password as an
  optional field. With a known password, from the vendor app or an earlier Home Assistant
  install, the scooter is added without pressing the power button. A malformed password
  keeps the form open with an error.
- **The automatic model choice is translated.** The model list showed the German
  "Automatisch" in every language. It now shows Automatic, Automatisch, Automático or
  Automatico. Entries saved with the old value keep working.

## 2026.12.19

- **Ninebot E2 Pro support, read-only, tested on hardware.** The E2 Pro advertises as
  `E2 Pro` plus four digits and is now recognised by that name or by its `N2AD` serial. It
  uses the chained crypto with the handshake on the dashboard (0x21) and reads battery,
  voltage, speed, status, odometer, range, run and ride time, frame temperature, firmware
  and error registers from the ESC. It has no separate battery board. Reverse-engineering
  notes are in [docs/E2_PRO_RESEARCH.md](docs/E2_PRO_RESEARCH.md).
- **Only the entities a scooter can fill.** Sensors are created only when the scooter's
  register map can read their value, so an E2 Pro no longer shows battery current, cell
  voltages, battery health or a charging sensor that would stay unknown forever. Ninebot
  families, which are read-only, no longer get lock, switch and select entities that could
  never become available. Registry entries an earlier release created for them are removed.
- The E2 Pro also reads its average speed (0x65), trip distance (0xB9) and trip power-on
  time (0xBA) from the ESC.
- **Delete a scooter from its device page.** The device page now offers Delete next to
  Disable; deleting the scooter removes its config entry as well.
- **The power-button dialog no longer flashes.** Setup used to raise the pairing notice
  before the scooter asked for the button, and took it away as soon as a connection
  dropped, so the dialog opened and closed at once. The notice now appears only while the
  scooter waits for the button, and the dialog opens only for a notice that stays. The
  dialog also follows the frontend language (English, German, Portuguese, Italian).
- **Repair notice for BlueZ link security.** The E2 Pro exposes HID over GATT, and BlueZ
  starts a pairing that the scooter refuses, which drops every connection. When that happens
  a repair issue now explains the two fixes: an ESPHome Bluetooth proxy in active mode, or
  `LEAutoSecurity=false` in BlueZ's `input.conf`. It clears itself on the first reading.
- The ESC frame temperature (0x3E) is now decoded as signed, so temperatures below 0 °C no
  longer show as about 6 500 °C.
- **Brazilian Portuguese and Italian.** The integration's setup, options, entity names and
  notices are now translated into Brazilian Portuguese (`pt-BR`) and Italian (`it`), and the
  README is available in both languages. The German README gained the E2 Pro notes and the
  support section it was missing.
- For contributors: `AGENTS.md` and `llms.txt` guide AI agents and new contributors,
  `docs/tools/ble_register_probe.py` reads a scooter's registers over the HCI user channel,
  the simulator accepts writes, and new tests import the entity platforms, the controls and
  the setup pairing for real (coverage 63 % → 75 %).
- Added [docs/NINEBOT_ES_PROTOCOL.md](docs/NINEBOT_ES_PROTOCOL.md), a cleaned transcription
  of the public Ninebot ES communication protocol with errata.

## 2026.12.10.1

- **Extended Ninebot telemetry:** classic Ninebot scooters (ES, E, F, Max G30, Max G2) now report
  additional optional registers: total charge count (BMS 0x1C), designed battery capacity
  (BMS 0x18), total run time (ESC 0x32) and total ride time (ESC 0x34). All are documented in
  the same public register tables the integration already cites. The new sensors appear in the
  Battery health and Riding groups.

## 2026.12.10

- **Charging binary sensor ([#37](https://github.com/seb5594/hass-ninebot_e_scooters-integration/issues/37)):**
  a new binary sensor shows whether the scooter is currently charging. It derives the state from
  the battery current direction (negative current = charging) and works across all supported
  protocols — Xiaomi BLE129, classic Ninebot and VCU generation.
- Consolidated duplicate import blocks in the telemetry module.

## 2026.11.18.1

- **Removed the experimental P4 (MIoT elliptic) pairing fallback.** Setup no longer tries the
  unverified ECDH handshake when the classic BLE129 handshake is not confirmed. Its exact byte
  layout was an unconfirmed reconstruction, so running it sent unverified frames to a scooter and
  could store an entry the integration could not use. The classic pairing during setup is
  unchanged; if it is not confirmed, the scooter is added unpaired and pairs on the next live
  advertisement, as before. The P4 primitives stay as an inert, documented research record.
- **The serial-number sensor is no longer forced off on every reload.** It still starts disabled
  by default, but a user who enables it by hand is no longer overridden on the next restart.
- **No blocking file read on the event loop.** The bundled translation used for entity names on
  Home Assistant releases before 2023.7 is now read through an executor during setup, so it never
  stalls the event loop.

## 2026.11.14.2

- **Setup now pairs before adding the scooter.** Selecting a scooter in the config flow (manual
  selection, automatic Bluetooth discovery, or the manual-address fallback) now tries to pair
  with it on the spot, with the same power-button notice this integration already shows later.
  The classic handshake is tried first; if it is not confirmed, the newer MIoT elliptic handshake
  is tried next on the same connection, since some newer Xiaomi scooters do not speak the classic
  one at all. If neither is confirmed, the scooter is still added, as a last resort, unpaired —
  exactly like every earlier release — and pairs itself on the next live advertisement.
- **MIoT elliptic ("P4") pairing, as a fallback only.** `protocols/research.py`'s ECDH/AES-CCM
  primitives (sourced from the E-Spoofer paper, see `docs/PROTOCOL_SOURCES.md`) move to the new
  `protocols/miot_elliptic.py` and are used, for the first time, by a real BLE session — but only
  during setup, only after the classic handshake has already failed, and only for pairing itself.
  Nothing reads or controls a scooter over this handshake yet: a scooter that pairs this way is
  added with a Repairs notice explaining that live data is not supported for it yet, and no
  Bluetooth connection is attempted for it afterwards.
- Fixed a race condition: adding a scooter manually while Home Assistant's own Bluetooth discovery
  also notices it could make the manually started setup fail with a confusing error. The two no
  longer interfere with each other while both are only in progress.

## 2026.11.14.1

- **Ninebot E2 Pro (experimental, [#18](https://github.com/seb5594/hass-ninebot_e_scooters-integration/issues/18)):**
  its handshake works with the chained crypto, so it can be selected and is read with the
  registers of the E series. Read-only. The registers are not confirmed on this scooter yet.

## 2026.11.11.1

Versions are now named after their release date: `YYYY.MM.DD.BUILD`.

- **Ninebot F3, F3 Pro and Max G3 (experimental, [#16](https://github.com/seb5594/hass-ninebot_e_scooters-integration/issues/16)):**
  this generation answers the handshake on another board and keeps its values on a vehicle
  control unit, so it connected and stayed empty. It is now read: battery level, remaining
  range and odometer on every poll, then temperature, error codes and, where the pack has its
  own board, voltage, current, capacity and charge cycles. Read-only.
- **Pairing password in the options.** A scooter remembers one session password. With the one
  the Segway app uses, Home Assistant logs in without unpairing the app. Without it, pairing
  with the power button works as before and replaces the app's password.
- A Ninebot whose handshake stays unanswered is asked on the other board. If the selected
  family does not fit the board that answers, the scooter is read as the generation it is.
- **Ninebot Max G2, D18, D28 and D38 (experimental)** use the registers of the Max G30 over the
  Ninebot serial service, which is now recognized next to the Nordic one. **F65** joins the
  F series.
- Serial numbers identify more models: ES1 to ES4, G30M, the regional E and F editions and the
  Max G2. An `N2G` serial with an unknown letter is no longer taken for an E series.
- The trip distance is no longer read on Ninebot scooters: its register differs between the F
  series and the Max G2.
- The session encryption is rewritten from the public description of the scheme and checked
  byte for byte against recorded sessions of the previous release. See `docs/LICENSING.md`.
- Shared modules moved into `helpers/`; the compatibility imports of earlier releases
  (`protocol.py`, `ninebot_crypto.py`, `model_profiles.py` and others) are removed.
- The pairing dialog is reloaded by browsers after every update without a manual version bump.
- Diagnostics list the GATT characteristics, the board that answered the handshake and whether
  the scooter already holds a session password.

## 1.0.0b5

- Prepare a release validated by the shared HASS Marketplace workflow, including HACS and Hassfest without ignored checks.
- Keep the generated Marketplace submission files available as a workflow artifact.

## Beta 4 (`1.0.0b4`)

- Renamed Xiaomi scooters are discovered: they advertise only a MiBeacon frame, so the
  manifest now matches the Xiaomi service data UUID and discovery checks the product ID
  inside the frame (Mi Electric Scooter 1S: `0x061C`). Other Xiaomi devices are rejected
  without a notification. Product IDs of further models are added to
  `XIAOMI_SCOOTER_PRODUCT_IDS` in `discovery.py`.

## Beta 3 (`1.0.0b3`)

- Renamed scooters are discovered: besides the Bluetooth name, discovery now recognizes the
  manufacturer data of the Ninebot BLE module (company IDs 0x424E and 0x434E) and serial-style
  names of newer Ninebot generations. Unrelated devices with the Nordic UART service alone are
  still ignored.
- The manufacturer reference range moved into the optional riding group and is no longer
  created by default; existing installations drop it until the group is ticked.

## Beta 2 (`1.0.0b2`)

- Leaner device page: only battery, odometer, range and connection sensors are created by
  default. Riding data, temperatures, battery health, device information and raw status codes
  are optional groups, ticked during setup or later in the options. Unticking a group removes
  its sensors.
- "Problem", "Telemetry stale", "Last telemetry" and "Scooter model" are gone. The model stays
  on the device page; every measured value still carries `last_live_telemetry` and
  `value_is_cached`.
- "Work mode" shows Drive, Eco or Sport instead of 0, 1 or 2.
- Own icon and logo, shown in Bluetooth discovery and on the integrations page from Home
  Assistant 2026.3 on.
- Bluetooth session, pairing and protocol handling are unchanged.

## Beta 1 (`1.0.0b1`)

- Technical domain changed to `ninebot_e_scooters`; one-time setup required for earlier installations.
- Pairing confirmation remains centered in the active frontend with the bundled animation.
- Existing Xiaomi session, crypto and telemetry behavior retained.
- Experimental read-only ES, Max G30, E and F profiles retained.
- Runs on Home Assistant 2023.2 and newer (Python 3.10+): release differences live in `compat.py`; releases before 2026.9 skip the active scan and advertisement replay.
- Tests also run inside a real Home Assistant core, on every release from 2023.2.5 to 2026.9.4.
- Superseded release documents, disabled historical tests and commented-out assertions removed.
- Repository metadata, badges, compatibility reports and beta release instructions added.
- HACS/manual/source ZIPs and checksums prepared through the shared workflow engine.

Additional model and firmware combinations require hardware acceptance.
