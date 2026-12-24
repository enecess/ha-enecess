# enecess Home Assistant Integration

[English](README.md) • [Français](README.fr.md) • [Polski](README.pl.md) • [中文](README.zh-CN.md) • [Italiano](README.it.md)

Dieses Repository stellt eine benutzerdefinierte Home Assistant (HA) Integration für **enecess**-Produkte bereit.

> **Home-Assistant-Voraussetzung:** Version **2025.12.5 oder neuer**.

## Unterstützte Geräte

- **ecoMain**: lokal über Modbus TCP (automatische Erkennung oder manuelle Einrichtung) und über die enecess-Cloud.
- **ecoSolarMonitor** ist nur lokal verfügbar. Wähle ihn in der Untergeräteliste des zugehörigen ecoMain aus. Im Beispiel zur [optimierbaren Leistung](#solar-power) kannst du die geschätzte und die tatsächliche Leistung mit der Referenzleistung vergleichen.
- **ecoPlug**: nur über die enecess-Cloud. Du kannst mehrere Steckdosen eines Kontos auswählen und die Auswahl später unter **Konfigurieren** ändern.

Lokale ecoMain-Funktionen nach Firmwareversion:

- **136–138**: Wirkleistung sowie Wirkenergie vorwärts und rückwärts.
- **Ab 139**: neun zusätzliche Messgrößen und Phaseneinstellungen unter **Kanalkonfiguration**.
- **Ab 140**: Stromwandlereinstellungen pro Kanal sowie Unterstützung für ecoSolarMonitor und dessen PV-Einstellungen.

Firmware unter 136 unterstützt keine lokale Verbindung; aktualisiere sie mit den offiziellen Werkzeugen. Sind ecoSub oder ecoSolarMonitor offline, werden ihre Sensoren nicht verfügbar. Andere Geräte aktualisieren sich weiter und deine Auswahl bleibt erhalten. Lade die Integration nach einem Firmwareupdate neu.

---

## Installation

**Home Assistant ab 2026.11:** Suche unter **Settings → Marketplace → Browse** nach **enecess**, wähle **Install** und folge einer eventuellen Neustartaufforderung ([offizielle Anleitung](https://www.home-assistant.io/integrations/marketplace/)).

> ![Home Assistant Marketplace: enecess under Available on the Browse tab](docs/images/ha-marketplace-search.jpg)

**Home Assistant bis 2026.10:** Diese Integration ist in der **HACS-Standardliste** enthalten. Suche direkt in HACS nach **enecess**, um sie zu installieren.

### 1) HACS installieren (falls noch nicht geschehen)

Folge der offiziellen HACS-Anleitung:

- **HACS verwenden**
  [👉Hier klicken](https://hacs.xyz/docs/use/)

### 2) Integration über HACS installieren

1. **HACS** in Home Assistant öffnen.
2. Nach **enecess** suchen und die Integrationsdetails öffnen.
3. Auf **Download** klicken.
4. Anschließend **Home Assistant neu starten**:
    - Einstellungen → System → Neustart

> ![HACS: Search for the enecess integration](docs/images/hacs-integration-download-1.png)

---

> ![Home Assistant: Restart Home Assistant in the System menu](docs/images/ha-restart.jpg)

---

## Integration in Home Assistant hinzufügen

Wähle unter **Aktion** oder **Nächste Aktion** eine Option und sende das Formular ab. Schließe die Einrichtung von ecoMain mit **Fertigstellen** ab.

Für ecoMain gibt es zwei Einstiege:

### Weg 1: Über „Gefunden“ (zeroconf / mDNS)

Die Integration unterstützt **zeroconf (mDNS)**. Wenn ecoMain eingeschaltet ist und sich im selben Netzwerk wie Home Assistant befindet:

1. Öffne **Einstellungen → Geräte & Dienste**.
2. Suche unter **Gefunden** die Karte **enecess / ecoMain**.
3. Wähle auf der Karte **Hinzufügen**.
4. Prüfe die erkannte Seriennummer und IP-Adresse und sende das Formular ab.
5. Fahre mit [Schritt 3 bis 5 der lokalen Einrichtung](#local-setup) fort.

> ![Home Assistant: Open Devices & services](docs/images/ha-add-integration-1.jpg)

---

> ![Home Assistant: Discovered ecoMain card with Add](docs/images/ecomain-solar-discovered.jpg)

---

> ![ecoMain: Confirm the serial number and IP address from the Discovered card](docs/images/ecomain-solar-local-confirm.jpg)

### Weg 2: Über „Integration hinzufügen“

1. Öffne **Einstellungen → Geräte & Dienste → Integration hinzufügen**.
2. Suche nach **enecess**. Wenn Home Assistant gefundene Geräte auflistet, wähle **Set up another instance of enecess**, um den Gerätetyp selbst auszuwählen.
3. Wähle den Gerätetyp:
   - **ecoMain**: anschließend **Automatische Erkennung (Lokal)**, **Manuelle Einrichtung (Lokal)** oder **Kontoanmeldung (Cloud)**.
   - **ecoPlug**: direkt zur Cloud-Anmeldung.

> ![Home Assistant: Search for enecess in Add Integration](docs/images/ha-add-integration-2.jpg)

---

> ![Home Assistant: Set up another instance of enecess](docs/images/ha-add-integration-3.jpg)

---

> ![enecess: Add Device with ecoMain selected](docs/images/select-device-type.jpg)

---

> ![ecoMain: Choose the local or cloud Add Method](docs/images/select-add-method.jpg)

---

## ecoMain einrichten

ecoMain unterstützt **Automatische Erkennung (Lokal)**, **Manuelle Einrichtung (Lokal)** und **Kontoanmeldung (Cloud)**. Die automatische Erkennung lässt sich auch über eine gefundene ecoMain-Karte starten.

<a id="local-setup"></a>

### A) Automatische Erkennung (Lokal)

Für ecoMain und Home Assistant im selben LAN mit erlaubter mDNS-Erkennung:

1. Starte über **Integration hinzufügen → enecess → ecoMain → Automatische Erkennung (Lokal)** oder **Hinzufügen** auf der gefundenen ecoMain-Karte.
2. Erscheint eine Liste, wähle deinen ecoMain anhand der Seriennummer und der Adresse aus und bestätige **Weiter**. Prüfe die Angaben unter **Gerät bestätigen** und sende das Formular ab.
3. Wähle unter **Gerät konfigurieren** die gewünschten verfügbaren ecoSub oder **ecoSolarMonitor**. Wähle unter **Modbus-Abfrageintervall** einen der Werte **1, 5, 10, 30 oder 60 Sekunden** (Standard **5 Sekunden**) und dann **Weiter**. Du kannst das Intervall auch einstellen, wenn keine Untergeräte online sind.
4. Wähle unter **Messgrößen** insgesamt mindestens eine Messgröße aus den Gruppen **ecoSolarMonitor** (falls ausgewählt) und **ecoMain / ecoSub**. Wähle dann **Speichern**.
5. Konfiguriere bei Bedarf **Zusätzliche Entitäten**, etwa für den Vorzeichenwechsel oder den Absolutwert der Wirkleistung sowie für Summen oder Mittelwerte. Wähle abschließend **Fertigstellen**.

Ist die Liste leer, starte mit **Erneut versuchen** eine neue Suche. Prüfe, ob beide Geräte im selben Subnetz oder VLAN sind und dein Router Multicast und mDNS zulässt. Alternativ kannst du **Manuelle Einrichtung (Lokal)** wählen.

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

### B) Manuelle Einrichtung (Lokal)

Wenn die automatische Erkennung fehlschlägt: Ermittle die **IP / den Hostnamen** von ecoMain im Router oder in den Geräteeinstellungen und halte die Seriennummer vom Typenschild bereit.

1. Wähle **ecoMain → Manuelle Einrichtung (Lokal)**.
2. Gib **Master-Seriennummer** und **Adresse (IP oder Hostname)** ein und bestätige die Gerätedaten.
3. Folge [Schritt 3 bis 5 der lokalen Einrichtung](#local-setup), um Untergeräte, Abfrageintervall, Messgrößen und bei Bedarf zusätzliche Entitäten auszuwählen.

Home Assistant muss die Adresse über Netzwerk und Firewall erreichen können. Modbus TCP verwendet Port **502**; eine Eingabe im Formular ist nicht nötig. Prüfe bei Verbindungsproblemen Adresse, Netzwerkkabel und Netzwerkzugriff.

> ![ecoMain: Select Manual Setup (Local)](docs/images/ecomain-manual-input-1.jpg)

---

> ![ecoMain: Manual Setup with serial number and address fields](docs/images/ecomain-manual-input-2.jpg)

### C) Kontoanmeldung (Cloud)

Zum Lesen über die **enecess-Cloud** muss ecoMain bereits mit deinem Konto in der **offiziellen enecess-App (Android / iOS)** verknüpft sein. Verwende dieselben Zugangsdaten; die Integration erstellt kein neues Konto.

1. Wähle **ecoMain → Kontoanmeldung (Cloud)** und gib **Benutzername** und **Passwort** der App ein.
2. Wähle dein Gerät in der Liste **ecoMain-Master** aus. Prüfe unter **Gerät bestätigen** die Seriennummer, markiere bei Bedarf die gewünschten ecoSub-Geräte und bestätige **Weiter**.
3. Wähle unter **Messgrößen** mindestens eine Messgröße und dann **Speichern**. Richte bei Bedarf **Zusätzliche Entitäten** ein und bestätige **Fertigstellen**.

Cloud-Daten aktualisieren sich etwa alle **60 Sekunden**. Das Standardintervall für lokale Modbus-Abfragen beträgt **5 Sekunden**.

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

> ![Fertigstellen im Menü Zusätzliche Entitäten bei der Cloud-Einrichtung](docs/images/ecomain-solar-finish.jpg)

---

> ![Home Assistant: Name and assign cloud ecoMain and ecoSub to areas](docs/images/ecomain-cloud-accomplish.jpg)

---

## ecoPlug über die Cloud einrichten

ecoPlug unterstützt **nur die enecess-Cloud**, ohne lokale Einrichtung oder zusätzliche Entitäten.

1. Öffne **Einstellungen → Geräte & Dienste → Integration hinzufügen** und wähle **enecess**.
2. Wähle **ecoPlug**.
3. Melde dich mit Benutzername und Passwort der enecess-App an.
4. Markiere unter **Hinzuzufügende Steckdosen auswählen** mindestens eine Steckdose. Jeder Eintrag zeigt den Namen und die Seriennummer.
5. Wähle **Speichern** und sende das Formular ab. Home Assistant erstellt für dieses Konto einen ecoPlug-Eintrag mit allen ausgewählten Steckdosen.
6. Öffne für Änderungen **Einstellungen → Geräte & Dienste → enecess → Konfigurieren** beim ecoPlug-Eintrag. Markiere unter **ecoPlug anpassen → Steckdosen auswählen, die bleiben sollen** mindestens eine Steckdose. Wähle **Speichern** und sende das Formular ab. Abgewählte Steckdosen werden aus der Integration entfernt.

> ![enecess: Add Device with ecoPlug selected](docs/images/ecoplug-select-device-type.jpg)

---

> ![ecoPlug: Account Login with username and password fields](docs/images/ecoplug-cloud-login.jpg)

---

> ![Desk lamp zum Hinzufügen markiert und Speichern ausgewählt](docs/images/ecoplug-select.jpg)

---

> ![Home Assistant: Name and assign ecoPlug to an area](docs/images/ecoplug-complete.jpg)

---

> ![ecoPlug: Open configuration from the integration entry](docs/images/ecoplug-options.jpg)

---

> ![Beim Anpassen von ecoPlug ist Desk lamp zum Behalten markiert](docs/images/ecoplug-selection-options.jpg)

Jede ausgewählte Steckdose bietet:

- Einen **Schalter** zum Ein- und Ausschalten über die Cloud.
- `power_rt`: Wirkleistung in **W**.
- `energy_total`: kumulierte Wirkenergie in **kWh**.

Die Daten aktualisieren sich etwa alle **60 Sekunden**. Nach erfolgreichem Schalten erscheint der Zielstatus sofort; spätere Cloud-Daten bestimmen den aktuellen Status.

> ![Desk lamp ist eingeschaltet und zeigt 1,400 kWh und 15,000 W an](docs/images/ecoplug-entities.jpg)

---

## Konfiguration und Optionen

### Bestehenden Eintrag bearbeiten

Öffne **Einstellungen → Geräte & Dienste → enecess** und klicke neben dem Eintrag auf das Zahnrad **Konfigurieren**.

> ![Home Assistant: Configure gear next to the local ecoMain entry](docs/images/ecomain-integration-entry.jpg)

- ecoMain: ausgewählte ecoSub/ecoSolarMonitor, Messgrößen, zusätzliche Entitäten und lokale Installationseinstellungen ändern.
- Wähle für einen lokalen ecoMain-Eintrag unter **Gerät konfigurieren → Modbus-Abfrageintervall** einen der Werte **1, 5, 10, 30 oder 60 Sekunden**. Das Feld zeigt den gespeicherten Wert an. Ist kein Wert gespeichert, sind **5 Sekunden** voreingestellt. Wähle unter **Nächste Aktion** den Eintrag **Fertigstellen**, um die Änderung zu übernehmen.
- ecoPlug: ausgewählte Steckdosen ändern.
- Für einen anderen Gerätetyp, Verbindungsweg oder ecoMain entferne den Eintrag und füge ihn neu hinzu.

Messgrößen von ecoSolarMonitor zu einem bestehenden lokalen Eintrag hinzufügen oder ändern:

1. Wähle unter **Gerät konfigurieren → Hinzuzufügende Slaves auswählen** **ecoSolarMonitor** und die gewünschten ecoSub, dann **Messgrößen**.
2. Wähle Messgrößen für **ecoSolarMonitor** und **ecoMain / ecoSub**, dann **Speichern**.
3. Öffne bei Bedarf **Kanalkonfiguration** oder **ecoSolarMonitor-Konfiguration**. Wähle anschließend im Menü **Fertigstellen**.

> ![Modbus polling interval options in seconds](docs/images/ecomain-polling-interval.jpg)

### Messgrößen

Wähle die Messgrößen nach dem Hinzufügen der Geräte. Später änderst du sie unter **Konfigurieren → Nächste Aktion → Messgrößen**.

- Die Messgrößen für **ecoSolarMonitor** und **ecoMain / ecoSub** werden getrennt ausgewählt. Insgesamt muss mindestens eine Messgröße bleiben; es können ausschließlich ecoSolarMonitor-Messgrößen ausgewählt werden.
- Wähle **Speichern** und abschließend im Menü **Fertigstellen**.
- Entferne abhängige zusätzliche Entitäten, bevor du Geräte oder Messgrößen abwählst.
- Bevor du ecoSolarMonitor oder eine der beiden Leistungsmessungen abwählst, stelle die [optimierbare Leistung](#solar-power) auf **Aus** und speichere die Änderung.
- Der Hinweis zum Firmware-Update erscheint auf dieser Seite nur bei lokalen ecoMain-Geräten mit einer Firmwareversion unter 139.

Die lokalen Messgrößen für ecoMain / ecoSub sind unten aufgeführt. Die Messgrößen für ecoSolarMonitor stehen unter [ecoSolarMonitor](#solar-entities).

| Messgröße | Bedeutung | Standardauswahl |
| --- | --- | --- |
| Wirkenergie Vorwärts | Kumulierte Wirkenergie in CT-Pfeilrichtung (Wh) | Ja |
| Wirkenergie Rückwärts | Kumulierte Wirkenergie entgegen der CT-Pfeilrichtung (Wh) | Ja |
| Blindenergie Vorwärts | Kumulierte Blindenergie vorwärts (varh) | Nein |
| Blindenergie Rückwärts | Kumulierte Blindenergie rückwärts (varh) | Nein |
| Scheinenergie | Scheinenergie (VAh) | Nein |
| Wirkleistung | Momentane Wirkleistung (W) | Ja |
| Blindleistung | Blindleistung (var) | Nein |
| Scheinleistung | Scheinleistung (VA) | Nein |
| Spannung | Spannung (V) | Nein |
| Strom | Stromstärke (A) | Nein |
| Leistungsfaktor | Verhältnis von Wirk- zu Scheinleistung, ohne Einheit | Nein |
| Frequenz | Netzfrequenz (Hz), nur ecoMain | Nein |

Die Entitätstabellen unten zeigen die verfügbaren Phasen, Gesamtwerte und Kanäle. Die Cloud bietet nur **Wirkleistung** und **Wirkenergie (Kumuliert Und Minuteninkrement)**, beide standardmäßig ausgewählt. ecoPlug hat feste Entitäten für den Schalter, die Wirkleistung und die kumulierte Wirkenergie.

<a id="solar-power"></a>

### Optimierbare Leistung des ecoSolarMonitor

Die optimierbare Leistung zeigt in Watt, wie weit die tatsächliche Leistung unter einem Vergleichswert liegt. Bei der direkten Berechnung ist das die geschätzte Leistung, bei beiden Kalibrierungsmethoden die Referenzleistung. Die Voreinstellung ist **Aus**. Du benötigst einen lokalen ecoMain mit Firmware **ab 140** und ausgewähltem **ecoSolarMonitor**.

- **Direkte Berechnung** zieht die tatsächliche Leistung von der aktuellen Schätzung ab. Du brauchst weder eine Kalibrierung noch Verlaufsdaten und kannst die Verlaufseinstellungen überspringen.
- **Automatische Kalibrierung** schätzt aus früheren Messwerten die normale Leistung unter den aktuellen Bedingungen (**Referenzleistung**). Home Assistant versucht beim Start und täglich um 00:10 Uhr Ortszeit, die Kalibrierung zu aktualisieren. Das Ergebnis läuft nach sieben Tagen ab.
- **Manuelle Kalibrierung** behält das gewählte Ergebnis bei. Es wird nicht automatisch aktualisiert und läuft nie ab. Die Referenzleistung folgt weiterhin der aktuellen Schätzung.

Bei allen drei Methoden zählt eine negative tatsächliche Leistung als **0 W**. Erreicht oder übersteigt die tatsächliche Leistung den Vergleichswert, beträgt die optimierbare Leistung **0 W**.

Das Dashboard zeigt **simulierte Daten**. Um 13:00 Uhr beträgt die tatsächliche Leistung 4.200 W. Aus der Schätzung von 6.000 W ergibt sich direkt eine Differenz von **1.800 W**. Bei einer Referenzleistung von 5.400 W endet die grüne Kurve bei **1.200 W**. Die Spitze gegen 10:00 Uhr zeigt einen kurzen Einbruch der tatsächlichen Leistung.

> ![Simulierte geschätzte, tatsächliche und optimierbare Leistung im Vergleich zur Referenzleistung in Watt](docs/images/ecomain-solar-power-comparison.jpg)

#### Berechnung einrichten

1. Öffne nach der Einrichtung **Konfigurieren** beim lokalen ecoMain-Eintrag. Wähle unter **Messgrößen** für ecoSolarMonitor **Geschätzte Leistung** und **Tatsächliche Leistung** aus und speichere die Auswahl.
2. Wähle unter **Nächste Aktion** die Option **Optimierbare Leistung des ecoSolarMonitor** und sende das Formular ab. Wähle dann die **Berechnungsmethode**.

> ![Optimierbare Leistung des ecoSolarMonitor unter Nächste Aktion ausgewählt](docs/images/ecomain-configuration-actions.jpg)

---

> ![Direkte Berechnung ausgewählt, aktueller Status noch Aus, Verlaufseinstellungen sichtbar](docs/images/ecomain-solar-direct.jpg)

---

> ![Automatische Kalibrierung ausgewählt, aktueller Status noch Aus](docs/images/ecomain-solar-calibration.jpg)

Eine neue Kalibrierung nutzt den Verlauf der geschätzten und der tatsächlichen Leistung in Home Assistant. Wähle unter **Verlaufszeitraum** das Systemmaximum oder eine kürzere Dauer (**3, 7 oder 14 Tage**, je nach Limit). Es zählen nur Wertepaare aus denselben Fünf-Minuten-Intervallen vor dem heutigen Tagesbeginn (Zeitzone von Home Assistant). Mit **Startzeit** schließt du ältere Daten aus. **Startzeit beim Speichern löschen** hebt die Grenze auf. Im manuellen Modus gilt die Änderung für den nächsten Durchlauf.

> ![Verlaufszeitraum mit 3 Tagen, 7 Tagen und dem Systemmaximum von 10 Tagen](docs/images/ecomain-solar-history-period.jpg)

#### Ergebnis behalten oder eine neue Kalibrierung prüfen

- Wähle **Speichern** und sende das Formular ab. Beim Wechsel zur manuellen Kalibrierung bleibt ein gültiges automatisches Ergebnis erhalten. Andernfalls wird das letzte manuelle Ergebnis wiederhergestellt, falls vorhanden. Dazu ist kein Verlauf nötig.
- Für eine Vorschau bestätige **Manuelle Kalibrierung → Kalibrierung starten**. Hier sind **10 Tage** voreingestellt. Ohne früheres Ergebnis siehst du nur die neuen Werte.

> ![Manuelle Kalibrierung mit einem Zeitraum von 10 Tagen und der Auswahl Kalibrierung starten](docs/images/ecomain-solar-calibration-save.jpg)

Die folgende Vorschau stammt aus einem anderen Durchlauf über **7 Tage**. **Typischer Fehler** zeigt den Median der absoluten Abweichungen zwischen Referenzleistung und tatsächlicher Leistung. Für dieselben **6 gültigen Tage** beträgt er **60 W** bei der aktuellen und **12 W** bei der neuen Kalibrierung. Sinkt die Referenzleistung stark, prüfe, ob Verschattung oder eine Leistungsbegrenzung vorlag.

> ![Änderungen der Referenzleistung um −120 W, −60 W und +60 W mit der Auswahl Dieses Ergebnis verwenden](docs/images/ecomain-solar-calibration-result.jpg)

Bestätige **Dieses Ergebnis verwenden** oder ändere mit **Zurück** die Eingaben. Schlägt ein weiterer Versuch fehl, bleibt deine bisherige Auswahl erhalten.

Nach **Speichern** oder **Dieses Ergebnis verwenden** ist unter **Gerät konfigurieren** bereits **Fertigstellen** ausgewählt. Sende das Formular ab, um die Änderung zu übernehmen. **Abbrechen** lässt die aktive Kalibrierung unverändert.

> ![Fertigstellen unter Gerät konfigurieren ausgewählt](docs/images/ecomain-settings-finish.jpg)

#### Messwerte prüfen

Öffne die Einstellungen erneut, um das aktive Ergebnis zu prüfen. Hier gilt weiterhin die automatische Kalibrierung. Ihr typischer Fehler von **24 W** beruht auf den ursprünglichen **8 gültigen Tagen von 10**. Nach Änderungen an PV-Einstellungen oder Wechselrichterkanälen bleibt ein manuelles Ergebnis aktiv. Ein Hinweis empfiehlt dann eine erneute Kalibrierung.

> ![Automatische Kalibrierung mit 8 gültigen Tagen von 10, 5.400 W Referenzleistung bei geschätzten 6.000 W und 24 W typischem Fehler](docs/images/ecomain-solar-calibration-status.jpg)

Öffne die Geräteseite von **ecoSolarMonitor**, um die optimierbare Leistung abzulesen. Beide Kalibrierungsmethoden zeigen auch die Referenzleistung an.

> ![Alle 14 Messgrößen sowie 5.400 W Referenzleistung und 1.200 W optimierbare Leistung](docs/images/ecomain-solar-baseline-entities.jpg)

In beiden Kalibrierungsmodi sind die berechneten Sensoren **nicht verfügbar**, wenn ein aktueller Leistungswert oder ein gültiges Ergebnis fehlt. Bei **Manuelle Kalibrierung ausstehend** starte die Kalibrierung und übernimm das Ergebnis.

### Wirkleistung umrechnen oder eine zusätzliche Entität entfernen

Wähle unter **Nächste Aktion** die Option **Entität für Wirkleistung hinzufügen (Vorzeichenwechsel oder Absolutwert)**. Gib einen Namen ein, wähle **Invertieren** oder **Absolutwert** und dann die Quelle aus der Dropdown-Liste. Speichere die Auswahl.

> ![ecoMain: Absolute Value with main_l1_power_rt selected in the source dropdown](docs/images/ecomain-transform-source.jpg)

Zum Löschen wählst du **Zusätzliche Entität entfernen** und die gewünschte Entität. Wähle **Weiter** und sende das Formular ab. **Zurück** oder **Abbrechen** hebt die ausstehende Auswahl auf. Übernimm die Änderungen im Menü mit **Fertigstellen**.

> ![Die Liste der zu entfernenden Entitäten enthält L1 power magnitude](docs/images/ecomain-remove-entity.jpg)

### Benutzerdefinierte Formelentitäten

Erstelle Sensoren aus Messwerten, etwa die Differenz oder den Mittelwert zweier Wirkleistungswerte. Das folgende Beispiel erstellt einen eigenen Formelsensor. Für die integrierte [optimierbare Leistung](#solar-power) brauchst du keine Formel.

1. Aktiviere die benötigten Messgrößen unter **Messgrößen**, dann wähle **Formelentität hinzufügen**.
2. Gib unter **Einstellungen der Formelentität** einen Namen ein und wähle **Ergebnistyp / Einheit**.
3. Wähle unter **Quellentitäten auswählen** mindestens eine Quelle. Die Quellen sind nach Messgröße gruppiert; du kannst Gruppen kombinieren.
4. Gib unter **Formelausdruck** die Formel mit den angezeigten Variablen `a`, `b` usw. ein und prüfe die Ergebniseinheit.

Die Leistungswerte des ecoSolarMonitor findest du unter **Wirkleistung (W)**. Die kumulierte Energie und die Tageswerte für gestern und heute findest du unter **Wirkenergie (Kumuliert, Wh)**. Bestrahlungsstärke, Modultemperatur, Neigungswinkel und Performance Ratio haben eigene Gruppen. Die Optionen zeigen tatsächliche Namen und Einheiten, etwa `solar_today_actual_energy (Wh)`.

Prüfe nach der Quellenauswahl die Zuordnung der Variablen und gib den Ausdruck erneut ein, auch beim Bearbeiten. Für Ergebnisse ohne Einheit wähle **Zahl (Ohne Einheit)**.

> ![ecoMain: Extra Entities with Add Formula Entity selected](docs/images/ecomain-formula-add.jpg)

---

> ![Einstellungen der Formelentität mit dem Namen Solar power difference und Wirkleistung (W) als Ergebnistyp](docs/images/ecomain-formula-setup.jpg)

---

> ![ecoMain: Select Source Entities with estimated and actual ecoSolarMonitor power in W](docs/images/ecomain-solar-formula-sources.jpg)

---

> ![ecoMain: Custom formula max(a-b,0) with estimated power as a and actual power as b](docs/images/ecomain-formula-expression.jpg)

| Formel | Ergebnis für zwei Wirkleistungswerte |
| --- | --- |
| `max(a-b,0)` | a minus b; negative Ergebnisse werden zu 0 |
| `(a+b)/2` | Mittlere Wirkleistung von a und b |

- Unterstützt: `+`, `-`, `*`, `/`, Klammern, `abs`, `min`, `max` und `round`.
- Mit **Formelentität bearbeiten** änderst du Name, Quellen oder Formel. Für einen anderen Ergebnistyp oder eine andere Einheit erstelle eine neue Entität.
- Lösche Formeln mit **Zusätzliche Entität entfernen**, bevor du ihre Messgrößen abwählst.
- Fehlende Daten oder Berechnungsfehler machen das Ergebnis nicht verfügbar.

### Installationseinstellungen (lokale Firmware ab 139)

Öffne **Konfigurieren → Gerät konfigurieren** und wähle **Kanalkonfiguration** unter **Nächste Aktion**.

#### Kanalkonfiguration

1. Wähle unter **Gerät** ecoMain oder einen ausgewählten, online verfügbaren ecoSub.
2. Öffne **Kanal 1** bis **Kanal 10** und wähle die **Phase** (**L1, L2 oder L3**). Ab Firmware 140 erscheint auch **Stromwandler** (**30 A** oder **100 A**).
3. Wähle **Speichern** und anschließend im Menü **Fertigstellen**.

> ![Meter selection for Channel Configuration](docs/images/ecomain-channel-device.jpg)

---

> ![Kanal 1 des ecoMain mit Phase L1 und einem Stromwandler für 100 A](docs/images/ecomain-channel-configuration.jpg)

#### ecoSolarMonitor-Konfiguration

Diese Seite benötigt Firmware ab Version 140 und erscheint, sobald du **ecoSolarMonitor** auswählst.

1. Gib **Gesamtmaximalleistung bei STC** als ganze Zahl in **W** ein.
2. Trage unter **Temperaturkoeffizient von Pmax** den Wert aus dem Moduldatenblatt in **%/°C** mit höchstens drei Nachkommastellen ein.
3. Wähle die Wechselrichterkanäle **Kanal 1** bis **Kanal 10** in den Listen **ecoMain, ecoSub 1, ecoSub 2, ecoSub 3**.
4. Eine leere Liste löscht die Wechselrichterkanäle dieser Gruppe.
5. Wähle **Speichern** und anschließend im Menü **Fertigstellen**.

> ![ecoSolarMonitor mit 10.000 W, −0,35 %/°C und den ecoMain-Kanälen 1 bis 3](docs/images/ecomain-solar-configuration.jpg)

> **Kanal- und PV-Einstellungen gelten sofort nach dem Speichern. Mit Zurück oder Abbrechen kannst du sie nicht rückgängig machen.**

## Gerätenamen

Die Standardtitel der Integrationseinträge lauten:

- **Lokal:** `ecoMain <serial> (Local)`
- **Cloud:** `ecoMain <serial> (Cloud)`

Zum Beispiel: `ecoMain 12345678 (Local)` oder `ecoMain 12345678 (Cloud)`.

---

## Entitätsnamen und Bedeutung

Die Tabellen verbinden die Messbedeutung mit den tatsächlichen HA-Entitätsnamen. Kopiere für Automationen die vollständige `sensor.…`-ID von der HA-Entitätsseite. Zusätzliche Entitäten verwenden deinen bei der Konfiguration vergebenen Namen; du kannst sie auch in HA umbenennen.

### Messstellen und Entitätsnamen

ecoMain-/ecoSub-Namen bestehen aus Messstellenpräfix und Messgrößensuffix:

| Messstelle | Namenspräfix | Verfügbarkeit |
| --- | --- | --- |
| ecoMain-Phasen | `main_l1`, `main_l2`, `main_l3` | Nur lokal |
| ecoMain-Dreiphasensumme | `main_all` | Einige lokale Werte und Cloud |
| ecoMain-Kanäle | `main_ch1` … `main_ch10` | Lokal und Cloud |
| Ausgewählte ecoSub-Kanäle | `sub1_ch1` … `sub3_ch10` | Zehn je ecoSub; nur ausgewählte Geräte |

ecoSub hat keine eigenen L1/L2/L3-, Dreiphasensummen- oder Frequenzentitäten. „Kanäle“ umfasst unten die zehn ecoMain-Kanäle und jeweils zehn pro ausgewähltem ecoSub.

### Vollständiger lokaler Messwertkatalog (Modbus)

Firmware **136–138** unterstützt die ersten drei Messgrößen; **ab 139** sind alle zwölf verfügbar. Standardmäßig sind nur die ersten drei ausgewählt. Aktiviere weitere unter **Messgrößen**. Für nicht ausgewählte Messgrößen entstehen keine Sensoren.

| Messgröße | HA-Namenssuffix / vollständiger Name | Einheit | ecoMain-Phasen | ecoMain-Gesamtwert | Kanäle | Standardauswahl |
| --- | --- | --- | --- | --- | --- | --- |
| Wirkleistung | `power_rt` | W | ✓ | ✓ | ✓ | Ja |
| Wirkenergie Vorwärts | `energy_fwd_total` | Wh | ✓ | ✓ | ✓ | Ja |
| Wirkenergie Rückwärts | `energy_rev_total` | Wh | ✓ | ✓ | ✓ | Ja |
| Blindenergie Vorwärts | `reactive_energy_fwd_total` | varh | ✓ | ✓ | ✓ | Nein |
| Blindenergie Rückwärts | `reactive_energy_rev_total` | varh | ✓ | ✓ | ✓ | Nein |
| Scheinenergie | `apparent_energy_total` | VAh | ✓ | ✓ | ✓ | Nein |
| Scheinleistung | `apparent_power_rt` | VA | ✓ | ✓ | ✓ | Nein |
| Blindleistung | `reactive_power_rt` | var | ✓ | ✓ | ✓ | Nein |
| Spannung | `voltage_rt` | V | ✓ | — | ✓ | Nein |
| Strom | `current_rt` | A | ✓ | — | ✓ | Nein |
| Leistungsfaktor | `power_factor_rt` | Ohne Einheit | ✓ | — | ✓ | Nein |
| Frequenz | `main_frequency_rt` (vollständiger Name) | Hz | — | — | — | Nein; einmal am ecoMain |

Die Tabelle zeigt native Einheiten; HA kann sie entsprechend deinen Einstellungen zur Anzeige umrechnen.

Beispiele: `main_l1_power_rt` ist die ecoMain-Wirkleistung auf L1, `main_all_reactive_power_rt` die Dreiphasensumme der Blindleistung, `main_ch1_voltage_rt` die Spannung an ecoMain-Kanal 1 und `sub1_ch1_reactive_energy_fwd_total` die kumulierte Blindenergie vorwärts an ecoSub 1, Kanal 1.

#### Stromwandler-Richtung (CT)

Der CT-Pfeil zeigt vorwärts. `energy_fwd_total` zählt Wirkenergie vorwärts, `energy_rev_total` rückwärts. Blindenergie unterscheidet ebenfalls beide Richtungen. `_rt` bedeutet Momentanwert, `_total` kumulierter Wert.

<a id="solar-entities"></a>

### ecoSolarMonitor

ecoSolarMonitor gehört zum aktuellen ecoMain und bietet vierzehn Messgrößen. Die ersten fünf sind standardmäßig ausgewählt; gestrige/heutige und weitere Messgrößen kannst du bei Bedarf aktivieren.

| Messgröße | HA-Entitätsname | Einheit | Standardauswahl |
| --- | --- | --- | --- |
| Bestrahlungsstärke | `solar_irradiance` | W/m² | Ja |
| Neigungswinkel | `solar_tilt_angle` | ° | Ja |
| Modultemperatur | `solar_module_temperature` | °C | Ja |
| Tatsächliche Leistung | `solar_actual_power` | W | Ja |
| Geschätzte Leistung | `solar_estimated_power` | W | Ja |
| Performance Ratio | `solar_performance_ratio` | % | Nein |
| Kumulierte Tatsächliche Energie | `solar_actual_energy` | Wh | Nein |
| Kumulierte Geschätzte Energie | `solar_estimated_energy` | Wh | Nein |
| Performance Ratio Gestern | `solar_yesterday_performance_ratio` | % | Nein |
| Geschätzte Energie Gestern | `solar_yesterday_estimated_energy` | Wh | Nein |
| Tatsächliche Energie Gestern | `solar_yesterday_actual_energy` | Wh | Nein |
| Performance Ratio Heute | `solar_today_performance_ratio` | % | Nein |
| Geschätzte Energie Heute | `solar_today_estimated_energy` | Wh | Nein |
| Tatsächliche Energie Heute | `solar_today_actual_energy` | Wh | Nein |

Die heutige Energie beginnt jeden Tag neu zu zählen. Gestrige Energie und gestrige Performance Ratio zeigen die Daten des Vortags.

> ![ecoSolarMonitor: All fourteen enabled readings with names and units](docs/images/ecomain-solar-entities-all.jpg)

Alle drei [Berechnungsmethoden](#solar-power) ergänzen die 14 Messgrößen um `solar_optimizable_power` (W). **Automatische Kalibrierung** und **Manuelle Kalibrierung** verwenden denselben Sensor `solar_baseline_power` (W) für die Referenzleistung.

### Vollständiger Cloud-Messwertkatalog

**Wirkleistung** und **Wirkenergie (Kumuliert Und Minuteninkrement)** sind standardmäßig ausgewählt. Sie gelten für die ecoMain-Summe und die Kanäle ausgewählter Geräte, ohne Phasenwerte.

| Messgröße | Bedeutung | HA-Namenssuffix | Einheit |
| --- | --- | --- | --- |
| Wirkleistung | Mittlere Wirkleistung einer Minute | `power_avg_1m` | W |
| Wirkenergie (Kumuliert Und Minuteninkrement) | Wirkenergiezuwachs einer Minute | `energy_total_1m` | Wh |
| Wirkenergie (Kumuliert Und Minuteninkrement) | Geschätzte kumulierte Wirkenergie | `energy_accumulated` | Wh |

Die ecoMain-Summen heißen etwa `main_all_power_avg_1m`, `main_all_energy_total_1m` und `main_all_energy_accumulated`. Ersetze für Kanäle das Präfix durch `main_ch1` oder `sub1_ch1`.

Wähle für das Energie-Dashboard die kumulierte Entität `energy_accumulated` statt des Minuteninkrements `energy_total_1m`. Der Cloud-Gesamtwert ist eine Schätzung; Verbindungsabbrüche oder Neustarts können zu Abweichungen führen.

### ecoPlug-Entitäten

Jede Steckdose bietet drei feste Cloud-Entitäten:

| Bedeutung | HA-Entitätsname | Einheit |
| --- | --- | --- |
| Steckdosenschalter | Verwendet den Gerätenamen der Steckdose | — |
| Wirkleistung | `power_rt` | W |
| Kumulierte Wirkenergie | `energy_total` | kWh |

ecoPlug verwendet kWh, ecoMain Wh.

### Zusätzliche ecoMain-Entitäten

Diese Entitäten werden für lokale oder Cloud-ecoMain manuell konfiguriert:

| Operation | Quellen und Ergebnis |
| --- | --- |
| Invertieren | Eine Wirkleistungsquelle, Ergebnis `-a` |
| Absolutwert | Eine Wirkleistungsquelle, Ergebnis `abs(a)` |
| Summe | Summe mehrerer gleichartiger Wirkleistungs- oder kumulierter Wirkenergiequellen |
| Durchschnitt | Mittelwert mehrerer gleichartiger Wirkleistungs- oder kumulierter Wirkenergiequellen |
| Eigene Formel | Aktivierte, unterstützte Messwerte; verschiedene Typen sind kombinierbar, Einheiten selbst prüfen |

Formeln bieten Ergebnistypen für Leistung, Energie, Spannung, Strom, Leistungsfaktor, Frequenz und Zahlen ohne Einheit. Wähle Typ und Einheit passend zur Berechnung. Einrichtung und Ausdrucksregeln stehen oben unter „Benutzerdefinierte Formelentitäten“.

---

## FAQ / Fehlerbehebung

### F1: ecoMain erscheint nicht unter „Gefunden“

Prüfe, ob ecoMain und HA im selben Subnetz / VLAN liegen und Router oder Firewall Multicast / mDNS zwischen den relevanten Schnittstellen zulassen. Nutze andernfalls **Manuelle Einrichtung (Lokal)** mit IP und Seriennummer.

### F2: Keine kompatiblen Geräte gefunden

- **Lokal:** Stromversorgung und LAN prüfen; bei fehlgeschlagener Erkennung **Manuelle Einrichtung (Lokal)** versuchen.
- **Cloud:** prüfen, ob ecoMain mit dem aktuellen enecess-App-Konto verknüpft ist.

### F3: Verbindung zum Gerät nicht möglich

Prüfe IP / Hostname, Netzwerk und Firewall. HA muss **TCP-Port 502** erreichen. Bei einem Geräteneustart später erneut versuchen; Firmware unter **136** zuerst mit offiziellen Werkzeugen aktualisieren.

### F4: Welche Firmware ist lokal erforderlich?

Mindestens **136**. Weitere Messgrößen und Installationsfunktionen stehen in der Firmwareübersicht am Anfang. Nutze die offiziellen enecess-Werkzeuge oder die App zum Aktualisieren; bei Fragen helfen Installationsbetrieb oder offizieller Support.

### F5: Keine Verbindung zum Cloud-Dienst

Prüfe Internet und DNS von Home Assistant. Ist die enecess-Cloud vorübergehend nicht verfügbar, versuche es später erneut.

### F6: Benutzername oder Passwort ungültig

Verwende dieselben Zugangsdaten wie in der enecess-App und teste die Anmeldung dort. Stelle das Konto gegebenenfalls in der App wieder her oder setze das Passwort zurück und trage es anschließend in der Integration ein.

### F7: Gerät bereits konfiguriert

Derselbe ecoMain kann nicht zweimal mit demselben Verbindungsweg hinzugefügt werden. Suche unter **Einstellungen → Geräte & Dienste** den bestehenden Eintrag und öffne **Konfigurieren**. Für einen anderen ecoMain oder Verbindungsweg entferne ihn und füge ihn neu hinzu.

### F8: Was lässt sich nachträglich ändern?

Bei ecoMain: Untergeräte, Messgrößen, zusätzliche Entitäten und lokale Installationseinstellungen. Bei ecoPlug: Steckdosenauswahl. Siehe „Konfiguration und Optionen“. Ein anderer Gerätetyp, Verbindungsweg oder ecoMain erfordert erneutes Hinzufügen.

### F9: Ein Eintrag funktioniert nach einem Update nicht mehr

Lies die Versionshinweise und befolge die Upgrade-Anleitung. Falls eine neue Einrichtung nötig ist, entferne den alten Eintrag und füge ihn erneut hinzu.

### F10: Warum fehlen Untergeräte oder Kanäle?

Prüfe Stromversorgung und Verkabelung. Wähle unter **Konfigurieren** Geräte und benötigte **Messgrößen**, dann **Fertigstellen**.

Neue Untergeräte müssen online sein. Bereits ausgewählte Geräte bleiben offline erhalten, ihre Sensoren sind nicht verfügbar. Entferne abhängige zusätzliche Entitäten vor dem Abwählen von Geräten oder Messgrößen.

### F11: Warum sind Werte null oder negativ?

- **CT-Richtung:** Pfeil mit der gewünschten Stromrichtung vergleichen; ein umgekehrter CT kann negative Leistung oder steigende Rückwärtsenergie verursachen.
- **Keine Last:** Ohne Verbrauch bleiben Leistung und Energieänderungen nahe null.
- **Cloud-Verzögerung:** Minutenmittelwerte und Minutenenergie ändern sich langsamer als lokale Werte.

`*_energy_fwd_total` zählt Energie vorwärts, `*_energy_rev_total` rückwärts.

### F12: Warum fehlen L1/L2/L3 in der Cloud?

Phasenmessungen gibt es nur lokal. Die Cloud liefert ecoMain-Summe und Kanäle mit Minutenmittelwerten der Leistung, Minutenenergiezuwächsen und geschätzter kumulierter Energie. Die Namen stehen im Cloud-Katalog oben.

### F13: Wie oft werden Daten aktualisiert?

Lokale ecoMain-Daten werden standardmäßig alle **5 Sekunden** abgefragt. Unter **Konfigurieren → Gerät konfigurieren → Modbus-Abfrageintervall** kannst du **1, 5, 10, 30 oder 60 Sekunden** wählen. Cloud-Daten aktualisieren sich etwa alle **60 Sekunden**. Cloud-Leistung und -Energie beruhen selbst auf Minutenwerten und ändern sich daher langsamer.

### F14: Wie werden Cloud-Zugangsdaten gespeichert?

Die Zugangsdaten liegen für spätere Verbindungen in der Home-Assistant-Konfiguration. Schütze HA und seine Sicherungen; entferne den Eintrag, wenn du keinen Cloud-Zugriff mehr brauchst.

---

## Support / Rückmeldungen

Füge einer Problemmeldung HA-Protokolle, Verbindungsart (lokal automatisch / lokal manuell / Cloud), ecoMain-/ecoSub-Modell, Installation, Netzwerkumgebung und die genaue Fehlermeldung der Oberfläche bei.
