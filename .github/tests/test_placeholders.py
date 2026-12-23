"""Nothing in this repository may lead to a real scooter or its owner.

Captures and issue reports find their way into tests and notes. The start of an address or a serial
number names the vendor or the model and may stay; the rest has to be one of the placeholders below.
"""

from pathlib import Path
import re

import pytest

ROOT = Path(__file__).parents[2]
FOLDERS = ("custom_components", "docs", ".github")
TEXT_SUFFIXES = {".cjs", ".js", ".json", ".md", ".py", ".toml", ".yaml", ".yml"}

# What each kind looks like, with the part that tells two scooters apart as last group.
BLUETOOTH_ADDRESS = re.compile(
    r"(?<![0-9A-F])[0-9A-F]{2}([:_-])[0-9A-F]{2}\1[0-9A-F]{2}\1([0-9A-F]{2}\1[0-9A-F]{2}\1[0-9A-F]{2})(?![0-9A-F])",
    re.IGNORECASE)
XIAOMI_SERIAL = re.compile(r"\b\d{5}/(\d{8})\b")
NINEBOT_SERIAL = re.compile(r"\b[0-9A-Z]{5}\d{4}[A-Z](\d{4})\b")

PLACEHOLDERS = {
    BLUETOOTH_ADDRESS: {"DDEEFF", "DDEE01", "445566", "AABBCC", "000000"},
    XIAOMI_SERIAL: {"00012345", "12345678"},
    NINEBOT_SERIAL: {"0001", "0123", "1234"},
}


def committed_texts() -> list[Path]:
    found = [path for folder in FOLDERS for path in (ROOT / folder).rglob("*")]
    return sorted(path for path in (*ROOT.glob("*.md"), *found) if path.suffix in TEXT_SUFFIXES)


def telling_part(match: re.Match) -> str:
    return re.sub(r"[:_-]", "", match.groups()[-1]).upper()


@pytest.mark.parametrize("identifier", PLACEHOLDERS, ids=["address", "xiaomi-serial", "ninebot-serial"])
def test_no_real_identifier_is_committed(identifier):
    real = [
        f"{path.relative_to(ROOT)}:{number}"  # Where, but not what: this ends up in a public log.
        for path in committed_texts()
        for number, line in enumerate(path.read_text(encoding="utf-8").splitlines(), start=1)
        for match in identifier.finditer(line)
        if telling_part(match) not in PLACEHOLDERS[identifier]
    ]
    assert not real, "replace the end of the address or serial number by a placeholder"


@pytest.mark.parametrize("identifier,text,ending", [
    (BLUETOOTH_ADDRESS, "'/org/bluez/hci0/dev_AA_BB_CC_{}'", "01_02_03"),
    (BLUETOOTH_ADDRESS, "Error address=aa:bb:cc:{} handle=14", "01:02:03"),
    (XIAOMI_SERIAL, "serial 25700/{}", "00054321"),
    (NINEBOT_SERIAL, "b'N4GEC2110C{}'", "4321"),
])
def test_a_real_identifier_would_be_noticed(identifier, text, ending):
    assert telling_part(identifier.search(text.format(ending))) not in PLACEHOLDERS[identifier]
