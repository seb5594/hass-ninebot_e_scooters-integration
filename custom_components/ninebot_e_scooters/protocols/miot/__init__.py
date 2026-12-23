"""Xiaomi scooters that ask for the owner's key: login and read-only MIoT properties.

Newer Xiaomi scooters no longer speak the Ninebot protocol. They keep a long-term key that
the Xiaomi account of the owner stores as well, and only a host that knows it may log in.
After the login every value is a property of the MIoT specification.

  crypto.py      the key, the login and the encryption of a session
  frames.py      packets of the Xiaomi Bluetooth service and property requests
  properties.py  which properties exist and which reading each of them fills
  link.py        one logged-in Bluetooth connection

Nothing here pairs with a scooter, works around its login or changes a setting: without the
key from the owner's account the scooter refuses, and there is no code to write a property.
See docs/XIAOMI_KEY_LOGIN.md for the sources and for what was seen on which model.
"""
