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

> ![ecoMain: Extra Entities with Finish selected](docs/images/ecomain-solar-finish.jpg)

---

> ![Home Assistant: Name and assign cloud ecoMain and ecoSub to areas](docs/images/ecomain-cloud-accomplish.jpg)

---

## ecoPlug über die Cloud einrichten

ecoPlug unterstützt **nur die enecess-Cloud**, ohne lokale Einrichtung oder zusätzliche Entitäten.

1. Öffne **Einstellungen → Geräte & Dienste → Integration hinzufügen** und wähle **enecess**. Wenn Home Assistant erkannte Geräte auflistet, wähle **Set up another instance of enecess**.
2. Wähle unter **Gerätetyp** die Option **ecoPlug** und sende das Formular ab.
3. Gib Benutzername und Passwort der enecess-App ein. Lass **Weiter** ausgewählt und sende das Formular ab.
4. Markiere unter **Hinzuzufügende Steckdosen auswählen** mindestens eine Steckdose. Jeder Eintrag zeigt die Seriennummer und, falls vergeben, den Namen.
5. Wähle **Speichern** und sende das Formular ab. Home Assistant erstellt für dieses Konto einen ecoPlug-Eintrag mit allen ausgewählten Steckdosen.
6. Öffne für Änderungen **Einstellungen → Geräte & Dienste → enecess → Konfigurieren** beim ecoPlug-Eintrag. Markiere unter **ecoPlug anpassen → Steckdosen auswählen, die bleiben sollen** mindestens eine Steckdose. Wähle **Speichern** und sende das Formular ab. Abgewählte Steckdosen werden aus der Integration entfernt.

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

Jede ausgewählte Steckdose bietet:

- Einen **Schalter** zum Ein- und Ausschalten über die Cloud.
- `power_rt`: Wirkleistung in **W**.
- `energy_total`: kumulierte Wirkenergie in **kWh**.

Die Daten aktualisieren sich etwa alle **60 Sekunden**. Nach erfolgreichem Schalten erscheint der Zielstatus sofort; spätere Cloud-Daten bestimmen den aktuellen Status.

> ![Desk lamp switched on with energy_total at 1.400 kWh and power_rt at 15.000 W](docs/images/ecoplug-entities.jpg)

---

## Konfiguration und Optionen

### Bestehenden Eintrag bearbeiten

Öffne **Einstellungen → Geräte & Dienste → enecess** und klicke neben dem Eintrag auf das Zahnrad **Konfigurieren**.

> ![Home Assistant: Configure gear next to the local ecoMain entry](docs/images/ecomain-integration-entry.jpg)

- Bei ecoMain kannst du die ausgewählten ecoSub-Geräte, Messgrößen und zusätzlichen Entitäten ändern. Bei lokaler Verbindung sind je nach Firmware auch Installationseinstellungen und ecoSolarMonitor verfügbar.
- Wähle für einen lokalen ecoMain-Eintrag unter **Gerät konfigurieren → Modbus-Abfrageintervall** einen der Werte **1, 5, 10, 30 oder 60 Sekunden**. Das Feld zeigt den gespeicherten Wert an. Ist kein Wert gespeichert, sind **5 Sekunden** voreingestellt. Wähle unter **Nächste Aktion** den Eintrag **Fertigstellen**, um die Änderung zu übernehmen.
- ecoPlug: ausgewählte Steckdosen ändern.
- Für einen anderen Gerätetyp, einen anderen ecoMain oder einen Wechsel zwischen lokaler Verbindung und Cloud legst du einen neuen Eintrag an.

Messgrößen von ecoSolarMonitor zu einem bestehenden lokalen Eintrag hinzufügen oder ändern:

1. Wähle unter **Gerät konfigurieren → Hinzuzufügende Slaves auswählen** **ecoSolarMonitor** und die gewünschten ecoSub, dann **Messgrößen**.
2. Wähle insgesamt mindestens eine Messgröße aus **ecoSolarMonitor** und **ecoMain / ecoSub**. Eine Gruppe darf leer bleiben. Wähle **Speichern** und sende das Formular ab.
3. Öffne bei Bedarf **Kanalkonfiguration** oder **ecoSolarMonitor-Konfiguration**. Wähle anschließend im Menü **Fertigstellen**.

