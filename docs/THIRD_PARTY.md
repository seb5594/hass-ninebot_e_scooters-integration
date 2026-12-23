# Third-party provenance

The project is published under the MIT License (see `LICENSE`). Attribution and license
obligations for existing third-party material remain independent of that choice and of the
project's acknowledgements.

| Material | Origin and status |
| --- | --- |
| Session crypto (`protocols/ninebot/crypto.py`) | Rewritten for 2026.11.11.1 from the public description of the scheme at nootnooot.codeberg.page/segway-ninebot-ble (documentation under Apache-2.0). Up to 1.0.0b5 the module went back to ScooterHacking/NinebotCrypto (AGPL-3.0). The rewrite shares no code with it, but it was not a clean-room effort: the earlier module was known to the author. Recorded sessions of 1.0.0b5 keep both byte-identical on the wire. |
| Firmware constant | The 16-byte seed of the first handshake key is a value of the scooter firmware and appears in every public implementation. |
| Xiaomi packet definitions | The supplied baseline cites the public M365 protocol and m365py message definitions. Those source attributions are retained. |
| Key login of newer Xiaomi scooters (`protocols/miot/crypto.py`, `protocols/miot/frames.py`) | Adapted from adrisg/ha-scooter (MIT). Copyright and permission notices ship with the integration in `NOTICE.md`. The recorded packets of a 5 Max in `.github/tests/test_key_login_protocol.py` come from the tests of the same project. |
| Requests to the Xiaomi account (`helpers/xiaomi_cloud.py`) | Adapted from adrisg/ha-scooter and wajo666/homeassistant-xiaomi-scooter-elite, which builds on mehesbalazs/xiaomi-scooter-4-pro-2 and PiotrMachowski/Xiaomi-cloud-tokens-extractor (all MIT, notices in `NOTICE.md`). |
| Values of newer Xiaomi scooters (`protocols/miot/properties.py`) | Numbers, types and scales are protocol facts, compared across several projects. From Gadgetbridge (AGPL-3.0), desperado0044/xiaomi-scooter-link (PolyForm Noncommercial), KuziaMother/SCOOTER_5_PRO and guygoods675-lgtm/escooter (both without a license) nothing but such facts was taken. |
| Product numbers of Xiaomi (`models/xiaomi_products.py`) | Facts from the public product list on home.miot-spec.com. |
| Register layouts | Indices, widths and scales are protocol facts taken from the sources in PROTOCOL_SOURCES.md; the tables and decoders are written for this project. |
| Research comparisons | dnandha/miauth (AGPL-3.0), BobMcGlobus/ha-ninebot (AGPL-3.0) and camilo-sx/ha-segway-ninebot (Apache-2.0) were consulted for what their authors measured on hardware, not for code. ownbee/ninebot-ble (MIT) informed register/host-role research; its client source is not bundled. |
| Runtime dependencies | Home Assistant, aiohttp, Bleak, bleak-retry-connector and cryptography retain their respective licenses. |

Changing names, formatting or expressions does not remove obligations for reused
code. No statement here grants a commercial relicensing right over third-party
material. Protocol facts and independently written code must be distinguished
from copied expression during the rights review.

Primary protocol documentation and pinned research references are in
[PROTOCOL_SOURCES.md](PROTOCOL_SOURCES.md). The explicit acknowledgements
appear in the README.
