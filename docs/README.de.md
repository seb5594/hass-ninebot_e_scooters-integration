# Ninebot E-Scooters

[🇬🇧 English](../README.md) · [🇩🇪 Deutsch](README.de.md) · [🇧🇷 Português](README.pt-BR.md) · [🇮🇹 Italiano](README.it.md)

> [!IMPORTANT]
> **Bisher sind nur 3 von 14 Modellgruppen auf echter Hardware geprüft.** Du besitzt ein anderes?
> Dann [melde in zwei Minuten, ob es funktioniert](https://github.com/seb5594/hass-ninebot_e_scooters-integration/issues/new?template=scooter-report.yml).
> Es ist ein kurzes Formular, und eine Meldung „alles läuft“ hilft genauso wie ein Fehlerbericht.

Lokale Home-Assistant-Integration für Ninebot/Segway E-Scooter
und kompatible Xiaomi-Modelle. Alles läuft über Bluetooth, ganz ohne Cloud. Nur die neuesten
Xiaomi-Scooter brauchen bei der Einrichtung einmalig ihren Schlüssel aus dem Xiaomi-Konto des
Besitzers.

Die Referenz ist ein Xiaomi 1S mit BLE 1.29 und DRV 1.28. Ein Xiaomi Pro 2 (nur Telemetrie) und ein
Ninebot E2 Pro (mit der Sperre als einziger Steuerung) sind ebenfalls auf Hardware geprüft. Weitere
Profile sind experimentell und benötigen Hardware-Rückmeldungen. Die Integration behält eine
funktionierende Bluetooth-Sitzung und nutzt gespeicherte Schlüssel erneut.

## Modelle und Firmware

| Modell/Familie | Protokoll/Firmware | Funktionen | Prüfstatus |
| --- | --- | --- | --- |
| Xiaomi 1S | 5A A5, BLE129 / DRV1.28 | Telemetrie und abgesicherte Steuerung | Referenzgerät |
| Xiaomi Pro 2 | 5A A5, BLE129 | Telemetrie | Auf Hardware geprüft · [melden](https://github.com/seb5594/hass-ninebot_e_scooters-integration/issues/new?template=scooter-report.yml&model=Xiaomi%20Mi%20Electric%20Scooter%20Pro%202) |
| Xiaomi Essential | 5A A5, BLE129 | Telemetrie | Hardwaretest ausstehend · [melden](https://github.com/seb5594/hass-ninebot_e_scooters-integration/issues/new?template=scooter-report.yml&model=Xiaomi%20Mi%20Electric%20Scooter%20Essential) |
| Xiaomi M365, Vier-Punkte-Anzeige | Unverschlüsseltes 55 AA | Telemetrie | Hardwaretest ausstehend · [melden](https://github.com/seb5594/hass-ninebot_e_scooters-integration/issues/new?template=scooter-report.yml&model=Xiaomi%20M365%20%28four-dot%20display%29) |
| Xiaomi M365 Pro | 5A A5, BLE110/122 | Telemetrie | Hardwaretest ausstehend · [melden](https://github.com/seb5594/hass-ninebot_e_scooters-integration/issues/new?template=scooter-report.yml&model=Xiaomi%20M365%20Pro) |
| Xiaomi 4 Ultra | Schlüssel aus dem Xiaomi-Konto ([Notizen](XIAOMI_KEY_LOGIN.md)) | Telemetrie, nur lesend | Experimentell, noch ohne Rückmeldung · [melden](https://github.com/seb5594/hass-ninebot_e_scooters-integration/issues/new?template=scooter-report.yml&model=Xiaomi%20Electric%20Scooter%204%20Ultra) |
| Xiaomi 4 Pro (2nd Gen) / 5 / 5 Pro / 5 Max | Schlüssel aus dem Xiaomi-Konto ([Notizen](XIAOMI_KEY_LOGIN.md)) | Telemetrie, nur lesend | Experimentell, noch ohne Rückmeldung · [melden](https://github.com/seb5594/hass-ninebot_e_scooters-integration/issues/new?template=scooter-report.yml&model=Xiaomi%20Electric%20Scooter%204%20Pro%20%282nd%20Gen%29%20%2F%205%20%2F%205%20Pro%20%2F%205%20Max) |
| Ninebot ES1 / ES2 / ES3 / ES4 | 5A A5, BLE109/110 | Lesende Wortregister | Experimentell · [melden](https://github.com/seb5594/hass-ninebot_e_scooters-integration/issues/new?template=scooter-report.yml&model=Ninebot%20ES1%20%2F%20ES2%20%2F%20ES3%20%2F%20ES4) |
| Ninebot Max G30 / G30P / G30D / G30E / G30LP / G30LE / G30LD | 5A A5, BLE110/113/114 | Lesende Wortregister | Experimentell · [melden](https://github.com/seb5594/hass-ninebot_e_scooters-integration/issues/new?template=scooter-report.yml&model=Ninebot%20Max%20G30%20family) |
| Ninebot E22 / E25 / E45 | 5A A5, BLE209/213 | Lesende Wortregister | Experimentell · [melden](https://github.com/seb5594/hass-ninebot_e_scooters-integration/issues/new?template=scooter-report.yml&model=Ninebot%20E22%20%2F%20E25%20%2F%20E45) |
| Ninebot E2 Pro | 5A A5, Handshake am Dashboard, ESC- und Akku-Register ([Notizen](E2_PRO_RESEARCH.md)) | Wortregister und Sperre; lokales BlueZ braucht `LEAutoSecurity=false` oder einen aktiven ESPHome-Proxy | Auf Hardware geprüft · [melden](https://github.com/seb5594/hass-ninebot_e_scooters-integration/issues/new?template=scooter-report.yml&model=Ninebot%20E2%20Pro) |
| Ninebot F20 / F25 / F30 / F40 / F65 | 5A A5, BLE307, PC-Adresse | Lesende Wortregister | Experimentell · [melden](https://github.com/seb5594/hass-ninebot_e_scooters-integration/issues/new?template=scooter-report.yml&model=Ninebot%20F20%20%2F%20F25%20%2F%20F30%20%2F%20F40) |
| Ninebot Max G2 / D18 / D28 / D38 | 5A A5, Ninebot-Seriendienst | Lesende Wortregister | Experimentell, noch ohne Rückmeldung · [melden](https://github.com/seb5594/hass-ninebot_e_scooters-integration/issues/new?template=scooter-report.yml&model=Ninebot%20Max%20G2%20%2F%20D18%20%2F%20D28%20%2F%20D38) |
| Ninebot F3 / F3 Pro / Max G3 | 5A A5, VCU-Platinennummern | Lesende VCU-Register | Experimentell, noch ohne Rückmeldung · [melden](https://github.com/seb5594/hass-ninebot_e_scooters-integration/issues/new?template=scooter-report.yml&model=Ninebot%20F3%20%2F%20F3%20Pro%20%2F%20Max%20G3) |

Diese BLE-Versionen stammen aus öffentlichen Implementierungen. Sie garantieren keine
Kompatibilität mit jeder Regions-, Dashboard- oder Firmwarevariante. Nicht unterstützt werden
Xiaomi BLE132 mit 5A AB, alle anderen Xiaomi der Serien 3, 4 und 6, der Xiaomi Elite und der
5 Plus sowie Ninebot F2, E2, E2 Plus, ZT3, GT und die P-Serie.
Modellhinweise im Recherchekatalog bedeuten keine Unterstützung.

Ninebot-Scooter liefern Akkustand, Strom, Spannung, Akkutemperaturen und Statuswort. Reichweite,
Kilometerstand, Firmware, Fehler und Akkuzustand werden schrittweise abgefragt. Die aktuelle
Geschwindigkeit (außer beim E2 Pro), externe ES-Batterien und schreibende Ninebot-Steuerung (außer
der Sperre des E2 Pro) sind noch nicht implementiert. Sensoren, die ein Ninebot-Modell nicht füllen
kann, werden nicht angelegt; ein Wert, den der Scooter nicht liefert, bleibt unbekannt.

### Ninebot F3, F3 Pro und Max G3

Diese Generation nummeriert ihre Platinen anders und hält ihre Werte auf einer
Fahrzeugsteuerung (VCU). Gelesen werden bei jeder Abfrage Akkustand, Restreichweite und
Kilometerstand; Temperatur, Fehlercodes und, wo der Akku eine eigene Platine hat (F3),
Spannung, Strom, Kapazität und Ladezyklen folgen schrittweise. Mit **Automatisch** wird der
Scooter an der antwortenden Platine erkannt und als „Ninebot F3 / Max G3“ angezeigt.

Der Scooter merkt sich **ein einziges** Sitzungspasswort. Zwei Wege führen zur Verbindung:

- **Mit der Einschalttaste koppeln.** Home Assistant setzt ein eigenes Passwort. Die Segway-App
  muss danach neu gekoppelt werden und ersetzt dabei wiederum das Passwort von Home Assistant.
  Besitzer berichten, dass diese Generation den Tastendruck oft ignoriert; es kann mehrere
  Versuche brauchen.
- **Das Passwort der Segway-App verwenden.** Bei der Einrichtung oder später unter
  **Konfigurieren** als **Scooter-Passwort** eintragen (32 Hex-Zeichen). Home Assistant meldet
  sich dann an wie die App, beide funktionieren weiter. Das Passwort verlässt das Handy nie und
  muss deshalb aus einem Bluetooth-Mitschnitt oder einer Handy-Sicherung gelesen werden;
  [ha-ninebot](https://github.com/BobMcGlobus/ha-ninebot) und
  [ha-segway-ninebot](https://github.com/camilo-sx/ha-segway-ninebot) veröffentlichen Werkzeuge dafür.

### Xiaomi 4 Ultra, 4 Pro (2nd Gen), 5, 5 Pro und 5 Max

Diese Scooter lassen sich nicht per Tastendruck koppeln. Sie antworten nur, wenn man ihren
Schlüssel hat, und der liegt im Xiaomi-Konto des Besitzers. Füge den Scooter zuerst in der
Mi Home-App hinzu. Der Einrichtungsdialog von Home Assistant ruft den Schlüssel dann einmalig ab:

1. Scanne den QR-Code oder öffne den Link und erlaube die Anmeldung mit dem Konto, mit dem der
   Scooter hinzugefügt wurde. Home Assistant sieht dein Passwort zu keinem Zeitpunkt und vergisst
   die Anmeldung anschließend wieder.
2. Gib die PIN ein, die du in Mi Home für den Scooter festgelegt hast. Sie entsperrt den
   Schlüssel und wird nicht gespeichert.

Von da an läuft alles lokal. Falls du den Schlüssel bereits mit einem anderen Programm ausgelesen
hast, kannst du ihn stattdessen eingeben. Wird der Scooter erneut in Mi Home hinzugefügt, ändert
sich sein Schlüssel. Home Assistant fragt dann nach dem neuen.

- **Nur lesend:** Die Integration liest Akkustand, Reichweite, Kilometerstand, Spannung, Strom,
  Temperaturen, Akkuzustand, Ladezyklen, Fahrstrecke, Fahrmodus und Fehlercode. Schalten kann sie
  nichts. Seine aktuelle Geschwindigkeit übermittelt der Scooter nicht.
- **Mi Home funktioniert weiterhin:** Der Scooter lässt immer nur eine Bluetooth-Verbindung zu.
  Deshalb bleibt Home Assistant nur so lange verbunden, wie sich die Werte ändern. Nach einem
  geparkten Scooter sieht es alle fünf Minuten.
- **Ausgeschaltet wiederholt er alte Werte:** Der Scooter antwortet weiterhin, aber mit dem, was er
  zuletzt gemessen hat. Werte, die sich seit zehn Minuten nicht geändert haben, werden deshalb
  [als gespeichert gekennzeichnet](#verbindung-und-werte). Das Laden wird nur erkannt, solange er
  eingeschaltet ist.

Andere Projekte haben an echten Scootern gezeigt, dass das bei allen diesen Modellen außer dem
4 Ultra funktioniert. Alles, was über den 4 Ultra bekannt ist, deutet auf dasselbe Protokoll hin,
aber bisher hat das noch niemand bestätigt. Falls du einen besitzt,
[sag mir bitte, wie es gelaufen ist](https://github.com/seb5594/hass-ninebot_e_scooters-integration/issues/new?template=scooter-report.yml&model=Xiaomi%20Electric%20Scooter%204%20Ultra).
Was belegt ist und was nicht, steht in [XIAOMI_KEY_LOGIN.md](XIAOMI_KEY_LOGIN.md).

## Installation

Voraussetzungen: **Home Assistant 2023.2 oder neuer** und ein Bluetooth-Adapter oder aktiver
ESPHome-Bluetooth-Proxy. Andere Scooter-Apps vor der Einrichtung trennen. Home Assistant vor 2026.6
kann keinen einmaligen aktiven Scan anfordern, vor 2026.8 nicht die letzte Sichtung wiedergeben. Die
Integration wartet dann auf die nächste Aussendung des Scooters, und das Verbinden kann etwas länger
dauern.

1. Per HACS oder Marketplace installieren (siehe unten) oder manuell im Terminal von Home Assistant
   (SSH-/Terminal-App). Diese Befehle laden die neueste Version:

   ```bash
   cd /config
   mkdir -p custom_components/ninebot_e_scooters
   wget -O /tmp/ninebot_e_scooters.zip \
     https://github.com/seb5594/hass-ninebot_e_scooters-integration/releases/latest/download/ninebot_e_scooters.zip
   unzip -o /tmp/ninebot_e_scooters.zip -d custom_components/ninebot_e_scooters
   rm /tmp/ninebot_e_scooters.zip
   ```

   Danach Home Assistant neu starten. Ältere Versionen stehen unter
   [Releases](https://github.com/seb5594/hass-ninebot_e_scooters-integration/releases).
2. Scooter einschalten. Home Assistant findet ihn meistens von selbst und bietet ihn unter
   **Einstellungen → Geräte & Dienste** an. Falls nicht, dort **Integration hinzufügen** wählen und
   nach **Ninebot E-Scooters** suchen. Passendes Modell auswählen und bei Bedarf zusätzliche
   Sensoren ankreuzen (siehe unten).
3. Erst beim zentrierten Pairing-Hinweis einmal kurz die Einschalttaste drücken. Neuere
   Xiaomi-Scooter fragen stattdessen nach
   [ihrem Schlüssel](#xiaomi-4-ultra-4-pro-2nd-gen-5-5-pro-und-5-max).

HACS und Marketplace: In HACS (Home Assistant 2026.10 und älter) oder unter **Einstellungen →
Marketplace** (ab 2026.11) nach **Ninebot E-Scooters** suchen oder die Schaltfläche **HACS ·
Marketplace** der englischen README verwenden und die Integration herunterladen; installiert wird
die neueste Version. Falls die Suche nichts findet, zuerst an derselben Stelle
`https://github.com/seb5594/hass-ninebot_e_scooters-integration` als benutzerdefiniertes Repository
(Kategorie **Integration**) hinzufügen. `ninebot_e_scooters.zip` enthält die Integration direkt im
Wurzelverzeichnis der ZIP-Datei und dient HACS genauso wie der manuellen Installation.

**Umstieg von `xiaomi_scooter`:** Die neue technische Domain ist `ninebot_e_scooters`.
Dies ist kein automatisches Update des alten Config Entries. Zuerst eine HA-Sicherung
anlegen, bisherige Entity-IDs notieren und die alte Integration entfernen. Den alten
Komponentenordner entfernen, den neuen installieren und den Scooter neu einrichten.
Pairing wird dabei neu bestätigt. Anschließend Entity-IDs und Automationen prüfen.
Die beiden Integrationen dürfen nicht gleichzeitig denselben Scooter verbinden.
Keine Dateien unter `.storage` von Hand bearbeiten.

Scooter werden an den Daten erkannt, die ihr Bluetooth-Modul aussendet, und nicht nur am Namen.
Auch ein umbenannter Scooter wird also gefunden. Wenn kein Gerät gefunden wird: erneut suchen oder
Bluetooth-Adresse und den exakten ausgesendeten Bluetooth-Namen eingeben. Der Name ist Teil der
Verschlüsselung und kann von deiner frei gewählten Gerätebezeichnung abweichen.

Tritt ein anderer Scooter an die Stelle des bisherigen, wähle im Menü der Integration **Neu
konfigurieren** (Home Assistant 2024.4 oder neuer). Abfrageintervall und zusätzliche Sensoren
bleiben dabei, wie sie sind.

## Verbindung und Werte

Der Standard-Leseabstand beträgt zehn Sekunden; in den Optionen sind fünf bis 120
Sekunden möglich. Für einen geparkten Scooter sind 20–30 Sekunden oft ausreichend.

Eine funktionierende Sitzung bleibt bestehen, außer bei den
[neueren Xiaomi-Scootern](#xiaomi-4-ultra-4-pro-2nd-gen-5-5-pro-und-5-max). Nach einem
Abbruch braucht der nächste Versuch eine neue, aktuelle Bluetooth-Sichtung. Ein Ninebot, der
das Passwort vom ersten Pairing noch kennt, wird direkt damit angemeldet, ohne dass die
Einschalttaste gedrückt werden muss. Andere gespeicherte Sitzungen werden zuerst mit einem
verschlüsselten Lesezugriff geprüft. Timeouts ersetzen den App-Key nicht. Wiederholte Fehler
verlängern die Pause; ein nicht bestätigtes Pairing wird frühestens nach einer Minute erneut
versucht. Das soll unnötige Verbindungswechsel reduzieren. Firmwaregesteuerte
Verbindungstöne können trotzdem auftreten.

Akkustand, Akkukapazität, -spannung, -strom und -leistung, Gesamtkilometer, die vom Scooter
gemeldete Reichweite, der Ladevorgang und die Verbindung werden immer angelegt. Weitere Sensoren
sind in Gruppen zusammengefasst und zunächst aus, weil sie sich bei einem abgestellten Scooter kaum
ändern: Fahrdaten (inklusive Referenzreichweite des 1S), Temperaturen, Akkuzustand,
Geräteinformationen und Statuscodes als Rohwert. Sie lassen sich bei der Einrichtung oder später
unter **Konfigurieren** ankreuzen; eine abgewählte Gruppe entfernt ihre Sensoren wieder. Bei den
Xiaomi-Modellen, die keinen Schlüssel brauchen, sind die gemeldete Reichweite, die Zellspannungen
und die Seriennummer zunächst deaktiviert; du kannst sie auf der Geräteseite aktivieren.

Auf der Geräteseite stehen außerdem Modell und Firmware. Versionen, Seriennummer und
Herstellungsdatum des Akkus werden nach jeder neuen Verbindung erneut gelesen, bei den neueren
Xiaomi-Scootern einmal am Tag. Ein Firmware-Update oder ein neuer Akku erscheint deshalb von selbst.

Jeder Messwert trägt das Attribut `value_is_cached`. Es ist `false`, solange der Scooter Messwerte
liefert. Bricht die Verbindung ab oder kommt zehn Minuten lang nichts Neues, bleiben die letzten
Werte sichtbar: `value_is_cached` wechselt auf `true`, und `last_live_telemetry` nennt den Zeitpunkt
der Messung. Die einzige Ausnahme ist „Wird geladen“: Zehn Minuten nach der letzten Messung wird
dieser Zustand unbekannt, weil der Scooter inzwischen vom Ladegerät getrennt sein kann. Die
1S-Referenzreichweite ist eine einfache Akkuprozent-Schätzung.

Schloss, Rücklicht, Rekuperation, Fahrmodus und Tempomat bleiben auf das bestätigte
Xiaomi-1S-Profil begrenzt. Der Ninebot E2 Pro lässt sich zusätzlich sperren und entsperren;
alle anderen Modelle werden nur gelesen und erhalten keine Steuerungen. Steuerungen
benötigen aktuelle Stillstandstelemetrie und bestätigte Rücklesung.

### Ninebot E2 Pro mit BlueZ

Der E2 Pro gibt sich zusätzlich als Bluetooth-Tastatur (HID) aus. BlueZ fordert daraufhin
sofort eine Kopplung an, der Scooter lehnt ab und die Verbindung bricht ab. Die Integration
zeigt dann einen Reparaturhinweis. Eine dieser Lösungen hilft:

- ein ESPHome-Bluetooth-Proxy mit `active: true`, näher am Scooter als der Adapter; oder
- auf dem Bluetooth-Host `LEAutoSecurity=false` im Abschnitt `[General]` von
  `/etc/bluetooth/input.conf`, danach den Bluetooth-Dienst neu starten.

Details in [E2_PRO_RESEARCH.md](E2_PRO_RESEARCH.md).

Im Standby bleibt Bluetooth beim E2 Pro an, aber sein Controller antwortet nicht mehr. Die
Integration hält dann die Verbindung offen und fragt alle 30 Sekunden erneut, weil jede neue
Verbindung den Scooter piepen lässt. Die letzten Werte bleiben stehen, bis er aufwacht.

## Wenn die Verbindung hakt

- Andere Bluetooth-Apps trennen, Scooter eingeschaltet und beim Pairing nahe am Adapter lassen.
- Exakten Bluetooth-Namen, Modell und Firmware prüfen.
- Den Tastendruck erst nach dem Hinweis ausführen und die Wiederholungspause abwarten.
- Nicht wiederholt neu laden oder den gespeicherten Schlüssel löschen.
- Diagnose im Integrationsmenü herunterladen und Modell, BLE/DRV, Adapter/Proxy und Ablauf angeben.

Bei Bedarf Debug-Logging aktivieren:

```yaml
logger:
  logs:
    custom_components.ninebot_e_scooters: debug
```

## Kompatibilität prüfen und mithelfen

1. Modell, Region und BLE-/DRV-/BMS-Version in der Hersteller-App notieren.
2. Passendes Profil wählen und zuerst nur Telemetrie prüfen. Akkustand, Spannung,
   Temperatur und Kilometerstand mit der Hersteller-App vergleichen; Apps nacheinander nutzen.
3. HA-Neustart, Scooter-Neustart und eine kurze Reichweitenunterbrechung testen.
4. [Modellbericht erstellen](https://github.com/seb5594/hass-ninebot_e_scooters-integration/issues/new?template=model-support.yml):
   Ergebnis, Firmware, Adapter/Proxy und bereinigte Diagnose anhängen.

Ist dein Modell noch nicht geprüft, bittet dich Home Assistant nach drei Tagen mit Messwerten einmal
um eine kurze Rückmeldung: mit einem Hinweis unter **Reparaturen**, den du ignorieren kannst.

Ein gleicher Bluetooth-Name oder eine erfolgreiche GATT-Verbindung beweist noch
keine Protokollkompatibilität. Fehlende Werte, wiederholte Pairing-Aufforderungen oder
ein abweichender Rahmen sind ebenfalls hilfreiche Rückmeldungen.

[Ausführlicher Testablauf](COMPATIBILITY.md) ·
[Entwicklung und Modellvorlagen](CONTRIBUTING.md) ·
[Architektur](ARCHITECTURE.md) · [Release-Anleitung](RELEASING.md) ·
[Änderungen](../CHANGELOG.md)

## Danksagung

Ein ausdrückliches Dankeschön an **ScooterHacking** für das Reverse Engineering,
das [Wiki](https://wiki.scooterhacking.org/doku.php?id=nbdocs) und das ausführliche
[Ninebot ES Scooter Protocol PDF](https://wiki.scooterhacking.org/lib/exe/fetch.php?media=ninebot_es_scooter_protocol_918.pdf)
(Abschrift in [NINEBOT_ES_PROTOCOL.md](NINEBOT_ES_PROTOCOL.md)). Diese Dokumentation bildet die
wichtigste Protokollgrundlage des Projekts. Die neueren Xiaomi-Scooter funktionieren dank [adrisg](https://github.com/adrisg/ha-scooter),
[mehesbalazs](https://github.com/mehesbalazs/xiaomi-scooter-4-pro-2),
[wajo666](https://github.com/wajo666/homeassistant-xiaomi-scooter-elite),
[KuziaMother](https://github.com/KuziaMother/SCOOTER_5_PRO),
[desperado0044](https://github.com/desperado0044/xiaomi-scooter-link) und
[Gadgetbridge](https://gadgetbridge.org/gadgets/scooters/xiaomi/),
die ihre Erkenntnisse über ihre eigenen Scooter veröffentlicht haben.

## Danke sagen ☕

Ich stecke viel Freizeit in diese Projekte, weil es mir wirklich Spaß macht, neue Ideen für
Home Assistant in etwas Nützliches zu verwandeln und mit der Community zu teilen. Viele der
Smart-Home-Gadgets, die ich kaufe, landen früher oder später hier – am liebsten lokal und ohne
Cloud! So viel Spaß es macht, hinter jedem Projekt stecken trotzdem viel Zeit und Arbeit.

Wenn dir eines meiner Projekte gefällt oder deinen Alltag ein bisschen leichter macht, würden
mir ein GitHub-Stern ⭐, Feedback oder ein heißes Getränk für meine nächste schlaflose Nacht viel
bedeuten. Jede Unterstützung motiviert mich, weitere Ideen umzusetzen!

[![PayPal](https://img.shields.io/static/v1?label=Support&message=PayPal&color=0070BA&logo=paypal&logoColor=white&style=for-the-badge)](https://paypal.me/seb5594) [![Buy me a beer](https://raw.githubusercontent.com/seb5594/Home-Assistant-Apps/473dc258f963096745aac327df54950eb9b59066/.github/assets/support-beer.svg)](https://buymeacoffee.com/seb5594)

## Lizenz

Das Projekt steht unter der [MIT-Lizenz](../LICENSE). Rechte Dritter an übernommenem
Material bleiben bestehen, siehe [Lizenzentscheidung](LICENSING.md) und
[Herkunftshinweise](THIRD_PARTY.md).
