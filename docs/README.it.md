# Ninebot E-Scooters

[🇬🇧 English](../README.md) · [🇩🇪 Deutsch](README.de.md) · [🇧🇷 Português](README.pt-BR.md) · [🇮🇹 Italiano](README.it.md)

> [!IMPORTANT]
> **Finora solo 3 di 14 gruppi di modelli sono stati verificati su hardware reale.** Ne hai un altro?
> Allora [dimmi in due minuti se funziona](https://github.com/seb5594/hass-ninebot_e_scooters-integration/issues/new?template=scooter-report.yml).
> È un modulo breve, e una segnalazione che tutto funziona aiuta quanto una segnalazione di bug.

Integrazione locale di Home Assistant per monopattini elettrici Ninebot/Segway e modelli Xiaomi
compatibili. Tutto funziona tramite Bluetooth, senza cloud. Solo i monopattini Xiaomi più recenti
richiedono, una sola volta durante la configurazione, la loro chiave dall'account Xiaomi del
proprietario.

Il dispositivo di riferimento è uno Xiaomi 1S con BLE 1.29 e DRV 1.28. Anche uno Xiaomi Pro 2 (solo
telemetria) e un Ninebot E2 Pro (con il blocco come unico comando) sono verificati su hardware. Gli
altri profili sono sperimentali e hanno bisogno di riscontri sull'hardware. L'integrazione tiene
aperta una sessione Bluetooth funzionante e riutilizza le chiavi salvate.

## Modelli e firmware

| Modello / famiglia | Protocollo / firmware | Funzioni | Stato |
| --- | --- | --- | --- |
| Xiaomi 1S | 5A A5, BLE129 / DRV1.28 | Telemetria e comandi protetti | Dispositivo di riferimento |
| Xiaomi Pro 2 | 5A A5, BLE129 | Telemetria | Verificato su hardware · [segnala](https://github.com/seb5594/hass-ninebot_e_scooters-integration/issues/new?template=scooter-report.yml&model=Xiaomi%20Mi%20Electric%20Scooter%20Pro%202) |
| Xiaomi Essential | 5A A5, BLE129 | Telemetria | Test su hardware in attesa · [segnala](https://github.com/seb5594/hass-ninebot_e_scooters-integration/issues/new?template=scooter-report.yml&model=Xiaomi%20Mi%20Electric%20Scooter%20Essential) |
| Xiaomi M365, display a quattro punti | 55 AA non cifrato | Telemetria | Test su hardware in attesa · [segnala](https://github.com/seb5594/hass-ninebot_e_scooters-integration/issues/new?template=scooter-report.yml&model=Xiaomi%20M365%20%28four-dot%20display%29) |
| Xiaomi M365 Pro | 5A A5, BLE110/122 | Telemetria | Test su hardware in attesa · [segnala](https://github.com/seb5594/hass-ninebot_e_scooters-integration/issues/new?template=scooter-report.yml&model=Xiaomi%20M365%20Pro) |
| Xiaomi 4 Ultra | Chiave dell'account Xiaomi ([note](XIAOMI_KEY_LOGIN.md)) | Telemetria in sola lettura | Sperimentale, ancora nessuna segnalazione · [segnala](https://github.com/seb5594/hass-ninebot_e_scooters-integration/issues/new?template=scooter-report.yml&model=Xiaomi%20Electric%20Scooter%204%20Ultra) |
| Xiaomi 4 Pro (2nd Gen) / 5 / 5 Pro / 5 Max | Chiave dell'account Xiaomi ([note](XIAOMI_KEY_LOGIN.md)) | Telemetria in sola lettura | Sperimentale, ancora nessuna segnalazione · [segnala](https://github.com/seb5594/hass-ninebot_e_scooters-integration/issues/new?template=scooter-report.yml&model=Xiaomi%20Electric%20Scooter%204%20Pro%20%282nd%20Gen%29%20%2F%205%20%2F%205%20Pro%20%2F%205%20Max) |
| Ninebot ES1 / ES2 / ES3 / ES4 | 5A A5, BLE109/110 | Registri in sola lettura | Sperimentale · [segnala](https://github.com/seb5594/hass-ninebot_e_scooters-integration/issues/new?template=scooter-report.yml&model=Ninebot%20ES1%20%2F%20ES2%20%2F%20ES3%20%2F%20ES4) |
| Ninebot Max G30 / G30P / G30D / G30E / G30LP / G30LE / G30LD | 5A A5, BLE110/113/114 | Registri in sola lettura | Sperimentale · [segnala](https://github.com/seb5594/hass-ninebot_e_scooters-integration/issues/new?template=scooter-report.yml&model=Ninebot%20Max%20G30%20family) |
| Ninebot E22 / E25 / E45 | 5A A5, BLE209/213 | Registri in sola lettura | Sperimentale · [segnala](https://github.com/seb5594/hass-ninebot_e_scooters-integration/issues/new?template=scooter-report.yml&model=Ninebot%20E22%20%2F%20E25%20%2F%20E45) |
| Ninebot E2 Pro | 5A A5, handshake sul cruscotto, registri dell'ESC e della batteria ([note](E2_PRO_RESEARCH.md)) | Registri e blocco; con BlueZ locale servono `LEAutoSecurity=false` o un proxy ESPHome attivo | Verificato su hardware · [segnala](https://github.com/seb5594/hass-ninebot_e_scooters-integration/issues/new?template=scooter-report.yml&model=Ninebot%20E2%20Pro) |
| Ninebot F20 / F25 / F30 / F40 / F65 | 5A A5, BLE307, indirizzo PC | Registri in sola lettura | Sperimentale · [segnala](https://github.com/seb5594/hass-ninebot_e_scooters-integration/issues/new?template=scooter-report.yml&model=Ninebot%20F20%20%2F%20F25%20%2F%20F30%20%2F%20F40) |
| Ninebot Max G2 / D18 / D28 / D38 | 5A A5, servizio seriale Ninebot | Registri in sola lettura | Sperimentale, ancora nessuna segnalazione · [segnala](https://github.com/seb5594/hass-ninebot_e_scooters-integration/issues/new?template=scooter-report.yml&model=Ninebot%20Max%20G2%20%2F%20D18%20%2F%20D28%20%2F%20D38) |
| Ninebot F3 / F3 Pro / Max G3 | 5A A5, numerazione delle schede VCU | Registri VCU in sola lettura | Sperimentale, ancora nessuna segnalazione · [segnala](https://github.com/seb5594/hass-ninebot_e_scooters-integration/issues/new?template=scooter-report.yml&model=Ninebot%20F3%20%2F%20F3%20Pro%20%2F%20Max%20G3) |

Queste versioni BLE provengono da implementazioni pubbliche. Non garantiscono la compatibilità
con ogni variante di regione, cruscotto o firmware. Non sono supportati Xiaomi BLE132 con 5A AB,
tutti gli altri Xiaomi delle serie 3, 4 e 6, gli Xiaomi Elite e 5 Plus e le serie Ninebot F2, E2 ed
E2 Plus, ZT3, GT e P. Le note sui modelli nel catalogo di ricerca non indicano supporto.

I monopattini Ninebot riportano livello della batteria, corrente, tensione, temperature della
batteria e la parola di stato. Autonomia, contachilometri, firmware, errori e stato della batteria
vengono letti un po' alla volta. Velocità attuale (tranne sull'E2 Pro), batterie esterne dell'ES e
comandi in scrittura per Ninebot (tranne il blocco dell'E2 Pro) non sono ancora implementati. I
sensori per cui un modello Ninebot non fornisce valori non vengono creati; un valore che il
monopattino non comunica resta sconosciuto.

### Ninebot F3, F3 Pro e Max G3

Questa generazione numera le schede in modo diverso e tiene i valori su un'unità di controllo
del veicolo (VCU). L'integrazione legge livello della batteria, autonomia residua e
contachilometri a ogni lettura; temperatura, codici di errore e, dove la batteria ha una scheda
propria (F3), tensione, corrente, capacità e cicli di carica arrivano un po' alla volta. Un
monopattino impostato su **Automatico** viene riconosciuto dalla scheda che risponde e mostrato
come "Ninebot F3 / Max G3".

Il monopattino memorizza **una sola** password di sessione. Ci sono due modi per collegarsi:

- **Associare con il pulsante di accensione.** Home Assistant imposta la propria password. L'app
  Segway va poi associata di nuovo, e a sua volta sostituisce la password di Home Assistant. I
  proprietari riferiscono che questa generazione spesso ignora la pressione del pulsante, quindi
  possono servire più tentativi.
- **Usare la password dell'app Segway.** Inseriscila come **Password del monopattino** durante la
  configurazione o in seguito in **Configura** (32 caratteri esadecimali). Home Assistant accede
  come fa l'app e funzionano entrambi. La password non lascia mai il telefono, quindi va letta da
  una cattura Bluetooth o da un backup del telefono;
  [ha-ninebot](https://github.com/BobMcGlobus/ha-ninebot) e
  [ha-segway-ninebot](https://github.com/camilo-sx/ha-segway-ninebot) pubblicano strumenti per
  farlo.

### Xiaomi 4 Ultra, 4 Pro (2nd Gen), 5, 5 Pro e 5 Max

Questi monopattini non si possono associare con un pulsante. Rispondono solo a chi possiede la
loro chiave, che è conservata nell'account Xiaomi del proprietario. Aggiungi prima il monopattino
nell'app Mi Home. La finestra di configurazione di Home Assistant recupera poi la chiave una sola
volta:

1. Scansiona il codice QR o apri il link e autorizza l'accesso con l'account che ha aggiunto il
   monopattino. Home Assistant non vede mai la tua password e poi dimentica l'accesso.
2. Inserisci il PIN che hai impostato per il monopattino in Mi Home. Sblocca la chiave e non viene
   memorizzato.

Da quel momento in poi tutto rimane in locale. Se hai già letto la chiave con un altro programma,
puoi inserire direttamente quella. Quando il monopattino viene aggiunto di nuovo in Mi Home, la sua
chiave cambia. Home Assistant chiede allora quella nuova.

- **Sola lettura:** l'integrazione legge livello della batteria, autonomia, contachilometri,
  tensione, corrente, temperature, stato della batteria, cicli di carica, distanza percorsa,
  modalità di marcia e codice di errore. Non può attivare né modificare nulla. Il monopattino non
  trasmette la velocità attuale.
- **Mi Home continua a funzionare:** il monopattino accetta una sola connessione Bluetooth alla
  volta. Per questo Home Assistant rimane connesso solo finché i valori cambiano e controlla un
  monopattino parcheggiato ogni cinque minuti.
- **Da spento ripete i valori precedenti:** il monopattino continua a rispondere, ma con gli ultimi
  valori misurati. I valori che non cambiano da dieci minuti vengono quindi
  [contrassegnati come memorizzati](#connessione-e-valori). La ricarica viene rilevata solo quando
  è acceso.

Altri progetti hanno dimostrato su monopattini reali che questo funziona per tutti questi modelli
tranne il 4 Ultra. Tutto ciò che si sa sul 4 Ultra indica lo stesso protocollo, ma nessuno lo ha
ancora confermato. Se ne possiedi uno,
[fammi sapere com'è andata](https://github.com/seb5594/hass-ninebot_e_scooters-integration/issues/new?template=scooter-report.yml&model=Xiaomi%20Electric%20Scooter%204%20Ultra).
[XIAOMI_KEY_LOGIN.md](XIAOMI_KEY_LOGIN.md) descrive ciò che è dimostrato e ciò che non lo è.

## Installazione

Requisiti: **Home Assistant 2023.2 o successivo** e un adattatore Bluetooth o un proxy
Bluetooth ESPHome attivo. Scollega le altre app del monopattino prima della configurazione. Home
Assistant prima della 2026.6 non può chiedere una scansione attiva singola e prima della 2026.8 non
può riusare l'ultimo annuncio visto. In quel caso l'integrazione aspetta il prossimo annuncio del
monopattino e la connessione può richiedere un po' più di tempo.

1. Installa tramite HACS o il Marketplace (vedi sotto), oppure manualmente dal terminale di Home
   Assistant (SSH o app Terminal). Questi comandi scaricano la release più recente:

   ```bash
   cd /config
   mkdir -p custom_components/ninebot_e_scooters
   wget -O /tmp/ninebot_e_scooters.zip \
     https://github.com/seb5594/hass-ninebot_e_scooters-integration/releases/latest/download/ninebot_e_scooters.zip
   unzip -o /tmp/ninebot_e_scooters.zip -d custom_components/ninebot_e_scooters
   rm /tmp/ninebot_e_scooters.zip
   ```

   Poi riavvia Home Assistant. Le versioni precedenti si trovano tra le
   [release](https://github.com/seb5594/hass-ninebot_e_scooters-integration/releases).
2. Accendi il monopattino. Di solito Home Assistant lo trova da solo e lo propone in **Impostazioni
   → Dispositivi e servizi**. Altrimenti scegli lì **Aggiungi integrazione** e cerca **Ninebot
   E-Scooters**. Scegli il modello giusto e spunta i sensori aggiuntivi che vuoi (vedi sotto).
3. Premi il pulsante di accensione una volta, brevemente, solo quando compare al centro la
   richiesta di associazione. I monopattini Xiaomi più recenti chiedono invece
   [la loro chiave](#xiaomi-4-ultra-4-pro-2nd-gen-5-5-pro-e-5-max).

HACS e Marketplace: cerca **Ninebot E-Scooters** in HACS (Home Assistant 2026.10 e precedenti)
o in **Impostazioni → Marketplace** (2026.11 e successivi), oppure usa il pulsante
**HACS · Marketplace** del README in inglese, poi scaricala; viene installata la release più
recente. Se la ricerca non la trova, aggiungi prima, nello stesso punto,
`https://github.com/seb5594/hass-ninebot_e_scooters-integration` come repository personalizzato
(categoria **Integration**). `ninebot_e_scooters.zip` contiene l'integrazione direttamente nella
radice dello ZIP e serve sia per HACS sia per l'installazione manuale.

**Migrazione da `xiaomi_scooter`:** il nuovo dominio tecnico è `ninebot_e_scooters`. Non è un
aggiornamento automatico della vecchia voce di configurazione. Fai prima un backup di Home
Assistant, annota gli ID delle entità attuali e rimuovi la vecchia integrazione. Elimina la
cartella del vecchio componente, installa quello nuovo e configura di nuovo il monopattino.
L'associazione va confermata di nuovo. Poi controlla ID delle entità e automazioni. Le due
integrazioni non devono collegarsi allo stesso monopattino nello stesso momento. Non modificare
a mano i file in `.storage`.

I monopattini vengono riconosciuti dai dati che il loro modulo Bluetooth trasmette e non solo dal
nome, quindi anche un monopattino rinominato viene trovato. Se non compare nessun dispositivo: cerca
di nuovo, oppure inserisci l'indirizzo Bluetooth e il nome Bluetooth trasmesso esatto. Il nome fa
parte della cifratura e può essere diverso dal nome che hai scelto tu.

Se un altro monopattino prende il posto di quello attuale, scegli **Riconfigura** nel menu
dell'integrazione (Home Assistant 2024.4 o successivo). L'intervallo di lettura e i sensori
aggiuntivi restano invariati.

## Connessione e valori

L'intervallo di lettura predefinito è di dieci secondi; le opzioni consentono da cinque a 120
secondi. Per un monopattino fermo spesso bastano 20–30 secondi.

Una sessione funzionante resta aperta, tranne che con i
[monopattini Xiaomi più recenti](#xiaomi-4-ultra-4-pro-2nd-gen-5-5-pro-e-5-max). Dopo
un'interruzione il tentativo successivo ha bisogno di un nuovo annuncio Bluetooth. Un Ninebot che
ricorda ancora la password della prima associazione effettua l'accesso con quella, senza premere
il pulsante di accensione. Le altre sessioni salvate vengono prima verificate con una lettura
cifrata. I timeout non sostituiscono la chiave dell'app. Errori ripetuti allungano la pausa;
un'associazione non confermata viene ritentata non prima di un minuto. Serve a ridurre le
riconnessioni inutili. I suoni di connessione emessi dal firmware possono comunque capitare.

Livello della batteria, capacità, tensione, corrente e potenza, il contachilometri, l'autonomia
indicata dal monopattino, lo stato di ricarica e la connessione vengono sempre creati. Gli altri
sensori arrivano in gruppi che partono disattivati, perché cambiano poco con il monopattino fermo:
dati di guida (inclusa la stima dell'autonomia di riferimento dell'1S), temperature, stato della
batteria, informazioni sul dispositivo e codici di stato grezzi. Spuntali durante la configurazione
o in seguito in **Configura**; togliendo la spunta a un gruppo i suoi sensori vengono rimossi. Nei
modelli Xiaomi che non richiedono una chiave, l'autonomia indicata, le tensioni delle celle e il
numero di serie partono disattivati; puoi attivarli nella pagina del dispositivo.

La pagina del dispositivo mostra anche modello e firmware. Versioni, numero di serie e data di
produzione della batteria vengono riletti dopo ogni nuova connessione, con i monopattini Xiaomi più
recenti una volta al giorno. Un aggiornamento del firmware o una batteria nuova compaiono quindi da
soli.

Ogni valore misurato riporta `value_is_cached`, che è `false` finché il monopattino fornisce letture.
Quando la connessione si interrompe o per dieci minuti non arriva nulla di nuovo, gli ultimi valori
restano visibili: `value_is_cached` diventa `true` e `last_live_telemetry` indica quando sono stati
letti. L'unica eccezione è lo stato "In carica": dieci minuti dopo l'ultima lettura diventa
sconosciuto, perché nel frattempo il monopattino potrebbe essere stato scollegato dal caricatore.
L'autonomia di riferimento dell'1S è una stima semplice basata sulla percentuale della batteria.

Blocco, luce posteriore, recupero di energia, modalità di marcia e cruise control restano
limitati al profilo confermato dello Xiaomi 1S. Anche il Ninebot E2 Pro può essere bloccato e
sbloccato; tutti gli altri modelli sono in sola lettura e non hanno comandi. I comandi
richiedono telemetria attuale a monopattino fermo e una conferma tramite rilettura.

### Ninebot E2 Pro con BlueZ

L'E2 Pro si presenta anche come tastiera Bluetooth (HID). BlueZ chiede l'associazione appena lo
rileva, il monopattino rifiuta e la connessione cade. In questo caso l'integrazione mostra un
avviso di riparazione. Usa una di queste soluzioni:

- un proxy Bluetooth ESPHome con `active: true`, più vicino al monopattino dell'adattatore; oppure
- sull'host Bluetooth, `LEAutoSecurity=false` nella sezione `[General]` di
  `/etc/bluetooth/input.conf`, poi riavvia il servizio Bluetooth.

Dettagli in [E2_PRO_RESEARCH.md](E2_PRO_RESEARCH.md).

In standby l'E2 Pro tiene acceso il Bluetooth, ma il suo controller smette di rispondere.
L'integrazione allora tiene aperta la connessione e chiede di nuovo ogni 30 secondi, perché ogni
nuova connessione fa suonare il monopattino. Gli ultimi valori restano visibili finché non si
risveglia.

## Quando la connessione si blocca

- Scollega le altre app Bluetooth; tieni il monopattino acceso e vicino all'adattatore durante
  l'associazione.
- Controlla il nome Bluetooth esatto, il modello e il firmware.
- Premi il pulsante solo dopo la richiesta e aspetta la pausa tra i tentativi.
- Non ricaricare più volte l'integrazione e non cancellare la chiave salvata.
- Scarica la diagnostica dal menu dell'integrazione e indica modello, BLE/DRV, adattatore/proxy
  e cosa è successo.

Se serve, attiva il log di debug:

```yaml
logger:
  logs:
    custom_components.ninebot_e_scooters: debug
```

## Verificare la compatibilità e dare una mano

1. Annota modello, regione e versione BLE/DRV/BMS nell'app del produttore.
2. Scegli il profilo giusto e all'inizio controlla solo la telemetria. Confronta livello della
   batteria, tensione, temperatura e contachilometri con l'app del produttore; usa le app una
   alla volta.
3. Prova un riavvio di Home Assistant, un riavvio del monopattino e una breve perdita di
   portata.
4. [Crea una segnalazione del modello](https://github.com/seb5594/hass-ninebot_e_scooters-integration/issues/new?template=model-support.yml):
   allega il risultato, il firmware, l'adattatore/proxy e la diagnostica ripulita dai dati
   personali.

Se il tuo modello non è ancora stato verificato, dopo tre giorni di letture Home Assistant ti chiede
una volta una breve segnalazione: con un avviso in **Riparazioni**, che puoi ignorare.

Un nome Bluetooth identico o una connessione GATT riuscita non dimostrano la compatibilità del
protocollo. Anche valori mancanti, richieste di associazione ripetute o un frame diverso sono
riscontri utili.

[Procedura di test dettagliata](COMPATIBILITY.md) ·
[Sviluppo e modelli di segnalazione](CONTRIBUTING.md) ·
[Architettura](ARCHITECTURE.md) · [Guida al rilascio](RELEASING.md) ·
[Changelog](../CHANGELOG.md)

## Ringraziamenti

Un grande grazie a **ScooterHacking** per il reverse engineering, la
[wiki](https://wiki.scooterhacking.org/doku.php?id=nbdocs) e il dettagliato
[Ninebot ES Scooter Protocol PDF](https://wiki.scooterhacking.org/lib/exe/fetch.php?media=ninebot_es_scooter_protocol_918.pdf)
(trascritto in [NINEBOT_ES_PROTOCOL.md](NINEBOT_ES_PROTOCOL.md)). Questa documentazione è la fonte
di protocollo più importante del progetto. I monopattini Xiaomi più recenti funzionano grazie a
[adrisg](https://github.com/adrisg/ha-scooter),
[mehesbalazs](https://github.com/mehesbalazs/xiaomi-scooter-4-pro-2),
[wajo666](https://github.com/wajo666/homeassistant-xiaomi-scooter-elite),
[KuziaMother](https://github.com/KuziaMother/SCOOTER_5_PRO),
[desperado0044](https://github.com/desperado0044/xiaomi-scooter-link) e
[Gadgetbridge](https://gadgetbridge.org/gadgets/scooters/xiaomi/), che hanno pubblicato ciò che
hanno scoperto sui propri monopattini. L'origine del codice e le licenze di terzi che si applicano
sono elencate nelle [note di provenienza](THIRD_PARTY.md).

## Dì grazie ☕

Passo molto del mio tempo libero a costruire questi progetti perché mi piace davvero
trasformare nuove idee per Home Assistant in qualcosa di utile e condividerle con la comunità.
Molti dei gadget per la casa intelligente che compro prima o poi finiscono qui – possibilmente
locali e senza cloud! Per quanto mi diverta, dietro ogni progetto c'è comunque molto tempo e
lavoro.

Se uno dei miei progetti ti piace o ti rende la vita di tutti i giorni un po' più facile, una
stella su GitHub ⭐, un riscontro o una bevanda calda per la mia prossima notte insonne
significherebbero molto per me. Ogni sostegno mi motiva a realizzare altre idee!

[![PayPal](https://img.shields.io/static/v1?label=Support&message=PayPal&color=0070BA&logo=paypal&logoColor=white&style=for-the-badge)](https://paypal.me/seb5594) [![Buy me a beer](https://raw.githubusercontent.com/seb5594/Home-Assistant-Apps/473dc258f963096745aac327df54950eb9b59066/.github/assets/support-beer.svg)](https://buymeacoffee.com/seb5594)

## Licenza

Il progetto è pubblicato con la [Licenza MIT](../LICENSE). I diritti di terzi sul materiale
incorporato restano validi; vedi la [decisione sulla licenza](LICENSING.md) e le
[note di provenienza](THIRD_PARTY.md).
