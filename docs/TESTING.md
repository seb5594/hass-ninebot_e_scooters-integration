# Validation and hardware acceptance

The regression suite in `.github/tests` and its frontend cases run for every change to the
integration. Superseded tests for unavailable historical ZIPs have been removed. No current
functionality is skipped.

`.github/tests/fixtures/xiaomi_1s_vectors.json` contains synthetic vectors, not hardware
captures. They come from the crypto of 1.0.0b5, which reproduced the original ones of 0.9.13 byte
for byte. The current crypto must produce identical bytes as well.

New tests cover word/register boundaries, phone/PC key transitions, complete
multiword reads, concurrent legacy requests, backoff, key validation, assembled
coordinator imports and encrypted saved-session resume with fragmented notifications.

`.github/tests/fixtures/released_crypto_sessions.json` holds four sessions recorded from the
crypto of 1.0.0b5, with damaged, replayed and truncated frames and a counter beyond 16 bits.
The rewritten crypto must reproduce every output, counter and rejection.

`.github/tests/scooter_simulator.py` is a scooter for tests: a word-addressed register file per
board behind the encrypted handshake, reached through a fragmenting GATT double. Like a Max G2 it
keeps the password of its last pairing across links and ignores every register request until a
login under that password; `answers_before_login` turns it into a Xiaomi, which is less strict.
`test_model_families.py` drives every selectable model family through pairing and a full
read cycle against it, `test_vcu_generation.py` does the same for the F3 generation including
login with a stored password. The register contents follow the public sources, so these
tests show that a model resolves to its adapter, asks only for documented registers and
decodes them. They cannot show that a source matches a given firmware.

`.github/tests/key_login_simulator.py` is the counterpart for the newer Xiaomi scooters: the
scooter's half of the login, written from the protocol description without using code of the
integration. It refuses another key, reports changes nobody asked for, claims to have lost
fragments, swallows requests and answers fewer properties than it was asked for, because scooters
do all of that.
`test_key_login_protocol.py` also decodes packets recorded from a real 5 Max, and makes sure that
the pairing secret and the factory reset (3.6 and 4.6) are never asked for.
`xiaomi_cloud_simulator.py` takes the place of the Xiaomi servers. It checks the token and both
signatures of every request and encrypts its answers with an RC4 of its own. No test contacts
Xiaomi. None of this proves anything about a 4 Ultra, see [XIAOMI_KEY_LOGIN.md](XIAOMI_KEY_LOGIN.md).

The regular suite uses Home Assistant doubles; `helpers/compat.py` is loaded for real, around those
doubles. A second suite in `.github/ha_tests` runs the integration inside a genuine Home
Assistant core: config, options and reconfigure flows, entity creation and naming, asset
registration, Bluetooth callback registration, diagnostics redaction and unload. Only the
Bluetooth hardware, the frontend and the web server are replaced, by doubles that copy the
signatures of the installed release. `test_live_scooter.py` connects the simulated scooter there
and counts what reaches the recorder and the storage. Every test also fails when Home Assistant
reports a call of the integration that a later release will not accept.

The shared engine runs both suites on every release listed in its `ha_releases.json` at or
above the minimum in `hacs.json` (currently 2023.2.5 to 2026.9.4, on Python 3.10 to 3.14);
the Compatibility workflow does so weekly and for changes to the integration. Locally:
`python .engine/.scripts/ha_matrix.py run 2023.2.5 2026.9.4`.

None of these tests uses a Bluetooth adapter or a scooter. Automated success is regression
evidence, not proof of quieter or faster hardware pairing, and not of how the older releases
behave with a real adapter. The README tells which models were verified on hardware.

## Xiaomi 1S acceptance

1. Back up HA and follow the one-time domain transition described in the README.
2. Check entity IDs, device assignments and automations after setup; record any changes.
3. Test normal telemetry, HA restart and scooter power cycle.
4. Observe a connected session for 30 minutes; record disconnects, tones and button prompts.
5. Test temporary range loss and competing-app disconnection. Verify key retention and growing retry pauses.
6. Physically verify controls while stationary. Confirm controls become unavailable with stale speed or link loss.
7. Reload/unload during a pending request; ensure old-client cleanup precedes a new client.

## Newer Xiaomi scooters

1. Add the scooter in Mi Home, set it up through the sign-in, and once more with a key by hand.
2. Compare every value with Mi Home, switched on, then while charging. Check the sign of the current.
3. Download the diagnostics. `properties` shows the type and the value for each address, and whether
   it was used. A value that Mi Home knows, but that was not used here, hints at another property list.
4. Leave it parked for ten minutes and connect Mi Home in between. Switch it off and on again.
5. Enter a wrong PIN once. The dialog has to ask again instead of saving the scooter.
6. Never ask for or write 3.6 and 4.6, and never publish the key or the PIN.

## Each new Ninebot model

Record model/region, BLE/DRV/BMS, packet prefix, GATT properties and adapter/proxy.
Confirm profile/host role. Compare battery, signed current, voltage, temperatures,
odometer and firmware against the manufacturer app. Missing optional fields must
stay unknown. Confirm no setting-write opcode is emitted. Repeat restart, power
cycle, range and competing-app checks. Sanitize keys, serials and MACs before
sharing samples. Use `.github/ISSUE_TEMPLATE/model-support.yml` for results.
