# Integrazione enecess per Home Assistant

[English](README.md) • [Deutsch](README.de.md) • [Français](README.fr.md) • [Polski](README.pl.md) • [中文](README.zh-CN.md)

Questa integrazione personalizzata per Home Assistant supporta i prodotti **enecess**.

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

> ![Fine selezionato in Entità aggiuntive durante la configurazione cloud](docs/images/ecomain-solar-finish.jpg)

---

> ![Home Assistant: Name and assign cloud ecoMain and ecoSub to areas](docs/images/ecomain-cloud-accomplish.jpg)

---

## Configurazione cloud ed entità ecoPlug

ecoPlug supporta **solo il cloud enecess**, senza configurazione locale o entità aggiuntive.

1. Apri **Impostazioni → Dispositivi e servizi → Aggiungi integrazione** e scegli **enecess**.
2. Seleziona **ecoPlug**.
3. Inserisci nome utente e password dell’app enecess.
4. In **Seleziona le prese da aggiungere** spunta almeno una presa. Ogni voce mostra il nome e il numero di serie.
5. Seleziona **Salva** e invia il modulo. Home Assistant crea per l’account un’unica voce ecoPlug con tutte le prese selezionate.
6. Per cambiare la selezione, apri **Impostazioni → Dispositivi e servizi → enecess** e scegli **Configura** accanto alla voce ecoPlug. In **Modifica ecoPlug → Seleziona le prese da mantenere** lascia selezionata almeno una presa. Scegli **Salva** e invia il modulo. Le prese deselezionate verranno rimosse dall’integrazione.

> ![enecess: Add Device with ecoPlug selected](docs/images/ecoplug-select-device-type.jpg)

---

> ![ecoPlug: Account Login with username and password fields](docs/images/ecoplug-cloud-login.jpg)

---

> ![Desk lamp selezionata tra le prese da aggiungere e azione impostata su Salva](docs/images/ecoplug-select.jpg)

---

> ![Home Assistant: Name and assign ecoPlug to an area](docs/images/ecoplug-complete.jpg)

---

> ![ecoPlug: Open configuration from the integration entry](docs/images/ecoplug-options.jpg)

---

> ![Desk lamp selezionata tra le prese da mantenere in Modifica ecoPlug](docs/images/ecoplug-selection-options.jpg)

Ogni presa selezionata offre:

- Un **interruttore** per accenderla e spegnerla tramite cloud.
- `power_rt`: potenza attiva in **W**.
- `energy_total`: energia attiva cumulativa in **kWh**.

Aggiornamento circa ogni **60 secondi**. Dopo un comando riuscito lo stato richiesto appare subito; gli aggiornamenti cloud successivi determinano lo stato corrente.

> ![Desk lamp accesa con un consumo totale di 1,400 kWh e una potenza di 15,000 W](docs/images/ecoplug-entities.jpg)

---

## Configurazione e opzioni

### Modifica di una voce esistente

Apri **Impostazioni → Dispositivi e servizi → enecess** e fai clic sull’ingranaggio **Configura** accanto alla voce.

> ![Home Assistant: Configure gear next to the local ecoMain entry](docs/images/ecomain-integration-entry.jpg)

- ecoMain: modifica ecoSub/ecoSolarMonitor selezionati, misurazioni, entità aggiuntive e impostazioni locali di installazione.
- Per una voce ecoMain locale, in **Configura dispositivo → Intervallo di polling Modbus** scegli **1, 5, 10, 30 o 60 secondi**. Il campo mostra l’intervallo salvato o **5 secondi** se non è stato salvato alcun valore. In **Azione successiva** scegli **Fine** per applicare la modifica.
- ecoPlug: modifica le prese selezionate.
- Per cambiare tipo di dispositivo, metodo di connessione o ecoMain principale, rimuovi la voce e aggiungila nuovamente.

Per aggiungere o modificare i tipi di misurazione ecoSolarMonitor di una voce locale esistente:

1. In **Configura dispositivo → Seleziona i dispositivi secondari da aggiungere**, scegli **ecoSolarMonitor** e gli ecoSub desiderati, poi **Tipi di misurazione**.
2. Scegli i tipi di misurazione per **ecoSolarMonitor** ed **ecoMain / ecoSub**, poi **Salva**.
3. Apri se necessario **Configurazione canali** o **Configurazione ecoSolarMonitor**. Torna al menu e scegli **Fine**.

