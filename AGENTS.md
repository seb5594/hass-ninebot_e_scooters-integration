# Agent guide

Home Assistant custom integration `ninebot_e_scooters`: local Bluetooth telemetry for
Ninebot/Segway and Xiaomi e-scooters, in `custom_components/ninebot_e_scooters/`.
Read [llms.txt](llms.txt) for the map of the documentation.

## Set up and check

```bash
uv venv .venv --python 3.14
uv pip install -p .venv/bin/python -r .github/dev/requirements-dev.txt
.venv/bin/python -m pytest -c .github/dev/pyproject.toml --rootdir . -q -p no:cacheprovider
.venv/bin/python -m pycodestyle --max-line-length=100 --ignore=E501,W503 custom_components
node --test .github/tests/frontend/*.test.cjs
python3 .github/checks/frontend_cache_version.py
```

Coverage: `.venv/bin/python -m coverage run --rcfile=.github/dev/pyproject.toml -m pytest -c
.github/dev/pyproject.toml --rootdir . -q`, then `coverage report --rcfile=.github/dev/pyproject.toml`.

Home Assistant is not installed in this environment. CI runs the same suite, plus
`.github/ha_tests` inside a real Home Assistant core, through the shared engine
(`seb5594/hass-workflows`, checked out to `.engine/`, never edited from here).

## How the tests work

- `.github/tests/conftest.py` registers the package without running its `__init__.py`.
- `test_runtime_import.py::runtime` builds the real `ScooterCoordinator` against HA doubles.
  Reuse it: `from test_runtime_import import runtime`.
- `test_entity_platforms.py::platforms` adds doubles for the entity platforms and imports the
  real `sensor`, `binary_sensor`, `lock`, `switch` and `select` modules.
- `scooter_simulator.py` is an encrypted scooter: a register file per board behind the
  `0x5B`/`0x5C`/`0x5D` handshake, reads and writes, reached through a fragmenting GATT double.
  New hardware findings become a board in it (see `test_e2_pro.py`).
- `key_login_simulator.py` is a newer Xiaomi scooter that asks for its owner's key, and
  `xiaomi_cloud_simulator.py` the account that key comes from. Neither uses code of the
  integration, so that a mistake cannot hide on both sides. No test contacts Xiaomi.
- Some older tests compile single functions out of a module with `ast` and hand-made
  globals. Coverage does not count those lines; prefer importing the module for new tests.
- Tests without a running loop use `asyncio.run(...)` once per scenario: the session's
  queues and locks belong to that loop.

## Conventions

- English code, comments, docs and commit messages. Comments say why, not what.
- User-facing strings go in `strings.json` and every file in `translations/`
  (`en`, `de`, `pt-BR`, `it`). The README exists in the same four languages
  (`README.md`, `docs/README.*.md`); a change to the model table goes into all four, and
  `test_feedback_invitation.py` checks that the verified count matches the table.
- Entity unique IDs (`{address}_{key}`) never change.
- Ninebot families are read-only, except for the lock of the E2 Pro
  (`RegisterMap.writable_fields`). All other writes exist only for the verified Xiaomi 1S profile.
- A command that is refused or not confirmed raises `control_error(key)`. The key needs its
  English text in `runtime/errors.py` and a translation under `exceptions`.
- Entities are created only when the scooter's register map can fill them
  (`RegisterMap.provided_fields`, `sensor.SENSOR_FIELDS`). A new sensor key needs an entry
  there if its key is not the `ScooterData` field name.
- Constants used by several modules go in `const.py`; keep `try` blocks small.
- Add a `CHANGELOG.md` entry under "Unreleased" for user-visible changes.

## Adding a scooter family

1. Identify it: advertised name, manufacturer data, serial prefix and variant letter
   (`models/serials.py`), GATT services. Never infer support from a name alone.
2. Profile and recognition: `models/profiles.py` (name, protocol), `helpers/discovery.py`.
3. Transport: `models/transports.py` (UART service, host `0x3E` phone or `0x3D` PC,
   handshake board, register map, `resumes_with_password`, `refuses_link_security`).
4. Registers: a `RegisterMap` in `protocols/ninebot/registers.py`. Every entry needs a
   source (public table or a hardware reading noted in the docstring). Optional entries are
   sorted by board and index, and an address shared with another map uses the same spec.
   Newer Xiaomi scooters have a `PropertyMap` in `protocols/miot/properties.py` instead, and are
   recognized by their product number (`models/xiaomi_products.py`).
5. Tests: a simulated board with real raw words, recognition, transport, the first pairing,
   the stored-password login, and the entities that get created.
6. Docs: the four READMEs, `docs/PROTOCOL_SOURCES.md`, a research note like
   `docs/E2_PRO_RESEARCH.md`, and the changelog.

## Reverse engineering on hardware

- Get the owner's consent first. Pairing replaces the password the vendor app uses, and the
  app has to pair again. Writes beyond the handshake are never sent to a Ninebot.
- `docs/tools/ble_register_probe.py` runs the handshake and dumps registers over the HCI
  user channel, bypassing BlueZ (whose HID plugin makes the E2 Pro drop every link). It
  powers the adapter off for about a minute; Home Assistant recovers by itself.
- Run reads only with the scooter switched on: in standby the Bluetooth module still
  answers the handshake, but the ESC (`0x20`) stays silent.
- The dashboard board `0x21` returns raw memory, including the session password in clear
  text. Never dump it into fixtures, issues, diagnostics or docs.
- Redact serials (keep the first seven characters) and the last octets of Bluetooth
  addresses in anything committed; `test_placeholders.py` lists what may stand there instead.
  Session passwords never enter the repository, and neither do the key, the PIN or the account
  of a Xiaomi owner.
- Never read or write the properties 3.6 (pairing secret) and 4.6 (factory reset) of a newer
  Xiaomi scooter, not even once to see what happens.
- Record what you read in a research note: raw words, conditions (parked, charging,
  temperature), and which values were compared with the vendor app.

## Key documents

- `docs/NINEBOT_ES_PROTOCOL.md`: frame format, crypto, ES register tables, with errata.
- `docs/E2_PRO_RESEARCH.md`: a worked example of adding a model from hardware.
- `docs/XIAOMI_KEY_LOGIN.md`: login, values and open questions of the newer Xiaomi scooters.
- `docs/ARCHITECTURE.md`, `docs/PROTOCOL_SOURCES.md`, `docs/TESTING.md`, `docs/CONTRIBUTING.md`.