> ![Modbus polling interval options in seconds](docs/images/ecomain-polling-interval.jpg)

### Messgrößen

Wähle die Messgrößen nach dem Hinzufügen der Geräte. Klicke zum Ändern beim Eintrag auf **Konfigurieren**. Wähle unter **Nächste Aktion** die Option **Messgrößen** und sende das Formular ab.

- Die Messgrößen für **ecoSolarMonitor** und **ecoMain / ecoSub** werden getrennt ausgewählt. Insgesamt muss mindestens eine Messgröße bleiben; es können ausschließlich ecoSolarMonitor-Messgrößen ausgewählt werden.
- Wähle **Speichern** und sende das Formular ab. Nimm bei Bedarf weitere Einstellungen vor. Bestätige zum Abschluss **Fertigstellen**.
- Passe vor dem Abwählen eines Geräts oder Messwerts die betreffenden Formeln an und entferne andere davon abhängige zusätzliche Entitäten.
- Bevor du ecoSolarMonitor oder eine der beiden Leistungsmessungen abwählst, stelle die [optimierbare Leistung](#solar-power) auf **Aus** und speichere die Änderung. Hast du nur Solarwerte ausgewählt, aktiviere und speichere mindestens eine Messgröße unter **ecoMain / ecoSub**, bevor du den ecoSolarMonitor abwählst.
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

Die Entitätstabellen unten zeigen die verfügbaren Phasen, Gesamtwerte und Kanäle. Für ecoMain bietet die Cloud nur **Wirkleistung** und **Wirkenergie (Kumuliert Und Minuteninkrement)**, beide standardmäßig ausgewählt. ecoPlug hat feste Entitäten für den Schalter, die Wirkleistung und die kumulierte Wirkenergie.

<a id="solar-power"></a>

### Optimierbare Leistung des ecoSolarMonitor

Die optimierbare Leistung zeigt in Watt, wie weit die tatsächliche Leistung unter dem Vergleichswert liegt. Die Voreinstellung ist **Aus**. Du benötigst einen lokalen ecoMain mit Firmware **ab 140** und ausgewähltem **ecoSolarMonitor**.

Die **Referenzleistung** ist die anhand früherer Erzeugungsdaten korrigierte aktuelle Schätzung. Sie gibt an, welche Leistung du unter den aktuellen Bedingungen normalerweise erwarten kannst.

| Berechnungsmethode | Optimierbare Leistung | Kalibrierung |
| --- | --- | --- |
| **Direkte Berechnung** | Geschätzte Leistung − tatsächliche Leistung | Keine Kalibrierung oder Verlaufsdaten erforderlich. |
| **Automatische Kalibrierung** | Referenzleistung − tatsächliche Leistung | Beim Aktivieren oder Neuladen der Integration und täglich um **00:10** Uhr Ortszeit versucht Home Assistant eine Kalibrierung. Bei unveränderten Verlaufseinstellungen läuft das Ergebnis erst nach sieben Tagen ohne erfolgreiche Aktualisierung ab. |
| **Manuelle Kalibrierung** | Referenzleistung − tatsächliche Leistung | Das übernommene Ergebnis wird nicht automatisch aktualisiert und läuft nicht ab. Die Referenzleistung folgt weiterhin der aktuellen Schätzung. |

Bei allen drei Methoden zählt eine negative tatsächliche Leistung als **0 W**. Erreicht oder übersteigt die tatsächliche Leistung den Vergleichswert, beträgt die optimierbare Leistung **0 W**.

Um 13:00 Uhr beträgt die tatsächliche Leistung 4.200 W. Aus der Schätzung von 6.000 W ergibt sich direkt eine Differenz von **1.800 W**. Bei einer Referenzleistung von 5.400 W endet die grüne Kurve bei **1.200 W**. Die Spitze gegen 10:00 Uhr zeigt einen kurzen Einbruch der tatsächlichen Leistung.

> ![Dashboard comparing estimated, baseline, actual and optimizable power in watts](docs/images/ecomain-solar-power-comparison.jpg)

#### Berechnung einrichten

1. Öffne nach der Einrichtung **Konfigurieren** beim lokalen ecoMain-Eintrag. Wähle unter **Messgrößen** für ecoSolarMonitor **Geschätzte Leistung** und **Tatsächliche Leistung** aus und speichere die Auswahl.
2. Wähle unter **Nächste Aktion** die Option **Optimierbare Leistung des ecoSolarMonitor** und sende das Formular ab. Wähle unter **Berechnungsmethode** eine der drei oben beschriebenen Methoden.

> ![ecoSolarMonitor Optimizable Power selected under Next Action](docs/images/ecomain-configuration-actions.jpg)

---

> ![Direct Calculation selected with Current status still Off and history settings visible](docs/images/ecomain-solar-direct.jpg)

---

> ![Automatic Calibration selected while Current status still shows Off](docs/images/ecomain-solar-calibration.jpg)

Wenn du die Leistungswerte gerade aktiviert hast, schließe die Einrichtung ab, damit Home Assistant sie aufzeichnet. Für eine neue Kalibrierung brauchst du meist mindestens drei Tage mit verwertbaren Erzeugungsdaten. Bis dahin kannst du **Direkte Berechnung** wählen.

Wähle unter **Verlaufszeitraum** das Systemmaximum oder einen kürzeren Zeitraum von **3, 7 oder 14 Tagen**. Die Kalibrierung nutzt Wertepaare aus denselben Fünf-Minuten-Intervallen vor dem heutigen Tagesbeginn in der Zeitzone von Home Assistant.

Mit **Startzeit** schließt du ältere Daten aus. **Startzeit beim Speichern löschen** hebt die Grenze auf. Änderst du Zeitraum oder Startzeit, wird das automatische Ergebnis verworfen und neu berechnet. Im manuellen Modus gilt die Änderung erst für den nächsten Durchlauf.

> ![History Period with 3 days, 7 days and the 10-day system maximum](docs/images/ecomain-solar-history-period.jpg)

#### Einstellungen speichern oder manuelle Kalibrierung prüfen

- Wähle **Speichern** und sende das Formular ab. Beim Wechsel zur manuellen Kalibrierung bleibt ein gültiges automatisches Ergebnis erhalten. Andernfalls wird das letzte manuelle Ergebnis wiederhergestellt, falls vorhanden. Dazu ist kein Verlauf nötig.
- Wähle für die Vorschau **Manuelle Kalibrierung** und unter **Aktion** die Option **Kalibrierung starten**. Sende das Formular ab. Du musst vorher nicht speichern. Im Beispiel ist das Systemmaximum von **10 Tagen** ausgewählt.

> ![Manual Calibration with a 10-day history period and Run Calibration selected](docs/images/ecomain-solar-calibration-save.jpg)

Ohne bisheriges Ergebnis zeigt die Vorschau nur die neuen Werte. Die folgende Vorschau stammt aus einem anderen Durchlauf über **7 Tage**. **Typischer Fehler** zeigt den Median der absoluten Abweichungen zwischen Referenzleistung und tatsächlicher Leistung. Für dieselben **6 gültigen Tage** beträgt er **60 W** bei der aktuellen und **12 W** bei der neuen Kalibrierung. Sinkt die Referenzleistung stark, prüfe, ob Verschattung oder eine Leistungsbegrenzung vorlag.

> ![Calibration Result with baseline changes of −120 W, −60 W and +60 W and Use This Result selected](docs/images/ecomain-solar-calibration-result.jpg)

Wähle **Dieses Ergebnis verwenden**, um das Ergebnis zu übernehmen, oder **Zurück**, um die Eingaben zu ändern. Bestätige anschließend deine Auswahl. Schlägt ein weiterer Versuch fehl, bleibt deine bisherige Auswahl erhalten.

Nach **Speichern** oder **Dieses Ergebnis verwenden** ist unter **Gerät konfigurieren** bereits **Fertigstellen** ausgewählt. Sende das Formular ab, um die Änderung zu übernehmen. **Abbrechen** lässt die aktive Kalibrierung unverändert.

> ![Finish selected in Setup Device](docs/images/ecomain-settings-finish.jpg)

#### Messwerte prüfen

Öffne die Einstellungen erneut, um die aktive Methode zu prüfen. Die automatische Kalibrierung im Beispiel nutzt **8 gültige Tage von 10**. Der typische Fehler von **24 W** bezieht sich auf einen anderen Zeitraum als die manuelle 7-Tage-Vorschau.

Änderst du über die Integration die Photovoltaikeinstellungen oder Wechselrichterkanäle, wird die **Startzeit** auf den Änderungszeitpunkt gesetzt. Die automatische Kalibrierung beginnt mit neuen Daten. Im manuellen Modus bleibt das Ergebnis aktiv und du erhältst einen Hinweis zur erneuten Kalibrierung.

> ![Automatic Calibration with 8 valid days out of 10, a 5,400 W baseline at 6,000 W estimated and 24 W typical error](docs/images/ecomain-solar-calibration-status.jpg)

Auf der Geräteseite von **ecoSolarMonitor** ergänzt **Direkte Berechnung** nur die optimierbare Leistung. Bei den Optionen **Automatische Kalibrierung** und **Manuelle Kalibrierung** siehst du zusätzlich die Referenzleistung.

> ![All 14 device readings plus 5,400 W baseline power and 1,200 W optimizable power](docs/images/ecomain-solar-baseline-entities.jpg)

Fehlt die geschätzte oder die tatsächliche Leistung, sind die berechneten Sensoren **nicht verfügbar**. Für die automatische und manuelle Kalibrierung ist außerdem ein gültiges Ergebnis nötig. Bei **Manuelle Kalibrierung ausstehend** starte die Kalibrierung und übernimm das Ergebnis.

### Wirkleistung umrechnen oder eine zusätzliche Entität entfernen

Wähle unter **Nächste Aktion** die Option **Entität für Wirkleistung hinzufügen (Vorzeichenwechsel oder Absolutwert)**. Gib einen Namen ein, wähle **Invertieren** oder **Absolutwert** und dann die Quelle aus der Dropdown-Liste. Speichere die Auswahl.

> ![ecoMain: Absolute Value with main_l1_power_rt selected in the source dropdown](docs/images/ecomain-transform-source.jpg)

Zum Löschen wählst du **Zusätzliche Entität entfernen** und die gewünschte Entität. Wähle **Weiter** und sende das Formular ab. **Zurück** oder **Abbrechen** hebt die ausstehende Auswahl auf. Übernimm die Änderungen im Menü mit **Fertigstellen**.

> ![Remove Extra Entity dropdown listing L1 power magnitude](docs/images/ecomain-remove-entity.jpg)

### Benutzerdefinierte Formelentitäten

Formelsensoren erscheinen unter **ecoMain**. Als Quellen kannst du aktivierte Messgrößen verwenden. Referenzleistung, optimierbare Leistung und zusätzliche Entitäten stehen dafür nicht zur Verfügung. Für die integrierte [optimierbare Leistung](#solar-power) brauchst du keine Formel.

1. Aktiviere die benötigten Messgrößen unter **Messgrößen**, dann wähle **Formelentität hinzufügen**.
2. Gib unter **Einstellungen der Formelentität** einen Namen ein und wähle **Ergebnistyp / Einheit**. Die Auswahl hängt von den aktivierten Messgrößen ab.
3. Wähle unter **Quellentitäten auswählen** mindestens eine Quelle. Die Quellen sind nach Messgröße gruppiert; du kannst Gruppen kombinieren.
4. Gib den **Formelausdruck** mit den angezeigten Variablen (`a`, `b` usw.) ein. Prüfe die Einheit, wähle **Speichern** und sende das Formular ab. Bestätige im Menü **Fertigstellen**.

Unter **Wirkleistung (W)** stehen die geschätzte und die tatsächliche Leistung des ecoSolarMonitor als Formelquellen zur Verfügung. **Wirkenergie (Kumuliert, Wh)** enthält die kumulierte Energie und die Tageswerte für gestern und heute, etwa `solar_today_actual_energy (Wh)`. Bestrahlungsstärke, Modultemperatur, Neigungswinkel und Performance Ratio haben eigene Gruppen.

Prüfe nach der Quellenauswahl die Zuordnung der Variablen und gib den Ausdruck erneut ein, auch beim Bearbeiten. Für Ergebnisse ohne Einheit wähle **Zahl (Ohne Einheit)**.

> ![ecoMain: Extra Entities with Add Formula Entity selected](docs/images/ecomain-formula-add.jpg)

---

> ![Formula Entity Settings with Solar power difference and Active Power (W)](docs/images/ecomain-formula-setup.jpg)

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
- Bevor du eine Messgröße deaktivierst, ändere die Quellen der Formel oder lösche sie über **Zusätzliche Entität entfernen**.
- Fehlende Daten oder Berechnungsfehler machen das Ergebnis nicht verfügbar.

### Installationseinstellungen (lokale Firmware ab 139)

Klicke beim lokalen ecoMain-Eintrag auf **Konfigurieren**. Die Installationseinstellungen findest du auf der Seite **Gerät konfigurieren** unter **Nächste Aktion**.

#### Kanalkonfiguration

1. Wähle **Kanalkonfiguration** und sende das Formular ab. Wähle unter **Gerät** ecoMain oder einen ausgewählten, online verfügbaren ecoSub und bestätige **Weiter**.
2. Öffne **Kanal 1** bis **Kanal 10** und wähle die **Phase** (**L1, L2 oder L3**). Ab Firmware 140 erscheint auch **Stromwandler** (**30 A** oder **100 A**).
3. Wähle **Speichern** und anschließend im Menü **Fertigstellen**.

> ![Meter selection for Channel Configuration](docs/images/ecomain-channel-device.jpg)

---

> ![ecoMain Channel 1 set to phase L1 with a 100 A current transformer](docs/images/ecomain-channel-configuration.jpg)

#### ecoSolarMonitor-Konfiguration

Ab Firmware **140** und bei ausgewähltem **ecoSolarMonitor** wählst du **ecoSolarMonitor-Konfiguration** und sendest das Formular ab.

1. Gib **Gesamtmaximalleistung bei STC** als ganze Zahl in **W** ein.
2. Trage unter **Temperaturkoeffizient von Pmax** den Wert aus dem Moduldatenblatt in **%/°C** mit höchstens drei Nachkommastellen ein.
3. Wähle bei **ecoMain** und jedem angezeigten **ecoSub** nur die Kanäle aus, die den Wechselrichterausgang messen (**Kanal 1** bis **Kanal 10**).
4. Eine leere Liste hebt die Kanalauswahl für diesen Zähler auf. Nicht aufgeführte Zähler behalten ihre Einstellungen.
5. Wähle **Speichern** und anschließend im Menü **Fertigstellen**.

> ![ecoSolarMonitor set to 10,000 W and −0.35 %/°C with ecoMain channels 1–3 selected](docs/images/ecomain-solar-configuration.jpg)

> **Kanal- und PV-Einstellungen gelten sofort nach dem Speichern. Mit Zurück oder Abbrechen kannst du sie nicht rückgängig machen.**

## Namen der Integrationseinträge

Home Assistant verwendet standardmäßig die folgenden Namen für enecess-Einträge.

- **Lokal:** `ecoMain <serial> (Local)`
- **Cloud:** `ecoMain <serial> (Cloud)`
- **ecoPlug** — `ecoPlug (<Benutzername>)`

Zum Beispiel: `ecoMain 12345678 (Local)` oder `ecoMain 12345678 (Cloud)`.

---

## Entitätsnamen und Bedeutung

Kopiere für Automatisierungen die vollständige Entitäts-ID von der Entitätsseite in Home Assistant. Sie beginnt bei Sensoren mit `sensor.` und bei ecoPlug-Schaltern mit `switch.`. Zusätzliche Entitäten erhalten den bei der Einrichtung vergebenen Namen und lassen sich später umbenennen.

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

Firmware **136–138** unterstützt Wirkleistung sowie Wirkenergie vorwärts und rückwärts. Diese drei Messgrößen sind standardmäßig ausgewählt. Ab Firmware **139** kannst du unter **Messgrößen** alle zwölf Typen aktivieren.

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
- Prüfe bei einer Cloud-Verbindung, ob der gewünschte ecoMain oder ecoPlug mit dem verwendeten enecess-Konto verknüpft ist.

### F3: Verbindung zum Gerät nicht möglich

Prüfe IP / Hostname, Netzwerk und Firewall. HA muss **TCP-Port 502** erreichen. Bei einem Geräteneustart später erneut versuchen; Firmware unter **136** zuerst mit offiziellen Werkzeugen aktualisieren.

### F4: Welche Firmware ist lokal erforderlich?

Mindestens **136**. Weitere Messgrößen und Installationsfunktionen stehen in der Firmwareübersicht am Anfang. Nutze die offiziellen enecess-Werkzeuge oder die App zum Aktualisieren; bei Fragen helfen Installationsbetrieb oder offizieller Support.

### F5: Verbindung zum Cloud-Dienst fehlgeschlagen

Prüfe Internet und DNS von Home Assistant. Ist die enecess-Cloud vorübergehend nicht verfügbar, versuche es später erneut.

### F6: Ungültiger Benutzername oder Passwort

Verwende dieselben Zugangsdaten wie in der enecess-App und teste die Anmeldung dort. Stelle das Konto gegebenenfalls in der App wieder her oder setze das Passwort zurück und trage es anschließend in der Integration ein.

### F7: Dieses Gerät wurde bereits konfiguriert

Pro ecoMain kannst du einen lokalen Eintrag und einen Cloud-Eintrag anlegen. Automatische Erkennung und manuelle Einrichtung zählen beide als lokale Verbindung. Weitere ecoPlug-Steckdosen desselben Kontos fügst du über **Konfigurieren** beim vorhandenen ecoPlug-Eintrag hinzu.

### F8: Was lässt sich nachträglich ändern?

Bei ecoMain kannst du die ausgewählten ecoSub-Geräte, Messgrößen und zusätzlichen Entitäten ändern. Mit lokaler Verbindung und passender Firmware kannst du auch Kanäle und ecoSolarMonitor konfigurieren. Bei ecoPlug kannst du Steckdosen desselben Kontos hinzufügen oder entfernen.

### F9: Ein Eintrag funktioniert nach einem Update nicht mehr

Prüfe die Upgrade-Hinweise der jeweiligen Version. Wenn Home Assistant eine erneute Anmeldung verlangt, verwende dasselbe enecess-Konto wie für den bestehenden Eintrag.

### F10: Warum fehlen Untergeräte oder Kanäle?

Prüfe Stromversorgung und Verkabelung. Wähle unter **Konfigurieren** Geräte und benötigte **Messgrößen**, dann **Fertigstellen**.

Die lokale Erkennung findet nur Geräte, die online sind. Bereits ausgewählte Geräte bleiben auch offline ausgewählt. Ihre Sensoren sind dann nicht verfügbar. Entferne abhängige zusätzliche Entitäten, bevor du Geräte oder Messgrößen abwählst.

### F11: Warum sind Werte null oder negativ?

- **CT-Richtung:** Pfeil mit der gewünschten Stromrichtung vergleichen; ein umgekehrter CT kann negative Leistung oder steigende Rückwärtsenergie verursachen.
- **Keine Last:** Ohne Verbrauch bleiben Leistung und Energieänderungen nahe null.
- In der Cloud meldet ecoMain die mittlere Leistung pro Minute. Kurze Änderungen fallen im Mittelwert weniger auf.

`*_energy_fwd_total` zählt Energie vorwärts, `*_energy_rev_total` rückwärts.

### F12: Warum fehlen L1/L2/L3 in der Cloud?

Phasenmessungen gibt es nur lokal. Die Cloud liefert ecoMain-Summe und Kanäle mit Minutenmittelwerten der Leistung, Minutenenergiezuwächsen und geschätzter kumulierter Energie. Die Namen stehen im Cloud-Katalog oben.

### F13: Wie oft werden Daten aktualisiert?

Der lokale ecoMain wird standardmäßig alle **5 Sekunden** abgefragt. Unter **Modbus-Abfrageintervall** kannst du **1, 5, 10, 30 oder 60 Sekunden** wählen. Über die Cloud werden ecoMain und ecoPlug etwa alle **60 Sekunden** aktualisiert. ecoMain liefert Minutenmittelwerte der Leistung und Energiezuwächse pro Minute, ecoPlug die aktuelle Leistung und die kumulierte Energie.

### F14: Wie werden Cloud-Zugangsdaten gespeichert?

Die Zugangsdaten liegen für spätere Verbindungen in der Home-Assistant-Konfiguration. Schütze HA und seine Sicherungen; entferne den Eintrag, wenn du keinen Cloud-Zugriff mehr brauchst.

---

## Support / Rückmeldungen

Füge einer Problemmeldung HA-Protokolle, Verbindungsart (lokal automatisch / lokal manuell / Cloud), ecoMain-/ecoSub-Modell, Installation, Netzwerkumgebung und die genaue Fehlermeldung der Oberfläche bei.
