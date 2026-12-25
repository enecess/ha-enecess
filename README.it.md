# Integrazione enecess per Home Assistant

[English](README.md) • [Deutsch](README.de.md) • [Français](README.fr.md) • [Polski](README.pl.md) • [中文](README.zh-CN.md)

Questa integrazione personalizzata per Home Assistant (HA) supporta i prodotti **enecess**.

> **Versione richiesta di Home Assistant: 2025.12.5 o successiva.**

## Dispositivi supportati

- **ecoMain**: connessione locale Modbus TCP (rilevamento automatico o configurazione manuale) e cloud enecess.
- **ecoSolarMonitor** funziona solo in locale. Aggiungilo dall’elenco dei dispositivi secondari del relativo ecoMain. L’esempio di [potenza ottimizzabile](#solar-power) confronta la potenza stimata, quella di riferimento e quella effettiva.
- **ecoPlug**: solo cloud enecess. Puoi selezionare più prese dello stesso account e modificare la scelta in **Configura**.

Funzioni locali di ecoMain per versione firmware:

- **136–138**: potenza attiva ed energia attiva diretta/inversa.
- **139 o successivo**: nove tipi di misurazione aggiuntivi e impostazione delle fasi in **Configurazione canali**.
- **140 o successivo**: scelta del trasformatore di corrente per canale e supporto per ecoSolarMonitor e le relative impostazioni FV.

Il firmware precedente alla versione 136 non supporta connessioni locali: aggiornalo con gli strumenti ufficiali. Se ecoSub o ecoSolarMonitor è offline, i suoi sensori diventano non disponibili; gli altri dispositivi continuano ad aggiornarsi e le scelte restano salvate. Ricarica l’integrazione dopo un aggiornamento firmware.

---

## Installazione

**Home Assistant 2026.11 o successivo:** Cerca **enecess** in **Settings → Marketplace → Browse**, seleziona **Install** e riavvia se richiesto ([guida ufficiale](https://www.home-assistant.io/integrations/marketplace/)).

> ![Home Assistant Marketplace: enecess under Available on the Browse tab](docs/images/ha-marketplace-search.jpg)

**Home Assistant 2026.10 o precedente:** L’integrazione è inclusa nel **catalogo predefinito di HACS**. Cerca direttamente **enecess** in HACS per installarla.

1. Installa HACS seguendo la [guida ufficiale](https://hacs.xyz/docs/use/).
2. Apri **HACS** in Home Assistant e cerca **enecess**.
3. Apri i dettagli dell’integrazione e seleziona **Scarica**.
4. Riavvia Home Assistant da **Impostazioni → Sistema → Riavvia**.

> **Trovare enecess in HACS**
>
> ![HACS: Search for the enecess integration](docs/images/hacs-integration-download-1.png)

> **Riavviare Home Assistant**
>
> ![Home Assistant: Restart Home Assistant in the System menu](docs/images/ha-restart.jpg)

## Aggiunta dell’integrazione in Home Assistant

Scegli un’opzione in **Azione** o **Azione successiva** e invia il modulo. Nei menu di ecoMain conferma **Fine** per applicare le modifiche.

Puoi iniziare la configurazione ecoMain in due modi:

### Metodo 1: dai dispositivi rilevati (zeroconf / mDNS)

L’integrazione supporta il rilevamento **zeroconf (mDNS)**. Con ecoMain acceso e sulla stessa rete di Home Assistant:

1. Apri **Impostazioni → Dispositivi e servizi**.
2. Cerca la scheda **enecess / ecoMain** tra i dispositivi rilevati.
3. Seleziona **Aggiungi** sulla scheda.
4. Verifica il numero di serie e l’indirizzo IP rilevati, poi invia il modulo.
5. Prosegui con i [passaggi da 3 a 5 della configurazione locale](#local-setup).

> ![Home Assistant: Open Devices & services](docs/images/ha-add-integration-1.jpg)

---

> ![Home Assistant: Discovered ecoMain card with Add](docs/images/ecomain-solar-discovered.jpg)

---

> ![ecoMain: Confirm the serial number and IP address from the Discovered card](docs/images/ecomain-solar-local-confirm.jpg)

### Metodo 2: da “Aggiungi integrazione”

1. Apri **Impostazioni → Dispositivi e servizi → Aggiungi integrazione**.
2. Cerca **enecess**. Se Home Assistant elenca i dispositivi rilevati, scegli **Set up another instance of enecess** per selezionare il tipo di dispositivo.
3. Scegli il tipo di dispositivo:
   - **ecoMain**: poi **Rilevamento automatico (locale)**, **Configurazione manuale (locale)** o **Accesso all’account (cloud)**.
   - **ecoPlug**: accesso diretto all’account cloud.

> ![Home Assistant: Search for enecess in Add Integration](docs/images/ha-add-integration-2.jpg)

---

> ![Home Assistant: Set up another instance of enecess](docs/images/ha-add-integration-3.jpg)

---

> ![enecess: Add Device with ecoMain selected](docs/images/select-device-type.jpg)

---

> ![ecoMain: Choose the local or cloud Add Method](docs/images/select-add-method.jpg)

---

## Configurazione di ecoMain

ecoMain offre **Rilevamento automatico (locale)**, **Configurazione manuale (locale)** e **Accesso all’account (cloud)**. Il rilevamento automatico può partire anche dalla scheda di un ecoMain rilevato.

<a id="local-setup"></a>

### A) Rilevamento automatico (locale)

Per ecoMain e Home Assistant sulla stessa LAN, con rilevamento mDNS consentito:

1. Inizia da **Aggiungi integrazione → enecess → ecoMain → Rilevamento automatico (locale)**, oppure **Aggiungi** sulla scheda ecoMain rilevata.
2. Se compare un elenco, scegli ecoMain in base al numero di serie e all’indirizzo, poi conferma **Avanti**. Verifica i dati in **Conferma dispositivo** e invia il modulo.
3. In **Configura dispositivo**, scegli gli ecoSub o **ecoSolarMonitor** online che vuoi aggiungere. In **Intervallo di polling Modbus** scegli **1, 5, 10, 30 o 60 secondi** (valore predefinito **5 secondi**), poi seleziona **Avanti**. Puoi impostare l’intervallo anche senza dispositivi secondari online.
4. In **Tipi di misurazione**, scegli almeno una misurazione in totale tra i gruppi **ecoSolarMonitor** (se selezionato) ed **ecoMain / ecoSub**, poi seleziona **Salva**.
5. Configura eventuali **Entità aggiuntive**, per esempio per invertire il segno della potenza attiva, ricavarne il valore assoluto o calcolare somme e medie. Infine scegli **Fine**.

Se l’elenco è vuoto, conferma **Riprova** per ripetere la ricerca. Verifica che i dispositivi condividano la stessa sottorete o VLAN e che il router consenta multicast e mDNS. Puoi anche usare **Configurazione manuale (locale)**.

> ![ecoMain: Automatic Discovery with a discovered device selected](docs/images/ecomain-select-discovered.jpg)

---

> ![ecoMain: Confirm the serial number and address after discovery or manual entry](docs/images/ecomain-local-confirm.jpg)

---

> ![Initial setup with ecoSub 1 and ecoSolarMonitor selected and a five-second polling interval](docs/images/ecomain-device-setup.jpg)

---

> ![ecoMain: Measurement Types with five ecoSolarMonitor measurement types selected by default](docs/images/ecomain-solar-measurements.jpg)

---

> ![ecoMain: Measurement Types with nine optional ecoSolarMonitor measurement types and a separate meter group](docs/images/ecomain-solar-measurements-daily.jpg)

---

> ![ecoMain: Extra Entities with Finish selected](docs/images/ecomain-solar-finish.jpg)

---

> ![Home Assistant: Name and assign ecoMain, ecoSub and ecoSolarMonitor to areas](docs/images/ecomain-solar-assign.jpg)

### B) Configurazione manuale (locale)

Se il rilevamento automatico fallisce, recupera **IP / nome host** di ecoMain dal router o dalle impostazioni del dispositivo e il numero di serie dall’etichetta.

1. Scegli **ecoMain → Configurazione manuale (locale)**.
2. Inserisci **Numero di serie del dispositivo principale** e **Indirizzo (IP o nome host)**, poi conferma i dati.
3. Segui i [passaggi da 3 a 5 della configurazione locale](#local-setup) per scegliere dispositivi, intervallo di polling, misurazioni ed eventuali entità aggiuntive.

Home Assistant deve raggiungere l’indirizzo attraverso rete e firewall. Modbus TCP usa la porta **502**, senza doverla inserire nell’interfaccia. In caso di errore controlla indirizzo, cavo e autorizzazioni di rete.

> ![ecoMain: Select Manual Setup (Local)](docs/images/ecomain-manual-input-1.jpg)

---

> ![ecoMain: Manual Setup with serial number and address fields](docs/images/ecomain-manual-input-2.jpg)

### C) Accesso all’account (cloud)

Per leggere ecoMain tramite il **cloud enecess**, associalo prima al tuo account nell’**app ufficiale enecess (Android / iOS)**. Usa nome utente e password dell’app; l’integrazione non crea un account.

1. Scegli **ecoMain → Accesso all’account (cloud)** e inserisci **Nome utente** e **Password** dell’app.
2. Scegli il dispositivo dall’elenco **Dispositivo principale ecoMain**. In **Conferma dispositivo**, verifica il numero di serie, seleziona gli eventuali ecoSub da aggiungere e conferma **Avanti**.
3. In **Tipi di misurazione** scegli almeno una misurazione, poi seleziona **Salva**. Configura le eventuali **Entità aggiuntive** e conferma **Fine**.

I dati cloud si aggiornano circa ogni **60 secondi**. L’intervallo di polling Modbus locale predefinito è di **5 secondi**.

> ![ecoMain: Select Account Login (Cloud)](docs/images/ecomain-cloud-login-1.jpg)

---

> ![ecoMain: Account Login with username and password fields](docs/images/ecomain-cloud-login-2.jpg)

---

> ![ecoMain: Select a device from the ecoMain Master dropdown](docs/images/ecomain-cloud-master-select.jpg)

---

> ![ecoMain: Confirm Device with cloud ecoSub selection](docs/images/ecomain-cloud-slaves-select.jpg)

---

> ![ecoMain: Measurement Types with cloud active energy and power selected](docs/images/ecomain-measurement-types-cloud.jpg)

---

> ![ecoMain: Extra Entities with Finish selected](docs/images/ecomain-solar-finish.jpg)

---

> ![Home Assistant: Name and assign cloud ecoMain and ecoSub to areas](docs/images/ecomain-cloud-accomplish.jpg)

---

## Configurazione cloud ed entità ecoPlug

ecoPlug supporta **solo il cloud enecess**, senza configurazione locale o entità aggiuntive.

1. Apri **Impostazioni → Dispositivi e servizi → Aggiungi integrazione** e scegli **enecess**. Se Home Assistant mostra i dispositivi rilevati, scegli **Set up another instance of enecess**.
2. In **Tipo di dispositivo** seleziona **ecoPlug** e invia il modulo.
3. Inserisci nome utente e password dell’app enecess. Lascia selezionato **Avanti** e invia il modulo.
4. In **Seleziona le prese da aggiungere** spunta almeno una presa. Ogni voce mostra il numero di serie e il nome, se impostato.
5. Seleziona **Salva** e invia il modulo. Home Assistant crea per l’account un’unica voce ecoPlug con tutte le prese selezionate.
6. Per cambiare la selezione, apri **Impostazioni → Dispositivi e servizi → enecess** e scegli **Configura** accanto alla voce ecoPlug. In **Modifica ecoPlug → Seleziona le prese da mantenere** lascia selezionata almeno una presa. Scegli **Salva** e invia il modulo. Le prese deselezionate verranno rimosse dall’integrazione.

> ![enecess: Add Device with ecoPlug selected](docs/images/ecoplug-select-device-type.jpg)

---

> ![ecoPlug: Account Login with username and password fields](docs/images/ecoplug-cloud-login.jpg)

---

> ![Desk lamp checked under Select Plugs to Add with Save selected](docs/images/ecoplug-select.jpg)

---

> ![Home Assistant: Name and assign ecoPlug to an area](docs/images/ecoplug-complete.jpg)

---

> ![ecoPlug: Open configuration from the integration entry](docs/images/ecoplug-options.jpg)

---

> ![Adjust ecoPlug with Desk lamp checked under Select Plugs to Keep](docs/images/ecoplug-selection-options.jpg)

Ogni presa selezionata offre:

- Un **interruttore** per accenderla e spegnerla tramite cloud.
- `power_rt`: potenza attiva in **W**.
- `energy_total`: energia attiva cumulativa in **kWh**.

Aggiornamento circa ogni **60 secondi**. Dopo un comando riuscito lo stato richiesto appare subito; gli aggiornamenti cloud successivi determinano lo stato corrente.

> ![Desk lamp switched on with energy_total at 1.400 kWh and power_rt at 15.000 W](docs/images/ecoplug-entities.jpg)

---

## Configurazione e opzioni

### Modifica di una voce esistente

Apri **Impostazioni → Dispositivi e servizi → enecess** e fai clic sull’ingranaggio **Configura** accanto alla voce.

> ![Home Assistant: Configure gear next to the local ecoMain entry](docs/images/ecomain-integration-entry.jpg)

- Per ecoMain puoi modificare gli ecoSub selezionati, i tipi di misurazione e le entità aggiuntive. In locale, a seconda del firmware, puoi anche modificare le impostazioni di installazione e aggiungere ecoSolarMonitor.
- Per una voce ecoMain locale, in **Configura dispositivo → Intervallo di polling Modbus** scegli **1, 5, 10, 30 o 60 secondi**. Il campo mostra l’intervallo salvato o **5 secondi** se non è stato salvato alcun valore. In **Azione successiva** scegli **Fine** per applicare la modifica.
- ecoPlug: modifica le prese selezionate.
- Aggiungi una nuova voce per cambiare tipo di dispositivo, usare un altro ecoMain o passare dalla connessione locale al cloud o viceversa.

Per aggiungere o modificare i tipi di misurazione ecoSolarMonitor di una voce locale esistente:

1. In **Configura dispositivo → Seleziona i dispositivi secondari da aggiungere**, scegli **ecoSolarMonitor** e gli ecoSub desiderati, poi **Tipi di misurazione**.
2. Seleziona almeno una misurazione in totale tra **ecoSolarMonitor** ed **ecoMain / ecoSub**. Puoi lasciare vuoto uno dei due gruppi. Scegli **Salva** e invia il modulo.
3. Apri se necessario **Configurazione canali** o **Configurazione ecoSolarMonitor**. Torna al menu e scegli **Fine**.

> ![Modbus polling interval options in seconds](docs/images/ecomain-polling-interval.jpg)

### Tipi di misurazione

Scegli i tipi di misurazione dopo aver aggiunto i dispositivi. Per modificarli, fai clic su **Configura**, scegli **Tipi di misurazione** in **Azione successiva** e invia il modulo.

- Puoi scegliere le misurazioni di **ecoSolarMonitor** ed **ecoMain / ecoSub** separatamente. Se hai selezionato almeno una misurazione di ecoSolarMonitor, puoi lasciare vuoto il gruppo ecoMain / ecoSub.
- Seleziona **Salva** e invia il modulo. Se necessario, prosegui con le altre impostazioni. Quando hai finito, scegli **Fine** e conferma.
- Prima di deselezionare un dispositivo o una misura, modifica le formule che lo usano e rimuovi le altre entità aggiuntive che ne dipendono.
- Prima di deselezionare ecoSolarMonitor o una delle due misurazioni di potenza, imposta la [potenza ottimizzabile](#solar-power) su **Disattivato** e salva. Se hai selezionato solo misure solari, abilita e salva almeno una misurazione **ecoMain / ecoSub** prima di deselezionare ecoSolarMonitor.
- In questa pagina l’avviso di aggiornamento del firmware compare solo per gli ecoMain locali con versione inferiore alla 139.

I tipi di misurazione locali per ecoMain / ecoSub sono elencati di seguito. Per i tipi di misurazione ecoSolarMonitor, vedi [ecoSolarMonitor](#solar-entities).

| Tipo di misurazione | Significato | Selezione iniziale |
| --- | --- | --- |
| Energia Attiva Diretta | Energia attiva cumulativa nel verso della freccia del CT (Wh) | Sì |
| Energia Attiva Inversa | Energia attiva cumulativa nel verso opposto alla freccia del CT (Wh) | Sì |
| Energia Reattiva Diretta | Energia reattiva diretta cumulativa (varh) | No |
| Energia Reattiva Inversa | Energia reattiva inversa cumulativa (varh) | No |
| Energia Apparente | Energia apparente (VAh) | No |
| Potenza Attiva | Potenza attiva istantanea (W) | Sì |
| Potenza Reattiva | Potenza reattiva (var) | No |
| Potenza Apparente | Potenza apparente (VA) | No |
| Tensione | Tensione (V) | No |
| Corrente | Corrente (A) | No |
| Fattore Di Potenza | Rapporto tra potenza attiva e apparente, senza unità | No |
| Frequenza | Frequenza di rete (Hz), solo ecoMain | No |

Le tabelle delle entità indicano fasi, totali e canali disponibili. Per ecoMain il cloud offre solo **Potenza Attiva** ed **Energia Attiva (Cumulativa E Incremento Al Minuto)**, entrambe selezionate inizialmente. ecoPlug ha entità fisse per l’interruttore, la potenza attiva e l’energia attiva cumulativa.

<a id="solar-power"></a>

### Potenza ottimizzabile di ecoSolarMonitor

La potenza ottimizzabile indica di quanti watt la potenza effettiva è inferiore al valore di confronto. L’impostazione predefinita è **Disattivato**. La funzione richiede un ecoMain locale con firmware **140 o successivo** e **ecoSolarMonitor** selezionato.

La **potenza di riferimento** è la stima attuale corretta in base allo storico della produzione. Indica la potenza che l’impianto può normalmente produrre nelle condizioni attuali.

| Metodo di calcolo | Potenza ottimizzabile | Calibrazione |
| --- | --- | --- |
| **Calcolo diretto** | Potenza stimata − potenza effettiva | Non richiede calibrazione né storico. |
| **Calibrazione automatica** | Potenza di riferimento − potenza effettiva | Home Assistant tenta la calibrazione all’attivazione o al ricaricamento dell’integrazione e ogni giorno alle **00:10** ora locale. A parità di impostazioni dello storico, il risultato scade solo dopo sette giorni senza una calibrazione riuscita. |
| **Calibrazione manuale** | Potenza di riferimento − potenza effettiva | Il risultato accettato non si aggiorna automaticamente e non scade. La potenza di riferimento continua a seguire la stima in tempo reale. |

Tutti e tre i metodi considerano pari a **0 W** la potenza effettiva negativa. Quando la potenza effettiva raggiunge o supera il valore di confronto, la potenza ottimizzabile è **0 W**.

Alle 13:00 la potenza effettiva è di 4.200 W. Con la stima di 6.000 W il calcolo diretto dà **1.800 W**. Con una potenza di riferimento di 5.400 W la curva verde termina a **1.200 W**. Il picco intorno alle 10:00 indica un breve calo della produzione effettiva.

> ![Dashboard comparing estimated, baseline, actual and optimizable power in watts](docs/images/ecomain-solar-power-comparison.jpg)

#### Configurazione del calcolo

1. Dopo aver aggiunto ecoMain in locale, apri **Configura** accanto alla voce. In **Tipi di misurazione** seleziona **Potenza Stimata** e **Potenza Effettiva** per ecoSolarMonitor, poi salva.
2. In **Azione successiva** scegli **Potenza ottimizzabile di ecoSolarMonitor** e invia il modulo. In **Metodo di calcolo** seleziona uno dei tre metodi descritti sopra.

> ![ecoSolarMonitor Optimizable Power selected under Next Action](docs/images/ecomain-configuration-actions.jpg)

---

> ![Direct Calculation selected with Current status still Off and history settings visible](docs/images/ecomain-solar-direct.jpg)

---

> ![Automatic Calibration selected while Current status still shows Off](docs/images/ecomain-solar-calibration.jpg)

Se hai appena attivato le letture di potenza, completa la configurazione per consentire a Home Assistant di registrarle. Una nuova calibrazione richiede in genere almeno tre giorni di dati di produzione validi. Nel frattempo puoi usare **Calcolo diretto**.

In **Periodo dello storico** scegli il limite di sistema o un periodo più breve tra **3, 7 o 14 giorni**. La calibrazione usa i valori di potenza stimata ed effettiva dello stesso intervallo di cinque minuti, precedenti alle 00:00 di oggi nel fuso orario di Home Assistant.

Imposta **Inizio** per escludere i dati precedenti. **Cancella l’inizio al salvataggio** rimuove il limite. Se cambi il periodo o l’ora di inizio, il risultato automatico viene cancellato e la calibrazione riparte. In modalità manuale, le modifiche valgono per la prossima calibrazione.

> ![History Period with 3 days, 7 days and the 10-day system maximum](docs/images/ecomain-solar-history-period.jpg)

#### Salva le impostazioni o visualizza l’anteprima della calibrazione manuale

- Seleziona **Salva** e invia il modulo. Quando passi a **Calibrazione manuale**, mantieni il risultato automatico se è ancora valido. Altrimenti recuperi l’ultimo risultato manuale, se disponibile. Non serve lo storico per conservare un risultato.
- Per l’anteprima seleziona **Calibrazione manuale**, scegli **Esegui calibrazione** in **Azione** e invia il modulo. Puoi farlo senza salvare prima. Nell’esempio è selezionato il limite di sistema di **10 giorni**.

> ![Manual Calibration with a 10-day history period and Run Calibration selected](docs/images/ecomain-solar-calibration-save.jpg)

In assenza di un risultato precedente, l’anteprima mostra solo i nuovi valori. L’anteprima seguente si riferisce a un’altra calibrazione su **7 giorni**. L’**Errore tipico** è la mediana delle differenze assolute tra potenza di riferimento ed effettiva. Sugli stessi **6 giorni validi** è di **60 W** per la calibrazione attuale e **12 W** per quella nuova. Se la potenza di riferimento cala molto, verifica eventuali ombreggiamenti o limitazioni di potenza.

> ![Calibration Result with baseline changes of −120 W, −60 W and +60 W and Use This Result selected](docs/images/ecomain-solar-calibration-result.jpg)

Scegli **Usa questo risultato** per accettare il risultato o **Indietro** per modificare i dati, poi invia il modulo. Se un nuovo tentativo fallisce, la scelta precedente rimane valida.

Dopo **Salva** o **Usa questo risultato**, si riapre **Configura dispositivo** con **Fine** già selezionato. Invia il modulo per applicare le modifiche. **Annulla** lascia invariata la calibrazione attiva.

> ![Finish selected in Setup Device](docs/images/ecomain-settings-finish.jpg)

#### Controlla le letture

Riapri le impostazioni per verificare il metodo attivo. La calibrazione automatica qui sotto usa **8 giorni validi su 10**. L’errore tipico di **24 W** si riferisce a un periodo diverso da quello dell’anteprima manuale di 7 giorni.

Se modifichi i parametri fotovoltaici o i canali dell’inverter nell’integrazione, **Inizio** viene impostato al momento della modifica. La calibrazione automatica riparte con i nuovi dati. In modalità manuale il risultato resta attivo e un avviso consiglia di ripetere la calibrazione.

> ![Automatic Calibration with 8 valid days out of 10, a 5,400 W baseline at 6,000 W estimated and 24 W typical error](docs/images/ecomain-solar-calibration-status.jpg)

Nella pagina del dispositivo **ecoSolarMonitor**, **Calcolo diretto** aggiunge solo la potenza ottimizzabile. Con **Calibrazione automatica** o **Calibrazione manuale** vedi anche la potenza di riferimento.

> ![All 14 device readings plus 5,400 W baseline power and 1,200 W optimizable power](docs/images/ecomain-solar-baseline-entities.jpg)

Se manca la potenza stimata o quella effettiva, i sensori calcolati sono **non disponibili**. Per la calibrazione automatica o manuale serve anche un risultato valido. Se vedi **In attesa della calibrazione manuale**, esegui la calibrazione e accetta il risultato.

### Trasformazione della potenza attiva e rimozione di entità aggiuntive

In **Azione successiva** scegli **Aggiungi entità di potenza attiva (segno invertito o valore assoluto)**. Inserisci un nome, scegli **Inverti** o **Valore assoluto**, seleziona l’origine dal menu a discesa e salva.

> ![ecoMain: Absolute Value with main_l1_power_rt selected in the source dropdown](docs/images/ecomain-transform-source.jpg)

Per eliminare un’entità, scegli **Rimuovi entità aggiuntiva**, seleziona l’entità e invia il modulo con **Avanti**. **Indietro** o **Annulla** cancella la selezione in sospeso. Scegli **Fine** nel menu per applicare le modifiche.

> ![Remove Extra Entity dropdown listing L1 power magnitude](docs/images/ecomain-remove-entity.jpg)

### Entità formula personalizzate

I sensori creati con formule appaiono sotto **ecoMain**. Come sorgenti puoi usare le misurazioni abilitate. Sono escluse la potenza di riferimento, la potenza ottimizzabile e le entità aggiuntive. La funzione integrata di [potenza ottimizzabile](#solar-power) non richiede formule.

1. Abilita i tipi di misurazione necessari in **Tipi di misurazione**, poi scegli **Aggiungi entità formula**.
2. In **Impostazioni dell’entità formula**, inserisci un nome e scegli **Tipo di risultato / unità**. Le opzioni dipendono dalle misurazioni abilitate.
3. In **Seleziona le entità sorgente**, scegli almeno una sorgente. Le sorgenti sono raggruppate per misurazione e puoi combinarle tra gruppi.
4. Inserisci l’**Espressione** usando le variabili mostrate (`a`, `b` ecc.). Verifica l’unità, scegli **Salva** e invia il modulo. Nel menu seleziona **Fine** e conferma.

Per ecoSolarMonitor, in **Potenza Attiva (W)** puoi usare la potenza stimata e quella effettiva come sorgenti della formula. **Energia Attiva (Cumulativa, Wh)** comprende l’energia cumulativa e i totali di ieri e di oggi, ad esempio `solar_today_actual_energy (Wh)`. Irradianza, temperatura del modulo, inclinazione e rapporto di prestazione hanno gruppi dedicati.

Dopo aver selezionato le sorgenti, verifica a quali entità corrispondono le variabili e reinserisci l’espressione, anche durante la modifica. Per risultati senza unità scegli **Numero (Senza Unità)**.

> ![ecoMain: Extra Entities with Add Formula Entity selected](docs/images/ecomain-formula-add.jpg)

---

> ![Formula Entity Settings with Solar power difference and Active Power (W)](docs/images/ecomain-formula-setup.jpg)

---

> ![ecoMain: Select Source Entities with estimated and actual ecoSolarMonitor power in W](docs/images/ecomain-solar-formula-sources.jpg)

---

> ![ecoMain: Custom formula max(a-b,0) with estimated power as a and actual power as b](docs/images/ecomain-formula-expression.jpg)

| Formula | Risultato per due misure di potenza attiva |
| --- | --- |
| `max(a-b,0)` | a meno b, portato a 0 se negativo |
| `(a+b)/2` | Potenza attiva media di a e b |

- Supporta `+`, `-`, `*`, `/`, parentesi, `abs`, `min`, `max` e `round`.
- Usa **Modifica entità formula** per cambiare nome, sorgenti o formula. Crea una nuova entità per cambiare tipo o unità del risultato.
- Prima di disattivare una misurazione, cambia le sorgenti della formula o elimina la formula con **Rimuovi entità aggiuntiva**.
- Dati mancanti o errori di calcolo rendono il risultato non disponibile.

### Impostazioni di installazione (firmware locale 139 o successivo)

Fai clic su **Configura** accanto alla voce ecoMain locale. Le impostazioni di installazione sono elencate in **Azione successiva** nella pagina **Configura dispositivo**.

#### Configurazione canali

1. Scegli **Configurazione canali** e invia il modulo. In **Dispositivo** scegli ecoMain o un ecoSub selezionato e online. Lascia selezionato **Avanti** e conferma.
2. Espandi da **Canale 1** a **Canale 10** e imposta la **Fase** (**L1, L2 o L3**). Dal firmware 140 compare anche **Trasformatore di corrente** (**30 A** o **100 A**).
3. Scegli **Salva**, poi **Fine** al ritorno nel menu.

> ![Meter selection for Channel Configuration](docs/images/ecomain-channel-device.jpg)

---

> ![ecoMain Channel 1 set to phase L1 with a 100 A current transformer](docs/images/ecomain-channel-configuration.jpg)

#### Configurazione ecoSolarMonitor

Con il firmware **140 o successivo** e **ecoSolarMonitor** selezionato, scegli **Configurazione ecoSolarMonitor** e invia il modulo.

1. Inserisci **Potenza massima totale in STC** in **W**, come numero intero.
2. Inserisci il **Coefficiente di temperatura di Pmax** indicato nella scheda tecnica del modulo in **%/°C**, con al massimo tre decimali.
3. Per **ecoMain** e ogni **ecoSub** visualizzato, seleziona solo i canali che misurano l’uscita dell’inverter, da **Canale 1** a **Canale 10**.
4. Un elenco vuoto cancella la selezione dei canali per quel contatore. I contatori non elencati mantengono le impostazioni.
5. Scegli **Salva**, poi **Fine** al ritorno nel menu.

> ![ecoSolarMonitor set to 10,000 W and −0.35 %/°C with ecoMain channels 1–3 selected](docs/images/ecomain-solar-configuration.jpg)

> **Le impostazioni dei canali e dell’impianto fotovoltaico hanno effetto immediato al salvataggio. Indietro e Annulla non ripristinano i valori precedenti.**

## Nomi delle voci dell’integrazione

Home Assistant usa i seguenti nomi predefiniti per le voci enecess.

- **Locale:** `ecoMain <serial> (Local)`
- **Cloud:** `ecoMain <serial> (Cloud)`
- **ecoPlug** — `ecoPlug (<nome utente>)`

Per esempio: `ecoMain 12345678 (Local)` o `ecoMain 12345678 (Cloud)`.

---

## Nomi e significato delle entità

Per le automazioni copia l’ID completo dalla pagina dell’entità in Home Assistant. Per i sensori inizia con `sensor.`, per gli interruttori ecoPlug con `switch.`. Le entità aggiuntive usano il nome specificato durante la configurazione e possono essere rinominate.

### Punti di misura e nomi

I nomi ecoMain / ecoSub combinano un prefisso del punto di misura con un suffisso della misurazione:

| Punto di misura | Prefisso del nome | Disponibilità |
| --- | --- | --- |
| Fasi ecoMain | `main_l1`, `main_l2`, `main_l3` | Solo locale |
| Totale trifase ecoMain | `main_all` | Alcune misure locali e cloud |
| Canali ecoMain | `main_ch1` … `main_ch10` | Locale e cloud |
| Canali ecoSub selezionati | `sub1_ch1` … `sub3_ch10` | Dieci per ecoSub selezionato |

ecoSub non ha entità separate L1/L2/L3, totale trifase o frequenza. “Canali” indica sotto i dieci canali ecoMain e i dieci di ciascun ecoSub selezionato.

### Catalogo completo delle misurazioni locali (Modbus)

Il firmware **136–138** supporta la potenza attiva e l’energia attiva diretta e inversa. Queste tre misure sono selezionate per impostazione predefinita. Dal firmware **139** puoi abilitare tutte e dodici le misure in **Tipi di misurazione**.

| Tipo di misurazione | Suffisso / nome completo HA | Unità | Fasi ecoMain | Totale ecoMain | Canali | Selezione iniziale |
| --- | --- | --- | --- | --- | --- | --- |
| Potenza Attiva | `power_rt` | W | ✓ | ✓ | ✓ | Sì |
| Energia Attiva Diretta | `energy_fwd_total` | Wh | ✓ | ✓ | ✓ | Sì |
| Energia Attiva Inversa | `energy_rev_total` | Wh | ✓ | ✓ | ✓ | Sì |
| Energia Reattiva Diretta | `reactive_energy_fwd_total` | varh | ✓ | ✓ | ✓ | No |
| Energia Reattiva Inversa | `reactive_energy_rev_total` | varh | ✓ | ✓ | ✓ | No |
| Energia Apparente | `apparent_energy_total` | VAh | ✓ | ✓ | ✓ | No |
| Potenza Apparente | `apparent_power_rt` | VA | ✓ | ✓ | ✓ | No |
| Potenza Reattiva | `reactive_power_rt` | var | ✓ | ✓ | ✓ | No |
| Tensione | `voltage_rt` | V | ✓ | — | ✓ | No |
| Corrente | `current_rt` | A | ✓ | — | ✓ | No |
| Fattore Di Potenza | `power_factor_rt` | Senza unità | ✓ | — | ✓ | No |
| Frequenza | `main_frequency_rt` (nome completo) | Hz | — | — | — | No; un solo sensore ecoMain |

Le unità sono native; HA può convertirle per la visualizzazione secondo le tue impostazioni.

Esempi: `main_l1_power_rt` è la potenza attiva ecoMain su L1, `main_all_reactive_power_rt` la sua potenza reattiva trifase totale, `main_ch1_voltage_rt` la tensione del canale 1 ecoMain e `sub1_ch1_reactive_energy_fwd_total` l’energia reattiva diretta cumulativa del canale 1 di ecoSub 1.

#### Verso del trasformatore di corrente (CT)

La freccia CT indica il verso diretto. `energy_fwd_total` conta l’energia attiva diretta, `energy_rev_total` quella inversa; anche l’energia reattiva distingue i due versi. `_rt` indica un valore istantaneo, `_total` un valore cumulativo.

<a id="solar-entities"></a>

### ecoSolarMonitor

ecoSolarMonitor appartiene all’ecoMain corrente e offre quattordici tipi di misurazione. I primi cinque sono selezionati inizialmente; abilita quelli di ieri/oggi e gli altri secondo necessità.

| Tipo di misurazione | Nome dell’entità HA | Unità | Selezione iniziale |
| --- | --- | --- | --- |
| Irradianza | `solar_irradiance` | W/m² | Sì |
| Angolo Di Inclinazione | `solar_tilt_angle` | ° | Sì |
| Temperatura Del Modulo | `solar_module_temperature` | °C | Sì |
| Potenza Effettiva | `solar_actual_power` | W | Sì |
| Potenza Stimata | `solar_estimated_power` | W | Sì |
| Rapporto Di Prestazione | `solar_performance_ratio` | % | No |
| Energia Effettiva Cumulativa | `solar_actual_energy` | Wh | No |
| Energia Stimata Cumulativa | `solar_estimated_energy` | Wh | No |
| Rapporto Di Prestazione Di Ieri | `solar_yesterday_performance_ratio` | % | No |
| Energia Stimata Di Ieri | `solar_yesterday_estimated_energy` | Wh | No |
| Energia Effettiva Di Ieri | `solar_yesterday_actual_energy` | Wh | No |
| Rapporto Di Prestazione Di Oggi | `solar_today_performance_ratio` | % | No |
| Energia Stimata Di Oggi | `solar_today_estimated_energy` | Wh | No |
| Energia Effettiva Di Oggi | `solar_today_actual_energy` | Wh | No |

L’energia di oggi ricomincia ad accumularsi ogni giorno. Energia e rapporto di prestazione di ieri mostrano i dati del giorno precedente.

> ![ecoSolarMonitor: All fourteen enabled readings with names and units](docs/images/ecomain-solar-entities-all.jpg)

Tutti e tre i [metodi di calcolo](#solar-power) aggiungono `solar_optimizable_power` (W) alle 14 misurazioni. **Calibrazione automatica** e **Calibrazione manuale** usano lo stesso sensore di potenza di riferimento `solar_baseline_power` (W).

### Catalogo completo delle misurazioni cloud

**Potenza Attiva** ed **Energia Attiva (Cumulativa E Incremento Al Minuto)** sono selezionate inizialmente. Si applicano al totale ecoMain e ai canali dei dispositivi selezionati, senza letture per fase.

| Tipo di misurazione | Significato | Suffisso del nome HA | Unità |
| --- | --- | --- | --- |
| Potenza Attiva | Potenza attiva media di un minuto | `power_avg_1m` | W |
| Energia Attiva (Cumulativa E Incremento Al Minuto) | Incremento di energia attiva di un minuto | `energy_total_1m` | Wh |
| Energia Attiva (Cumulativa E Incremento Al Minuto) | Stima dell’energia attiva cumulativa | `energy_accumulated` | Wh |

I totali ecoMain sono per esempio `main_all_power_avg_1m`, `main_all_energy_total_1m` e `main_all_energy_accumulated`. Per i canali sostituisci il prefisso con `main_ch1` o `sub1_ch1`.

Nella dashboard Energia scegli l’entità cumulativa `energy_accumulated`, anziché l’incremento al minuto `energy_total_1m`. Il cumulativo cloud è una stima: disconnessioni o riavvii possono causare imprecisioni.

### Entità ecoPlug

Ogni ecoPlug offre tre entità cloud fisse:

| Significato | Nome dell’entità HA | Unità |
| --- | --- | --- |
| Interruttore della presa | Usa il nome del dispositivo | — |
| Potenza Attiva | `power_rt` | W |
| Energia Attiva Cumulativa | `energy_total` | kWh |

ecoPlug usa kWh per l’energia, ecoMain Wh.

### Entità aggiuntive ecoMain

Da configurare manualmente per ecoMain locale o cloud:

| Operazione | Sorgenti e risultato |
| --- | --- |
| Inverti | Una sorgente di potenza attiva; risultato `-a` |
| Valore assoluto | Una sorgente di potenza attiva; risultato `abs(a)` |
| Somma | Somma di più sorgenti dello stesso tipo: potenza attiva o energia attiva cumulativa |
| Media | Media di più sorgenti dello stesso tipo: potenza attiva o energia attiva cumulativa |
| Formula personalizzata | Misure abilitate e supportate; tipi combinabili, verificando le unità |

I tipi di risultato includono potenza, energia, tensione, corrente, fattore di potenza, frequenza e numero senza unità. Scegli tipo e unità coerenti con il calcolo. Vedi “Entità formula personalizzate” per configurazione e sintassi.

---

## Domande frequenti / Risoluzione dei problemi

### D1: ecoMain non appare tra i dispositivi rilevati

Verifica sottorete / VLAN comune e che router e firewall consentano multicast / mDNS tra le interfacce interessate. Se il rilevamento continua a fallire, usa **Configurazione manuale (locale)** con IP e numero di serie.

### D2: Nessun dispositivo compatibile trovato

- **Locale:** controlla alimentazione e LAN; prova **Configurazione manuale (locale)** se il rilevamento fallisce.
- Per la connessione cloud verifica che ecoMain o ecoPlug da aggiungere sia associato all’account usato nell’app enecess.

### D3: Impossibile connettersi al dispositivo

Controlla IP / nome host, rete e firewall. HA deve raggiungere la **porta TCP 502**. Riprova dopo un eventuale riavvio del dispositivo; aggiorna prima i firmware precedenti alla versione **136** con gli strumenti ufficiali.

### D4: Quale firmware serve per la configurazione locale?

Almeno **136**. L’elenco iniziale indica altre misurazioni e funzioni di installazione. Aggiorna con strumenti ufficiali enecess o app; chiedi all’installatore o all’assistenza ufficiale se necessario.

### D5: Impossibile connettersi al servizio cloud

Controlla Internet e DNS di Home Assistant. Se il cloud enecess è temporaneamente indisponibile, riprova più tardi.

### D6: Nome utente o password non validi

Usa le credenziali dell’app enecess e prova prima ad accedere nell’app. Se necessario recupera l’account o reimposta la password lì, poi inseriscila nell’integrazione.

### D7: Questo dispositivo è già stato configurato

Ogni ecoMain può avere una voce locale e una cloud. Il rilevamento automatico e la configurazione manuale creano entrambi una voce locale. Per aggiungere altre prese ecoPlug dello stesso account, fai clic su **Configura** accanto alla voce ecoPlug esistente.

### D8: Cosa posso cambiare dopo l’aggiunta?

Per ecoMain puoi modificare gli ecoSub selezionati, le misurazioni e le entità aggiuntive. In locale, con un firmware compatibile, puoi anche configurare i canali ed ecoSolarMonitor. Per ecoPlug puoi aggiungere o rimuovere prese dello stesso account.

### D9: Una voce non funziona dopo un aggiornamento

Consulta le istruzioni di aggiornamento nelle note di rilascio. Se Home Assistant chiede di accedere di nuovo, usa lo stesso account enecess della voce esistente.

### D10: Perché mancano dispositivi secondari o canali?

Controlla alimentazione e cablaggio. In **Configura**, seleziona i dispositivi, abilita i **Tipi di misurazione** necessari, poi **Fine**.

Il rilevamento locale trova solo i dispositivi online. Quelli già selezionati restano tali anche se offline, ma i sensori non sono disponibili. Prima di deselezionare dispositivi o misurazioni, rimuovi le entità aggiuntive che ne dipendono.

### D11: Perché alcuni valori sono nulli o negativi?

- **Verso CT:** confronta la freccia con il verso di corrente desiderato; un CT invertito può causare potenza negativa o incremento dell’energia inversa.
- **Nessun carico:** senza consumo, potenza e variazioni di energia restano vicine a zero.
- Nel cloud ecoMain mostra la potenza media al minuto. Le variazioni brevi possono risultare meno evidenti.

`*_energy_fwd_total` indica energia cumulativa diretta, `*_energy_rev_total` quella inversa.

### D12: Perché non ci sono entità L1/L2/L3 nel cloud?

Le misurazioni per fase sono solo locali. Il cloud offre totale ecoMain e canali con potenza media al minuto, incrementi energetici al minuto e stima dell’energia cumulativa. I nomi sono nel catalogo cloud sopra.

### D13: Ogni quanto si aggiornano i dati?

In locale ecoMain viene interrogato ogni **5 secondi** per impostazione predefinita. In **Intervallo di polling Modbus** puoi scegliere **1, 5, 10, 30 o 60 secondi**. Nel cloud ecoMain ed ecoPlug si aggiornano circa ogni **60 secondi**. ecoMain fornisce la potenza media e l’incremento di energia al minuto. ecoPlug mostra la potenza attuale e l’energia cumulativa.

### D14: Come sono salvate le credenziali cloud?

Le credenziali restano nella configurazione Home Assistant per le connessioni successive. Proteggi HA e i backup; rimuovi la voce se non serve più l’accesso cloud.

---

## Assistenza e segnalazioni

Quando segnali un problema, allega log HA, metodo di aggiunta (rilevamento locale / configurazione manuale / cloud), modello ecoMain / ecoSub, installazione, rete e messaggio esatto mostrato nell’interfaccia.
