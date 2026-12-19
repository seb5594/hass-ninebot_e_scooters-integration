"""Persistent notices follow the language Home Assistant is set to."""

from types import SimpleNamespace

import pytest

from protocol_scope import notices


def _hass(language):
    return SimpleNamespace(config=SimpleNamespace(language=language))


@pytest.mark.parametrize(("language", "title"), [
    pytest.param("en", "Ninebot/Xiaomi Scooter – confirm the stored key", id="english"),
    pytest.param("de", "Ninebot/Xiaomi Scooter – Gespeicherten Schlüssel bestätigen", id="german"),
    pytest.param("pt-BR", "Ninebot/Xiaomi Scooter – confirme a chave salva", id="portuguese"),
    pytest.param("it", "Ninebot/Xiaomi Scooter – conferma la chiave salvata", id="italian"),
    pytest.param("fr", "Ninebot/Xiaomi Scooter – confirm the stored key", id="fallback"),
])
def test_titles_follow_the_language(language, title):
    assert notices.notice_text(_hass(language), "confirm_stored_title") == title


def test_every_language_has_every_text_with_the_same_placeholders():
    english = notices._TEXTS["en"]
    for language, texts in notices._TEXTS.items():
        assert texts.keys() == english.keys(), language
        for key, text in texts.items():
            assert sorted(_placeholders(text)) == sorted(_placeholders(english[key])), (language, key)


def test_the_button_request_carries_the_animation_the_dialog_looks_for():
    image = notices.power_button_image(_hass("pt-BR"))
    assert notices.POWER_BUTTON_IMAGE in image
    assert 'alt="Animação: apertar rapidamente o botão de power do patinete"' in image


def _placeholders(text):
    return [part.split("}")[0] for part in text.split("{")[1:]]
