# Architecture

The technical domain is `ninebot_e_scooters`. Home Assistant domains use
underscores; hyphens remain valid in the repository and display name. Changing
from `xiaomi_scooter` requires a one-time setup as documented in the README.

```text
custom_components/ninebot_e_scooters/
  __init__.py        HA lifecycle and fresh advertisement callbacks
  config_flow.py     Discovery, model choice, options and reconfiguration
  config_flow_key.py Setup steps for scooters that ask for their owner's key
  coordinator.py     Session ownership and HA coordinator initialization
  const.py           Domain, platforms and option keys
  entity.py          Common HA device metadata and registry cleanup
  sensor.py / binary_sensor.py / switch.py / lock.py / select.py
  diagnostics.py     Export redaction
  assets/            Pairing dialog: a script for the frontend and its animation
  helpers/           Shared by the config flow, the coordinator and the platforms
    compat.py        Everything that differs between Home Assistant releases
    discovery.py     Conservative advertisement identification
    feedback.py      Invitation to report an unverified model
    link_security.py Repair notice for BlueZ pairings that a scooter refuses
    notices.py       Pairing and connection notices in four languages
    sensor_groups.py Optional sensor groups chosen in setup and options
    storage.py       Last verified telemetry, without crypto material
    utilities.py     Key/numeric validation, retry policy and Python 3.10 shims
    xiaomi_cloud.py  Sign-in to the Xiaomi account, used once to fetch that key
  models/
    profiles.py      Model/serial evidence and write capabilities
    serials.py       Model hints from Segway-Ninebot serial numbers
    transports.py    Per family: serial service, host role, handshake boards, register map
    xiaomi_products.py  Product numbers and cloud models of the Xiaomi scooters
  protocols/
    data.py          Transport-independent ScooterData
    constants.py     GATT and wire constants, independent of HA
    gatt.py          The two serial services and how one is chosen
    xiaomi.py        Legacy framing and Xiaomi block decoding
    legacy.py        Serialized 55 AA requests
    research.py      Inert future candidates
    ninebot/
      packet.py      Logical frames, opcodes and ordered offsets
      crypto.py      Session encryption and its three handshake keys
      registers.py   Read-only register maps: classic (ESC/BMS) and VCU generation
    miot/
      crypto.py      The owner's key, the login and the encryption of a session
      frames.py      Packets of the Xiaomi service and property requests
      properties.py  Which properties are read and what a believable value looks like
      link.py        One logged-in connection
  runtime/
    connection.py    Fresh devices and deterministic cleanup
    session.py       Handshake, saved-key resume and physical pairing
    requests.py      Fragments, encryption and reply correlation
    telemetry.py     Polling, freshness and snapshots
    ninebot.py       Word reads and optional-read rotation
    miot.py          Sessions with newer Xiaomi scooters, and when to hang up
    controls.py      Standstill and read-back gates of every write
    device.py        Identity, capabilities and diagnostics
    flow_pairing.py  First pairing while the setup dialog is open
    flow_login.py    Tries a key on the scooter before the setup dialog stores it
    constants.py     Timing and the retained Xiaomi probe schedule
    errors.py        Session error and the reasons a command is refused
  brand/             Icon and logo for discovery (Home Assistant 2026.3+)
```

Runtime mixins share one coordinator and one command lock. Authentication and
reads hold that lock. Shutdown wakes a pending waiter, acquires the same lock
and releases the original client. Notification callbacks bind to that exact
client so old-client traffic cannot mutate a replacement session.

The link does not outlive Home Assistant. The coordinator shuts down on the stop event as it
does on unload, and before the first scan it closes a connection BlueZ still holds from a run
that ended without either: a connected scooter does not advertise, and nothing else would tell
that it is there. Readings are written every 15 minutes at most, and at once on shutdown.

Only modules Home Assistant loads by name stay at the top level. The compatibility
imports of earlier releases (`protocol.py`, `ninebot_crypto.py` and others) are gone;
nothing outside the integration used them.

A session asks the Bluetooth module for a challenge before anything else. Classic
scooters answer on the dashboard address 0x21, the F3 generation on board 0x04. A family
names the board it is documented with; after complete silence a Ninebot session asks the
other one, and an unidentified scooter is then recognized by the board that answered.
Xiaomi sessions never leave 0x21.

The reply to that challenge also says whether the scooter keeps a session password. If it
does and the integration knows one, a Ninebot session logs in with 0x5D alone. 0x5C sets a
password, and the scooter wants the power button for that, so it is only sent when the login
was refused. Classic Ninebots without a stored password and Xiaomi scooters first try to read
without a login, because some firmware allows it.

Newer Xiaomi scooters share none of this. They offer Xiaomi's own Bluetooth service, know no
pairing, and let in only a host that has the key of their owner. `MiotLink` does the login and
serves the connection; it knows nothing about Home Assistant. `MiotMixin` puts it in the place
of a Ninebot session, so polling, backoff, entities and storage stay the same. The transport
profile carries a `PropertyMap` instead of a `RegisterMap`. The key is needed before the first
connection, so the model is taken from the product number in the advertisement and not from the
serial number. If the scooter refuses the key twice in a row, the coordinator starts a reauth
flow and leaves the scooter alone until there is another one.

Such a scooter takes one connection at a time and answers even while it is switched off, with
the values from the moment that happened. A session therefore lasts only as long as the core
values change. After a minute without a change the coordinator hangs up and comes back every
five minutes; `scooter_reachable` bridges the time in between. `_last_telemetry_at` moves only
when a value has changed, because an unchanged one is no proof that the scooter is awake.

Xiaomi blocks and Ninebot word registers have separate decoders. Word tables are
ordered by target/index; byte-offset structures follow wire order. The Xiaomi
optional read schedule retains its existing priority order to preserve which
measurements appear first on the reference scooter.

Versions, serial numbers and dates of manufacture cannot change while a scooter is connected.
Until such a value is known it is asked for like any other. From then on one read per session is
enough, and it waits until the session is a minute old. The newer Xiaomi scooters, whose sessions
are short, are asked once a day instead. The coordinator also keeps the firmware version on the
device page current; Home Assistant itself only takes it over when it adds an entity.

Silence is expensive, because a read waits 1.2 seconds for its reply. `BoardWatch` therefore
gives up on a Ninebot board for the rest of a poll after two unanswered reads, unless the board
answered something else in that poll, and asks a silent board once per poll until it is back.
Unknown optional registers are retried after five minutes, also across reconnects.

Only decoded telemetry resets retry backoff. GATT alone is not authentication.
Keys remain saved across transient errors; reconfiguration to another physical
address starts with separate credentials. Scanner failover remains disabled.
