"""What the READMEs quote from the integration has to be there under the same name."""

import json
from pathlib import Path

import pytest

ROOT = Path(__file__).parents[2]
TRANSLATIONS = ROOT / "custom_components/ninebot_e_scooters/translations"
READMES = {
    "en": "README.md",
    "de": "docs/README.de.md",
    "it": "docs/README.it.md",
    "pt-BR": "docs/README.pt-BR.md",
}


@pytest.fixture(params=READMES)
def language(request):
    return request.param


@pytest.fixture
def readme(language):
    return (ROOT / READMES[language]).read_text(encoding="utf-8")


def test_the_password_field_has_the_name_of_the_dialogs(language, readme):
    texts = json.loads((TRANSLATIONS / f"{language}.json").read_text(encoding="utf-8"))
    fields = {
        texts["config"]["step"]["user"]["data"]["pairing_password"],
        texts["options"]["step"]["init"]["data"]["pairing_password"],
    }
    assert len(fields) == 1
    name = fields.pop().partition(" (")[0]  # Without the "(optional)".
    assert f"**{name}**" in readme


def test_the_manual_installation_fetches_the_newest_release(readme):
    archive = json.loads((ROOT / "hacs.json").read_text())["filename"]
    assert f"/releases/latest/download/{archive}" in readme
    assert "/releases/download/" not in readme


def test_all_languages_have_the_same_sections(readme):
    def outline(text):
        return [line.partition(" ")[0] for line in text.splitlines() if line.startswith(("## ", "### "))]

    assert outline(readme) == outline((ROOT / READMES["en"]).read_text(encoding="utf-8"))
