# Origin of existing material

The project is published under the MIT License.

The session crypto in `protocols/ninebot/crypto.py` was rewritten for 2026.11.11.1 from the
public description of the scheme. Earlier releases based it on ScooterHacking/NinebotCrypto
(AGPL-3.0), whose research made this integration possible. The Xiaomi packet definitions go
back to the public M365 protocol and the m365py message definitions.

The MIT License does not replace the terms of third-party material: those rights are
retained and no relicensing permission is claimed here.
See docs/LICENSING.md and docs/THIRD_PARTY.md in the repository for details.

- https://nootnooot.codeberg.page/segway-ninebot-ble/
- https://github.com/scooterhacking/NinebotCrypto
- https://github.com/AntonHakansson/m365py

## Newer Xiaomi scooters

The login in `protocols/miot/crypto.py` and the packets in `protocols/miot/frames.py` are
adapted from adrisg/ha-scooter. The requests in `helpers/xiaomi_cloud.py` are adapted from the
same project and from wajo666/homeassistant-xiaomi-scooter-elite, which in turn builds on
mehesbalazs/xiaomi-scooter-4-pro-2 and PiotrMachowski/Xiaomi-cloud-tokens-extractor. All four
are published under the MIT License:

- Copyright (c) 2026 ha-scooter contributors (https://github.com/adrisg/ha-scooter)
- Copyright (c) 2026 wajo666 (https://github.com/wajo666/homeassistant-xiaomi-scooter-elite)
- Copyright (c) 2026 mehesbalazs (https://github.com/mehesbalazs/xiaomi-scooter-4-pro-2)
- Copyright (c) 2020 Piotr Machowski
  (https://github.com/PiotrMachowski/Xiaomi-cloud-tokens-extractor)

Permission is hereby granted, free of charge, to any person obtaining a copy
of this software and associated documentation files (the "Software"), to deal
in the Software without restriction, including without limitation the rights
to use, copy, modify, merge, publish, distribute, sublicense, and/or sell
copies of the Software, and to permit persons to whom the Software is
furnished to do so, subject to the following conditions:

The above copyright notice and this permission notice shall be included in all
copies or substantial portions of the Software.

THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,
FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE
AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER
LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM,
OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE
SOFTWARE.
