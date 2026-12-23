# Changelog

## 2026.12.23.1

- **Xiaomi 4 Ultra, 4 Pro (2nd Gen), 5, 5 Pro and 5 Max, as an experiment.** These scooters know no
  pairing with a button. They only answer a host that has the key the Xiaomi account of the owner
  keeps for them. Setup recognizes them by their product number and fetches that key once: scan a
  QR code or open a link, allow the sign-in on Xiaomi's own page, enter the PIN of the scooter.
  Home Assistant never sees the password and stores neither the sign-in nor the PIN. A key that
  another tool has read can be entered as well. From then on everything runs over Bluetooth, as
  with every other model.
- **What they show:** battery level, charging state, remaining capacity, range, odometer, voltage,
  current and power. With the optional sensor groups also temperatures, battery health, charge
  cycles, energy delivered, average speed, trip distance, ride mode, error code, serial number and
  versions. They are read-only; no setting is ever written. The current speed is not available.
- **Mi Home keeps working next to it.** Such a scooter takes one connection at a time, so Home
  Assistant only stays connected while the values change and otherwise looks every five minutes. The
  connection sensor stays on in between.
- **A changed key is noticed.** Adding the scooter in Mi Home again gives it a new key. After two
  refusals Home Assistant asks for it and leaves the scooter alone until then.
- **Renamed Xiaomi scooters are found.** So far only the 1S was recognized by its product number,
  whatever name it had been given. Now the M365, M365 Pro, Pro 2 and Essential are as well.
- **Not yet confirmed for the 4 Ultra.** Other projects have read the four sibling models on real
  scooters. What is known about the 4 Ultra points to the same protocol, but nobody has published a
  reading of it. If you own one, please report how it went.
  [docs/XIAOMI_KEY_LOGIN.md](docs/XIAOMI_KEY_LOGIN.md) tells what is proven and what is not.
- **A firmware update or a new battery shows up.** Versions, serial number, date of manufacture
  and designed capacity were read once and then kept, on a Ninebot, M365 and M365 Pro even across
  restarts of Home Assistant. They are now read again on every new connection, and the device page
  follows the firmware version.
- **The battery health of an M365 and M365 Pro moves again.** It never went beyond its first
  reading. It is now refreshed every two minutes while the scooter is connected.
- **One warning instead of hundreds.** If a reply cannot be decoded, for example because a
  replacement battery knows no date of manufacture, the log says so once per register and no longer
  every two minutes.
- **The installation command fetches the newest release.** The one in the README still named
  2026.11.11.1. If you installed the integration with it, run the new one to get up to date.

## 2026.12.23

