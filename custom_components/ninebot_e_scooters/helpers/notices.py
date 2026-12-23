"""Texts of the persistent notices, in the language of Home Assistant.

Persistent notifications take no translation key, so the texts live here.
The pairing dialog recognises a power-button notice by its image, not by
its title, so the titles can be translated freely.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from homeassistant.core import HomeAssistant

POWER_BUTTON_IMAGE = "/api/ninebot_e_scooters/power_button.gif"

_TEXTS: dict[str, dict[str, str]] = {
    "en": {
        "confirm_stored_title": "Ninebot/Xiaomi Scooter – confirm the stored key",
        "confirm_new_title": "Ninebot/Xiaomi Scooter – confirm pairing now",
        "confirm_stored_body": (
            "**Bluetooth is connected; BLE129 `0x5B` succeeded.** **Press the power button "
            "on the scooter once, briefly, now** to confirm the login with the **stored** "
            "app key for this connection. The stored key does not change. Keep the scooter "
            "switched on and close other scooter apps. Time window: about {seconds} seconds."
        ),
        "confirm_new_body": (
            "**Bluetooth is connected; BLE129 `0x5B` succeeded.** **Press the power button "
            "on the scooter once, briefly, now** to confirm Home Assistant's **new** app key. "
            "Keep the scooter switched on and close other scooter apps. Time window: about "
            "{seconds} seconds."
        ),
        "failed_title": "Ninebot/Xiaomi Scooter – pairing not completed",
        "failed_body": (
            "Bluetooth and `0x5B` succeeded, but the scooter did not complete the pairing. "
            "**The integration keeps the app key** and tries again at the next live "
            "advertisement. Press the power button once, briefly, at the next notice. "
            "Details: `{details}`"
        ),
        "flow_body": (
            "Press the power button on the scooter once, briefly, now to confirm the pairing "
            "during setup. Keep the scooter switched on."
        ),
        "connection_title": "Ninebot/Xiaomi Scooter – retrying the Bluetooth connection",
        "connection_init": (
            "Bluetooth reported a connection, but the BLE129 initialisation got no usable "
            "answer. The integration sets up the notifications again and retries after the "
            "next current Bluetooth signal."
        ),
        "connection_link": (
            "The Bluetooth connection to the scooter could not be set up yet. The integration "
            "retries at the next current Bluetooth signal."
        ),
        "connection_legacy": (
            "The older M365 protocol needs no button press for pairing; check the Bluetooth "
            "range and that the scooter is available. "
        ),
        "connection_button": (
            "The request to press the power button briefly appears on its own as soon as the "
            "scooter confirms the initialisation. "
        ),
        "connection_key_login": (
            "This scooter only talks to one device at a time and needs about half a minute "
            "after it was switched on. "
        ),
        "connection_footer": (
            "Keep the scooter switched on and close other scooter apps. Last phase: `{phase}`."
        ),
        "image_alt": "Animation: press the power button on the scooter briefly",
    },
    "de": {
        "confirm_stored_title": "Ninebot/Xiaomi Scooter – Gespeicherten Schlüssel bestätigen",
        "confirm_new_title": "Ninebot/Xiaomi Scooter – Pairing jetzt bestätigen",
        "confirm_stored_body": (
            "**Bluetooth ist verbunden; BLE129 `0x5B` war erfolgreich.** Bitte **jetzt einmal "
            "kurz die Einschalttaste am Scooter drücken**, um die Anmeldung mit dem "
            "**gespeicherten** App-Key für diese Verbindung zu bestätigen. Der gespeicherte "
            "Schlüssel wird nicht geändert. Lass den Scooter eingeschaltet und schließe andere "
            "Scooter-Apps. Zeitfenster: ungefähr {seconds} Sekunden."
        ),
        "confirm_new_body": (
            "**Bluetooth ist verbunden; BLE129 `0x5B` war erfolgreich.** Bitte **jetzt einmal "
            "kurz die Einschalttaste am Scooter drücken**, um den **neuen** "
            "Home-Assistant-App-Key zu bestätigen. Lass den Scooter eingeschaltet und schließe "
            "andere Scooter-Apps. Zeitfenster: ungefähr {seconds} Sekunden."
        ),
        "failed_title": "Ninebot/Xiaomi Scooter – Pairing nicht abgeschlossen",
        "failed_body": (
            "Bluetooth und `0x5B` waren erfolgreich, aber der Scooter hat das Pairing nicht "
            "abgeschlossen. **Die Integration behält den App-Key** und versucht es beim "
            "nächsten Live-Advertisement erneut. Beim nächsten Hinweis einmal kurz die "
            "Einschalttaste drücken. Details: `{details}`"
        ),
        "flow_body": (
            "Bitte jetzt einmal kurz die Einschalttaste am Scooter drücken, um das Pairing "
            "während der Einrichtung zu bestätigen. Lass den Scooter eingeschaltet."
        ),
        "connection_title": "Ninebot/Xiaomi Scooter – Bluetooth-Verbindung wird wiederholt",
        "connection_init": (
            "Bluetooth hat eine Verbindung gemeldet, aber auf die BLE129-Initialisierung kam "
            "keine verwertbare Antwort. Die Integration setzt die Benachrichtigungen erneut "
            "auf und versucht es nach dem nächsten aktuellen Bluetooth-Signal."
        ),
        "connection_link": (
            "Die Bluetooth-Verbindung zum Scooter konnte noch nicht aufgebaut werden. Die "
            "Integration versucht es bei einem neuen aktuellen Bluetooth-Signal erneut."
        ),
        "connection_legacy": (
            "Das ältere M365-Protokoll braucht keinen Pairing-Tastendruck; prüfe "
            "Bluetooth-Reichweite und die Verfügbarkeit des Scooters. "
        ),
        "connection_button": (
            "Die Aufforderung zum kurzen Druck auf die Einschalttaste erscheint automatisch, "
            "sobald der Scooter die Initialisierung bestätigt. "
        ),
        "connection_key_login": (
            "Dieser Scooter kann immer nur mit einem Gerät verbunden sein und braucht nach dem "
            "Einschalten etwa eine halbe Minute. "
        ),
        "connection_footer": (
            "Bitte den Scooter eingeschaltet lassen und andere Scooter-Apps schließen. "
            "Letzte Phase: `{phase}`."
        ),
        "image_alt": "Animation: Einschalttaste am Scooter kurz drücken",
    },
    "pt": {
        "confirm_stored_title": "Ninebot/Xiaomi Scooter – confirme a chave salva",
        "confirm_new_title": "Ninebot/Xiaomi Scooter – confirme o pareamento agora",
        "confirm_stored_body": (
            "**O Bluetooth está conectado; o BLE129 `0x5B` deu certo.** **Aperte agora o botão "
            "de power do patinete uma vez, rapidamente,** para confirmar o login com a chave "
            "**salva** nesta conexão. A chave salva não muda. Deixe o patinete ligado e feche "
            "outros apps do patinete. Prazo: cerca de {seconds} segundos."
        ),
        "confirm_new_body": (
            "**O Bluetooth está conectado; o BLE129 `0x5B` deu certo.** **Aperte agora o botão "
            "de power do patinete uma vez, rapidamente,** para confirmar a **nova** chave do "
            "Home Assistant. Deixe o patinete ligado e feche outros apps do patinete. Prazo: "
            "cerca de {seconds} segundos."
        ),
        "failed_title": "Ninebot/Xiaomi Scooter – pareamento não concluído",
        "failed_body": (
            "O Bluetooth e o `0x5B` deram certo, mas o patinete não concluiu o pareamento. "
            "**A integração mantém a chave** e tenta de novo no próximo anúncio Bluetooth. "
            "No próximo aviso, aperte o botão de power uma vez, rapidamente. "
            "Detalhes: `{details}`"
        ),
        "flow_body": (
            "Aperte agora o botão de power do patinete uma vez, rapidamente, para confirmar o "
            "pareamento durante a configuração. Deixe o patinete ligado."
        ),
        "connection_title": "Ninebot/Xiaomi Scooter – tentando a conexão Bluetooth de novo",
        "connection_init": (
            "O Bluetooth informou uma conexão, mas a inicialização BLE129 não teve resposta "
            "utilizável. A integração reativa as notificações e tenta de novo depois do "
            "próximo sinal Bluetooth."
        ),
        "connection_link": (
            "Ainda não foi possível conectar ao patinete por Bluetooth. A integração tenta de "
            "novo no próximo sinal Bluetooth."
        ),
        "connection_legacy": (
            "O protocolo M365 antigo não precisa do botão para parear; confira o alcance do "
            "Bluetooth e se o patinete está disponível. "
        ),
        "connection_button": (
            "O pedido para apertar o botão de power aparece sozinho assim que o patinete "
            "confirmar a inicialização. "
        ),
        "connection_key_login": (
            "Este patinete se conecta a apenas um dispositivo por vez e leva cerca de meio "
            "minuto para ficar pronto após ser ligado. "
        ),
        "connection_footer": (
            "Deixe o patinete ligado e feche outros apps do patinete. Última fase: `{phase}`."
        ),
        "image_alt": "Animação: apertar rapidamente o botão de power do patinete",
    },
    "it": {
        "confirm_stored_title": "Ninebot/Xiaomi Scooter – conferma la chiave salvata",
        "confirm_new_title": "Ninebot/Xiaomi Scooter – conferma ora l'associazione",
        "confirm_stored_body": (
            "**Il Bluetooth è connesso; BLE129 `0x5B` è riuscito.** **Premi ora una volta, "
            "brevemente, il pulsante di accensione del monopattino** per confermare l'accesso "
            "con la chiave **salvata** per questa connessione. La chiave salvata non cambia. "
            "Lascia acceso il monopattino e chiudi le altre app del monopattino. Tempo a "
            "disposizione: circa {seconds} secondi."
        ),
        "confirm_new_body": (
            "**Il Bluetooth è connesso; BLE129 `0x5B` è riuscito.** **Premi ora una volta, "
            "brevemente, il pulsante di accensione del monopattino** per confermare la "
            "**nuova** chiave di Home Assistant. Lascia acceso il monopattino e chiudi le altre "
            "app del monopattino. Tempo a disposizione: circa {seconds} secondi."
        ),
        "failed_title": "Ninebot/Xiaomi Scooter – associazione non completata",
        "failed_body": (
            "Il Bluetooth e `0x5B` sono riusciti, ma il monopattino non ha completato "
            "l'associazione. **L'integrazione conserva la chiave** e riprova al prossimo "
            "annuncio Bluetooth. Al prossimo avviso premi una volta, brevemente, il pulsante "
            "di accensione. Dettagli: `{details}`"
        ),
        "flow_body": (
            "Premi ora una volta, brevemente, il pulsante di accensione del monopattino per "
            "confermare l'associazione durante la configurazione. Lascia acceso il monopattino."
        ),
        "connection_title": "Ninebot/Xiaomi Scooter – nuovo tentativo di connessione Bluetooth",
        "connection_init": (
            "Il Bluetooth ha segnalato una connessione, ma l'inizializzazione BLE129 non ha "
            "avuto una risposta utilizzabile. L'integrazione riattiva le notifiche e riprova "
            "dopo il prossimo segnale Bluetooth."
        ),
        "connection_link": (
            "Non è ancora stato possibile connettersi al monopattino via Bluetooth. "
            "L'integrazione riprova al prossimo segnale Bluetooth."
        ),
        "connection_legacy": (
            "Il vecchio protocollo M365 non richiede il pulsante per l'associazione; controlla "
            "la portata del Bluetooth e che il monopattino sia disponibile. "
        ),
        "connection_button": (
            "La richiesta di premere il pulsante di accensione compare da sola appena il "
            "monopattino conferma l'inizializzazione. "
        ),
        "connection_key_login": (
            "Questo monopattino può connettersi a un solo dispositivo alla volta e impiega "
            "circa mezzo minuto dopo l'accensione. "
        ),
        "connection_footer": (
            "Lascia acceso il monopattino e chiudi le altre app del monopattino. "
            "Ultima fase: `{phase}`."
        ),
        "image_alt": "Animazione: premere brevemente il pulsante di accensione del monopattino",
    },
}


def notice_text(hass: HomeAssistant, key: str, **values: object) -> str:
    """One notice text in the configured language, English when it has none."""
    language = getattr(getattr(hass, "config", None), "language", None) or "en"
    language = language.split("-")[0].lower()
    return _TEXTS.get(language, _TEXTS["en"])[key].format(**values)


def power_button_image(hass: HomeAssistant) -> str:
    """The animation the pairing dialog looks for to recognise a button request."""
    alt = notice_text(hass, "image_alt")
    return f'\n\n<p align="center"><img alt="{alt}" src="{POWER_BUTTON_IMAGE}"></p>'
