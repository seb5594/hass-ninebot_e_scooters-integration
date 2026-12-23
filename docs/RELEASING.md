# Release veröffentlichen

Ein neues Release entsteht, sobald die Manifest-Version
(`custom_components/ninebot_e_scooters/manifest.json`) auf `main` neu ist. Tag und Titel
lauten wie die Version, seit `2026.11.20` ohne vorangestelltes `v`. Die Prüfsumme der
ZIP-Datei steht als letzte Zeile in den Release-Hinweisen.

Versionen heißen nach dem Datum des Releases, zum Beispiel `2026.12.23`. Jedes weitere Release
am selben Tag bekommt eine laufende Nummer: `2026.12.23.1`, `2026.12.23.2` und so weiter.

1. Manifest-Version erhöhen und `CHANGELOG.md` ergänzen. Die Cache-Version des
   Pairing-Moduls folgt der Manifest-Version von selbst.
2. Änderungen auf `main` übernehmen und den grünen **CI**-Lauf abwarten.
3. Die Pipeline veröffentlicht das Release mit `ninebot_e_scooters.zip`. Ein vorhandenes
   Release wird nicht überschrieben.

Für eine Prüfung vorab **Actions → Home Assistant CI → Run workflow** auf `main` starten und
`draft` aktiviert lassen: Es entsteht ein Release-Entwurf, den du ergänzen und
veröffentlichen kannst.

Die gesamte Pipeline kommt aus `seb5594/hass-workflows`; `.github/workflows/ci.yml` ruft sie
mit einem festen Commit auf und darf nicht lokal angepasst werden. Neue Pins kommen über
`managed.py sync` der Engine. Für die Veröffentlichung wird `ORCHESTRATION_PAT` (Leserecht auf
das private Engine-Repository) benötigt.

| Datei | Zweck |
| --- | --- |
| `ninebot_e_scooters.zip` | HACS und manuelle Installation (`wget`), Integration direkt im ZIP-Wurzelordner |