- **No more button presses after the first pairing.** A Max G2 remembers the password Home
  Assistant gave it, but the integration offered the same password again on every reconnect,
  and the scooter answered by asking for the power button (or the headlight switch) each time.
  Every Ninebot that reports a stored password is now logged in with it directly, the way the
  Segway app does it. If the scooter has forgotten the password or knows another one, for
  example after pairing with the app, the button request still appears once. (#42)
- **Setup copes with a shaky connection.** A link that broke while the setup dialog was still
  preparing it ended in "unknown error". The scooter is now added all the same and pairs as soon
  as it is back in range. While waiting for the button, the dialog asks the scooter once a second
  instead of as fast as it answers; the flood could swallow the confirmation.
- **A parked scooter no longer fills the database.** Every sensor carried the time of the last
  poll as an attribute, so Home Assistant recorded all of them again on every poll. At the
  default interval that was about 60,000 rows a day for a connected scooter, and more than 200,000
  with all sensor groups, even if no value changed. `last_live_telemetry` now appears only next to
  remembered values, when `value_is_cached` is `true`. Templates that need the time of a live
  reading can use `last_reported` of the state instead. Values of a scooter in standby count as
  cached after ten minutes.
- **The scooter comes back after a restart.** With a local Bluetooth adapter the connection
  stayed open when Home Assistant stopped, and a connected scooter does not advertise, so the
  next start could wait for it in vain. The scooter is now released when Home Assistant stops,
  and a connection left over from a crash is closed before the first scan.
- **Fewer writes to the SD card.** The last readings were saved every minute while the scooter
  was connected. They are now written every 15 minutes at most, and still at once when Home
  Assistant stops or the integration is reloaded.
- **No more waiting for boards that are asleep.** Every unanswered read costs 1.2 seconds, and
  a Ninebot with a sleeping or missing board was asked for each of its registers all the same.
  Two unanswered reads now settle it, and one read per poll notices when the board is back: an E2
  Pro in standby keeps the connection busy for 2.4 instead of 7.2 seconds. Registers a model does
  not know are no longer asked for again right after every reconnect; the diagnostics list them
  as `unanswered_registers`.
- **Quieter logs.** Every radio frame wrote its own `info` line, about 15 per update. Those are
  `debug` lines now, so a log at `info` shows connections and problems only.
- **Values you can read.** Cell voltages show millivolts; with one decimal the difference between
  the cells was always 0.0 V. Readings no longer carry digits the scooter never sent, such as
  30.200000000000003 km/h, and battery power is rounded to 0.1 W. The uptime of a Xiaomi scooter
  no longer turns negative after nine hours, for example while it charges overnight.
- **No endless charging.** A scooter that went out of reach while it was charging stayed
  "charging" until the next connection, however long that took. After ten minutes without a
  reading the state becomes unknown.
- **Replace a scooter without leftovers.** *Reconfigure* now hands the entry over completely:
  its title, its model and the ID by which Home Assistant recognises a scooter follow the new
  one. The form asks for the model where the scooter's name does not tell it, and takes the
  password if it is known. Before, Home Assistant kept offering the new scooter as a new device,
  read it with the model of the old one and ended with an untranslated message. The page of the
  previous scooter stays, with its history, until it is deleted there. Entries that were changed
  with an earlier release correct themselves.
- **A typo no longer selects another scooter.** With several scooters in range, a mistyped
  password brought the setup form back with the first one selected.
- **Refused commands say why, in your language.** Locking a moving scooter, for example, always
  answered in German on a Xiaomi 1S and always in English on an E2 Pro. These messages are now
  translated like the rest of the integration. Home Assistant before 2023.12 shows them in English.
- **Browser tabs rest.** The script behind the pairing dialog kept looking for its connection
  once a second in every open Home Assistant tab. It stops as soon as it is connected. On releases
  before 2023.6, which cannot answer it, it sent a request to the server every second.
- **Diagnostics keep more to themselves.** The diagnostics file hides the scooter's address, name
  and serial number, but an error message in it could still show the name, which ends with digits
  of the serial number, the address the way Linux writes it, or the address of a Bluetooth proxy.
  Files attached to issues before this release may contain them.
- **Ready for Home Assistant 2027.8.** Current releases logged a warning after every start,
  because the integration looked up its device in a way that will stop working then.

## 2026.12.21

- **Xiaomi Pro 2 verified on hardware.** A Pro 2 has been read through this integration, so
  the README lists it as verified and the invitation to report the model no longer appears
  for it. It stays read-only. The Essential, which shares its profile layout, moves to its
  own row and still waits for a hardware report.
- **Ninebot E2 Pro support, tested on hardware.** The E2 Pro advertises as `E2 Pro` plus
  four digits and is recognised by that name or by its `N2AD` serial. It uses the chained
  crypto with the handshake on the dashboard (0x21). From the ESC it reads battery level,
  voltage, speed, status, odometer, range, run and ride time, frame temperature, average
  speed (0x65), trip distance (0xB9), trip power-on time (0xBA), firmware and error
  registers. From its battery board (0x07), which answers while the scooter is on, it reads
  current and power, a charging state, remaining and designed capacity, charge cycles,
  manufacture date, two battery temperatures, the ten cell voltages, and two lifetime
  totals: capacity delivered (Ah) and energy delivered (kWh). All values were compared with
  the Segway app. The README lists it as verified on hardware, and the invitation to report
  the model no longer appears for it. Reverse-engineering notes are in
  [docs/E2_PRO_RESEARCH.md](docs/E2_PRO_RESEARCH.md).
- **E2 Pro work mode.** The E2 Pro numbers its modes Walk (0), Drive (1), Sport (2) and
  Eco (3), not like the 1S. The work mode sensor uses that numbering and is read on every
  poll, so a double press of the power button shows up right away. It stays read-only: the
  scooter acknowledges a written mode but keeps its own.
- **Lock the E2 Pro from Home Assistant.** The E2 Pro gets a lock entity. It only acts when
  a fresh reading shows the scooter standing still, and only reports success once the
  scooter's status shows the new state.
- **Entities fill at once.** Registers that were never read are all fetched in the first
  poll, within an 8-second budget, instead of one per poll, and the E2 Pro reads blocks of
  words in one request. A new or restarted E2 Pro shows every value within seconds.
- **No beeping in standby.** A few minutes after the last ride the E2 Pro goes to standby:
  Bluetooth stays on, but the controller stops answering. The integration keeps the
  connection open and asks every 30 seconds until the scooter wakes up, instead of logging
  in again about once a minute, which made the scooter beep each time.
- **One button press is enough.** The scooter's confirmation of the power button could cross
  the next pairing request with the same message counter, so it was rejected as a replay and
  Home Assistant asked for a second press. Only a counter the scooter itself already used
  now counts as a replay, and a frame with a counter the integration already used is
  accepted only when it comes from the scooter.
- **Password field in the setup form.** Setup takes the scooter's password as an optional
  field. With a known password, from the vendor app or an earlier Home Assistant install,
  the scooter is added without pressing the power button. A malformed password keeps the
  form open with an error.
- **Only the entities a scooter can fill.** Scooters read through a register map get only
  the sensors their map can fill, all enabled by default, and only the controls their map
  can write. The manufacturer reference range, which only has a value for the 1S, is no
  longer created for them. Registry entries an earlier release created for any of these stay,
  because dashboards may refer to them, and can be deleted by hand. Sensors an earlier release
  created disabled are enabled again, unless the user disabled them.
- **Entities sorted by what they are for.** Battery level and power, charging, range,
  odometer, speed, average speed, trip distance, work mode and temperatures are sensors;
  voltage, current, capacity, charge cycles and counts, cell voltages, lifetime totals,
  versions, serial and the connection state are diagnostics. Error, warning and status
  flags start hidden; their changes still appear in the logbook.
- Battery voltage shows one decimal, as the Segway app does, and total run and ride time
  show in hours instead of seconds.
- **The power-button dialog no longer flashes.** The pairing notice appears only while the
  scooter waits for the button, and the dialog opens only for a notice that stays. The
  dialog follows the frontend language and recognises a request by its animation.
- **Notices in your language.** The pairing and connection notices follow the language of
  Home Assistant (English, German, Portuguese, Italian) instead of always being German.
- **The automatic model choice is translated.** The model list showed the German
  "Automatisch" in every language. Entries saved with the old value keep working.
- **Repair notice for BlueZ link security.** The E2 Pro exposes HID over GATT, and BlueZ
  starts a pairing that the scooter refuses, which drops every connection. A repair issue
  explains the two fixes: an ESPHome Bluetooth proxy in active mode, or
  `LEAutoSecurity=false` in BlueZ's `input.conf`. It clears itself on the first reading.
- The ESC frame temperature (0x3E) is decoded as signed, so temperatures below 0 °C no
  longer show as about 6 500 °C.
- **Brazilian Portuguese and Italian.** Setup, options, entity names and notices are
  translated into Brazilian Portuguese (`pt-BR`) and Italian (`it`), and the README is
  available in both languages. The German README gained the E2 Pro notes and the support
  section it was missing.
- For contributors: `AGENTS.md` and `llms.txt` guide AI agents and new contributors;
  `docs/tools/ble_register_probe.py` reads a scooter's registers over the HCI user channel
  and can write one ESC word at a standstill; the simulator accepts writes; new tests
  import the entity platforms, the controls and the setup pairing for real.
  [docs/NINEBOT_ES_PROTOCOL.md](docs/NINEBOT_ES_PROTOCOL.md) is a cleaned transcription of
  the public Ninebot ES communication protocol with errata.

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