> ![Modbus polling interval options in seconds](docs/images/ecomain-polling-interval.jpg)

### Tipi di misurazione

Scegli i tipi di misurazione dopo aver aggiunto i dispositivi. Per modificarli: **Configura → Azione successiva → Tipi di misurazione**.

- I tipi di misurazione per **ecoSolarMonitor** ed **ecoMain / ecoSub** si selezionano separatamente. Mantieni almeno un tipo di misurazione complessivo; è possibile scegliere solo tipi di misurazione ecoSolarMonitor.
- Scegli **Salva**, poi **Fine** nel menu.
- Rimuovi le entità aggiuntive dipendenti prima di deselezionare dispositivi o misurazioni.
- Prima di deselezionare ecoSolarMonitor o una delle due misurazioni di potenza, imposta la [potenza ottimizzabile](#solar-power) su **Disattivato** e salva.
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

Le tabelle delle entità indicano fasi, totali e canali disponibili. Il cloud offre solo **Potenza Attiva** ed **Energia Attiva (Cumulativa E Incremento Al Minuto)**, entrambe selezionate inizialmente. ecoPlug ha entità fisse per l’interruttore, la potenza attiva e l’energia attiva cumulativa.

<a id="solar-power"></a>

### Potenza ottimizzabile di ecoSolarMonitor

La potenza ottimizzabile indica di quanti watt la potenza effettiva è inferiore al valore di confronto. Il calcolo diretto usa la potenza stimata, mentre le due modalità di calibrazione usano la potenza di riferimento. L’impostazione predefinita è **Disattivato**. La funzione richiede un ecoMain locale con firmware **140 o successivo** e **ecoSolarMonitor** selezionato.

- **Calcolo diretto** sottrae la potenza effettiva dalla stima attuale. Non richiede calibrazione né storico. Puoi lasciare invariate le impostazioni dello storico.
- **Calibrazione automatica** stima la produzione normale nelle condizioni attuali (**potenza di riferimento**) in base allo storico. Home Assistant tenta di aggiornare il risultato all’avvio e ogni giorno alle 00:10, ora locale. Il risultato scade dopo sette giorni.
- **Calibrazione manuale** conserva il risultato scelto senza aggiornamenti automatici né scadenza. La potenza di riferimento continua a seguire la stima in tempo reale.

Tutti e tre i metodi considerano pari a **0 W** la potenza effettiva negativa. Quando la potenza effettiva raggiunge o supera il valore di confronto, la potenza ottimizzabile è **0 W**.

Questa plancia mostra **dati simulati**. Alle 13:00 la potenza effettiva è di 4.200 W. Con la stima di 6.000 W il calcolo diretto dà **1.800 W**. Con una potenza di riferimento di 5.400 W la curva verde termina a **1.200 W**. Il picco intorno alle 10:00 indica un breve calo della produzione effettiva.

> ![Confronto simulato tra potenza stimata, di riferimento, effettiva e ottimizzabile in watt](docs/images/ecomain-solar-power-comparison.jpg)

#### Configurazione del calcolo

1. Dopo aver aggiunto ecoMain in locale, apri **Configura** accanto alla voce. In **Tipi di misurazione** seleziona **Potenza Stimata** e **Potenza Effettiva** per ecoSolarMonitor, poi salva.
2. In **Azione successiva** scegli **Potenza ottimizzabile di ecoSolarMonitor** e invia il modulo. Scegli il **Metodo di calcolo**.

> ![Potenza ottimizzabile di ecoSolarMonitor selezionata in Azione successiva](docs/images/ecomain-configuration-actions.jpg)

---

> ![Calcolo diretto selezionato, stato attuale ancora su Disattivato e impostazioni dello storico visibili](docs/images/ecomain-solar-direct.jpg)

---

> ![Calibrazione automatica selezionata con lo stato attuale ancora su Disattivato](docs/images/ecomain-solar-calibration.jpg)

Una nuova calibrazione usa lo storico della potenza stimata ed effettiva in Home Assistant. **Periodo dello storico** offre il massimo di sistema e, tra i periodi di **3, 7 o 14 giorni**, quelli inferiori al massimo. Si usano solo i dati precedenti alle 00:00 di oggi (fuso orario di Home Assistant), abbinati per intervalli di cinque minuti. Imposta **Inizio** per escludere i dati precedenti o attiva **Cancella l’inizio al salvataggio** per rimuovere il limite. In modalità manuale le modifiche valgono per la prossima calibrazione.

> ![Periodi di 3 e 7 giorni e massimo di sistema di 10 giorni](docs/images/ecomain-solar-history-period.jpg)

#### Conserva un risultato o visualizza un’anteprima

- Seleziona **Salva** e invia il modulo. Quando passi a **Calibrazione manuale**, mantieni il risultato automatico se è ancora valido. Altrimenti recuperi l’ultimo risultato manuale, se disponibile. Non serve lo storico per conservare un risultato.
- Per un’anteprima, conferma **Calibrazione manuale → Esegui calibrazione**. Qui il periodo predefinito è di **10 giorni**. In assenza di un risultato precedente, compaiono solo i nuovi valori.

> ![Calibrazione manuale su 10 giorni con Esegui calibrazione selezionato](docs/images/ecomain-solar-calibration-save.jpg)

L’anteprima seguente si riferisce a un’altra calibrazione su **7 giorni**. L’**Errore tipico** è la mediana delle differenze assolute tra potenza di riferimento ed effettiva. Sugli stessi **6 giorni validi** è di **60 W** per la calibrazione attuale e **12 W** per quella nuova. Se la potenza di riferimento cala molto, verifica eventuali ombreggiamenti o limitazioni di potenza.

> ![Variazioni della potenza di riferimento di −120 W, −60 W e +60 W con Usa questo risultato selezionato](docs/images/ecomain-solar-calibration-result.jpg)

Conferma **Usa questo risultato** oppure scegli **Indietro** per modificare i dati. Se un nuovo tentativo fallisce, la scelta precedente rimane valida.

Dopo **Salva** o **Usa questo risultato**, si riapre **Configura dispositivo** con **Fine** già selezionato. Invia il modulo per applicare le modifiche. **Annulla** lascia invariata la calibrazione attiva.

> ![Fine selezionato in Configura dispositivo](docs/images/ecomain-settings-finish.jpg)

#### Controlla le letture

Riapri le impostazioni per verificare il risultato attivo. Qui resta in uso la calibrazione automatica. Il suo errore tipico di **24 W** si basa sugli **8 giorni validi su 10** del periodo originale. Dopo una modifica dei parametri fotovoltaici o dei canali dell’inverter, il risultato manuale resta attivo e un avviso consiglia di ripetere la calibrazione.

> ![Calibrazione automatica con 8 giorni validi su 10, riferimento di 5.400 W per una stima di 6.000 W ed errore tipico di 24 W](docs/images/ecomain-solar-calibration-status.jpg)

Apri la pagina del dispositivo **ecoSolarMonitor** per leggere la potenza ottimizzabile. Entrambe le modalità di calibrazione mostrano anche la potenza di riferimento.

> ![Tutte le 14 misurazioni, potenza di riferimento di 5.400 W e potenza ottimizzabile di 1.200 W](docs/images/ecomain-solar-baseline-entities.jpg)

Nelle due modalità di calibrazione, entrambi i sensori sono **non disponibili** se manca una lettura in tempo reale o un risultato valido. Se vedi **In attesa della calibrazione manuale**, esegui la calibrazione e accetta il risultato.

### Trasformazione della potenza attiva e rimozione di entità aggiuntive

In **Azione successiva** scegli **Aggiungi entità di potenza attiva (segno invertito o valore assoluto)**. Inserisci un nome, scegli **Inverti** o **Valore assoluto**, seleziona l’origine dal menu a discesa e salva.

> ![ecoMain: Absolute Value with main_l1_power_rt selected in the source dropdown](docs/images/ecomain-transform-source.jpg)

Per eliminare un’entità, scegli **Rimuovi entità aggiuntiva**, seleziona l’entità e invia il modulo con **Avanti**. **Indietro** o **Annulla** cancella la selezione in sospeso. Scegli **Fine** nel menu per applicare le modifiche.

> ![L1 power magnitude nell’elenco delle entità da rimuovere](docs/images/ecomain-remove-entity.jpg)

### Entità formula personalizzate

Crea sensori dalle misurazioni, per esempio la differenza o la media di due misure di potenza attiva. L’esempio seguente crea un sensore separato tramite una formula. La funzione integrata di [potenza ottimizzabile](#solar-power) non richiede formule.

1. Abilita i tipi di misurazione necessari in **Tipi di misurazione**, poi scegli **Aggiungi entità formula**.
2. In **Impostazioni dell’entità formula**, inserisci un nome e scegli **Tipo di risultato / unità**.
3. In **Seleziona le entità sorgente**, scegli almeno una sorgente. Le sorgenti sono raggruppate per misurazione e puoi combinarle tra gruppi.
4. Compila **Espressione** con le variabili mostrate `a`, `b`, ecc., e verifica l’unità del risultato.

Le letture di potenza di ecoSolarMonitor si trovano in **Potenza Attiva (W)**. L’energia cumulativa e i totali di ieri e di oggi si trovano in **Energia Attiva (Cumulativa, Wh)**. Irradianza, temperatura del modulo, inclinazione e rapporto di prestazione hanno gruppi dedicati. Le opzioni mostrano nomi reali e unità, per esempio `solar_today_actual_energy (Wh)`.

Dopo aver selezionato le sorgenti, verifica a quali entità corrispondono le variabili e reinserisci l’espressione, anche durante la modifica. Per risultati senza unità scegli **Numero (Senza Unità)**.

> ![ecoMain: Extra Entities with Add Formula Entity selected](docs/images/ecomain-formula-add.jpg)

---

> ![Impostazioni dell’entità formula con nome Solar power difference e tipo di risultato Potenza attiva (W)](docs/images/ecomain-formula-setup.jpg)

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
- Elimina le formule con **Rimuovi entità aggiuntiva** prima di deselezionare le misurazioni usate.
- Dati mancanti o errori di calcolo rendono il risultato non disponibile.

### Impostazioni di installazione (firmware locale 139 o successivo)

Apri **Configura → Configura dispositivo**, poi scegli **Configurazione canali** in **Azione successiva**.

#### Configurazione canali

1. In **Dispositivo**, scegli ecoMain o un ecoSub selezionato e online.
2. Espandi da **Canale 1** a **Canale 10** e imposta la **Fase** (**L1, L2 o L3**). Dal firmware 140 compare anche **Trasformatore di corrente** (**30 A** o **100 A**).
3. Scegli **Salva**, poi **Fine** al ritorno nel menu.

> ![Meter selection for Channel Configuration](docs/images/ecomain-channel-device.jpg)

---

> ![Canale 1 di ecoMain impostato sulla fase L1 con trasformatore di corrente da 100 A](docs/images/ecomain-channel-configuration.jpg)

#### Configurazione ecoSolarMonitor

Questa pagina richiede il firmware 140 o successivo e appare quando selezioni **ecoSolarMonitor**.

1. Inserisci **Potenza massima totale in STC** in **W**, come numero intero.
2. Inserisci il **Coefficiente di temperatura di Pmax** indicato nella scheda tecnica del modulo in **%/°C**, con al massimo tre decimali.
3. Seleziona i canali dell’inverter, da **Canale 1** a **Canale 10**, nelle liste **ecoMain, ecoSub 1, ecoSub 2, ecoSub 3**.
4. Una lista vuota cancella i canali inverter del gruppo.
5. Scegli **Salva**, poi **Fine** al ritorno nel menu.

> ![ecoSolarMonitor impostato su 10.000 W e −0,35 %/°C con i canali 1–3 di ecoMain selezionati](docs/images/ecomain-solar-configuration.jpg)

> **Le impostazioni dei canali e dell’impianto fotovoltaico hanno effetto immediato al salvataggio. Indietro e Annulla non ripristinano i valori precedenti.**

## Nomi dei dispositivi

I titoli predefiniti delle voci sono:

- **Locale:** `ecoMain <serial> (Local)`
- **Cloud:** `ecoMain <serial> (Cloud)`

Per esempio: `ecoMain 12345678 (Local)` o `ecoMain 12345678 (Cloud)`.

---

## Nomi e significato delle entità

Le tabelle associano il significato delle misurazioni ai nomi reali delle entità HA. Per le automazioni, copia l’ID completo `sensor.…` dalla pagina dell’entità in HA. Le entità aggiuntive usano il nome inserito nella configurazione; puoi anche rinominarle in HA.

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

Il firmware **136–138** supporta le prime tre misurazioni; **139 o successivo**, tutte e dodici. Solo le prime tre sono selezionate inizialmente: abilita le altre in **Tipi di misurazione**. Le misurazioni non selezionate non creano sensori.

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
- **Cloud:** verifica l’associazione di ecoMain all’account enecess attuale.

### D3: Impossibile connettersi al dispositivo

Controlla IP / nome host, rete e firewall. HA deve raggiungere la **porta TCP 502**. Riprova dopo un eventuale riavvio del dispositivo; aggiorna prima i firmware precedenti alla versione **136** con gli strumenti ufficiali.

### D4: Quale firmware serve per la configurazione locale?

Almeno **136**. L’elenco iniziale indica altre misurazioni e funzioni di installazione. Aggiorna con strumenti ufficiali enecess o app; chiedi all’installatore o all’assistenza ufficiale se necessario.

### D5: Impossibile connettersi al servizio cloud

Controlla Internet e DNS di Home Assistant. Se il cloud enecess è temporaneamente indisponibile, riprova più tardi.

### D6: Nome utente o password non validi

Usa le credenziali dell’app enecess e prova prima ad accedere nell’app. Se necessario recupera l’account o reimposta la password lì, poi inseriscila nell’integrazione.

### D7: Dispositivo già configurato

Lo stesso ecoMain non può essere aggiunto due volte con lo stesso metodo di connessione. Trova la voce in **Impostazioni → Dispositivi e servizi** e apri **Configura**. Per cambiare dispositivo o metodo, rimuovi la voce e aggiungila nuovamente.

### D8: Cosa posso cambiare dopo l’aggiunta?

ecoMain: dispositivi secondari, misurazioni, entità aggiuntive e impostazioni locali di installazione. ecoPlug: prese selezionate. Vedi “Configurazione e opzioni”. Un diverso tipo, metodo o ecoMain principale richiede una nuova aggiunta.

### D9: Una voce non funziona dopo un aggiornamento

Leggi le note di rilascio e segui le istruzioni di aggiornamento. Se serve riconfigurare, rimuovi la vecchia voce e aggiungila nuovamente.

### D10: Perché mancano dispositivi secondari o canali?

Controlla alimentazione e cablaggio. In **Configura**, seleziona i dispositivi, abilita i **Tipi di misurazione** necessari, poi **Fine**.

I nuovi dispositivi secondari devono essere online. Quelli già selezionati restano salvati quando offline, con sensori non disponibili. Rimuovi le entità aggiuntive dipendenti prima di deselezionare dispositivi o misurazioni.

### D11: Perché alcuni valori sono nulli o negativi?

- **Verso CT:** confronta la freccia con il verso di corrente desiderato; un CT invertito può causare potenza negativa o incremento dell’energia inversa.
- **Nessun carico:** senza consumo, potenza e variazioni di energia restano vicine a zero.
- **Ritardo cloud:** potenza media ed energia al minuto cambiano più lentamente delle letture locali.

`*_energy_fwd_total` indica energia cumulativa diretta, `*_energy_rev_total` quella inversa.

### D12: Perché non ci sono entità L1/L2/L3 nel cloud?

Le misurazioni per fase sono solo locali. Il cloud offre totale ecoMain e canali con potenza media al minuto, incrementi energetici al minuto e stima dell’energia cumulativa. I nomi sono nel catalogo cloud sopra.

### D13: Ogni quanto si aggiornano i dati?

Per impostazione predefinita, ecoMain viene interrogato ogni **5 secondi** in modalità locale. In **Configura → Configura dispositivo → Intervallo di polling Modbus** puoi scegliere **1, 5, 10, 30 o 60 secondi**. I dati cloud si aggiornano circa ogni **60 secondi**. Potenza ed energia cloud sono già elaborate al minuto e cambiano più lentamente.

### D14: Come sono salvate le credenziali cloud?

Le credenziali restano nella configurazione Home Assistant per le connessioni successive. Proteggi HA e i backup; rimuovi la voce se non serve più l’accesso cloud.

---

## Assistenza e segnalazioni

Quando segnali un problema, allega log HA, metodo di aggiunta (rilevamento locale / configurazione manuale / cloud), modello ecoMain / ecoSub, installazione, rete e messaggio esatto mostrato nell’interfaccia.
