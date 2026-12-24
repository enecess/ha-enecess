# Integracja enecess dla Home Assistant

[English](README.md) • [Deutsch](README.de.md) • [Français](README.fr.md) • [中文](README.zh-CN.md) • [Italiano](README.it.md)

To repozytorium udostępnia niestandardową integrację Home Assistant (HA) dla produktów marki **enecess**.

> **Wymagana wersja Home Assistant: 2025.12.5 lub nowsza.**

## Obsługiwane urządzenia

- **ecoMain**: lokalne Modbus TCP (wykrywanie automatyczne lub konfiguracja ręczna) i chmura enecess.
- **ecoSolarMonitor** działa tylko lokalnie. Dodaj go z listy urządzeń podrzędnych odpowiedniego ecoMain. Przykład [mocy możliwej do optymalizacji](#solar-power) pokazuje porównanie mocy szacowanej, bazowej i rzeczywistej.
- **ecoPlug**: tylko chmura enecess. Możesz wybrać kilka gniazdek z jednego konta, a później zmienić wybór przez **Konfiguruj**.

Lokalne funkcje ecoMain według wersji oprogramowania:

- **136–138**: moc czynna oraz energia czynna w kierunku zgodnym i przeciwnym.
- **Od 139**: dziewięć dodatkowych rodzajów pomiarów i ustawienia faz w sekcji **Konfiguracja kanałów**.
- **Od 140**: ustawienia przekładnika prądowego dla każdego kanału oraz obsługa ecoSolarMonitor i jego ustawień PV.

Oprogramowanie starsze niż 136 nie obsługuje połączenia lokalnego; zaktualizuj je oficjalnymi narzędziami. Gdy ecoSub lub ecoSolarMonitor jest offline, jego czujniki są niedostępne. Pozostałe urządzenia nadal się aktualizują, a wybór zostaje zachowany. Po aktualizacji oprogramowania przeładuj integrację.

---

## Instalacja

**Home Assistant 2026.11 lub nowszy:** Znajdź **enecess** w **Settings → Marketplace → Browse**, wybierz **Install** i uruchom ponownie, jeśli pojawi się prośba ([oficjalny przewodnik](https://www.home-assistant.io/integrations/marketplace/)).

> ![Home Assistant Marketplace: enecess under Available on the Browse tab](docs/images/ha-marketplace-search.jpg)

**Home Assistant 2026.10 lub starszy:** Integracja znajduje się na **domyślnej liście repozytoriów HACS**. Aby ją zainstalować, wyszukaj **enecess** bezpośrednio w HACS.

### 1) Zainstaluj HACS (jeśli nie jest jeszcze zainstalowany)

Skorzystaj z oficjalnego przewodnika HACS:

- **Start using HACS**
  [👉Kliknij, aby kontynuować](https://hacs.xyz/docs/use/)

### 2) Pobierz / zainstaluj integrację z HACS

1. Otwórz **HACS** w Home Assistant.
2. Wyszukaj **enecess** i otwórz szczegóły integracji.
3. Kliknij **Download**.
4. Po zakończeniu zrestartuj Home Assistant:
    - Settings -> System -> Restart

> ![HACS: Search for the enecess integration](docs/images/hacs-integration-download-1.png)

---

> ![Home Assistant: Restart Home Assistant in the System menu](docs/images/ha-restart.jpg)

---

## Dodawanie integracji w Home Assistant

Wybierz opcję w polu **Działanie** lub **Następna akcja** i prześlij formularz. W menu ecoMain zatwierdź **Zakończ**, aby zastosować zmiany.

Konfigurację ecoMain można rozpocząć na dwa sposoby:

### Sposób 1: z sekcji „Wykryte” (zeroconf / mDNS)

Integracja obsługuje wykrywanie **zeroconf (mDNS)**. Gdy ecoMain jest włączony i znajduje się w tej samej sieci co Home Assistant:

1. Otwórz **Ustawienia → Urządzenia i usługi**.
2. Znajdź kartę **enecess / ecoMain** w sekcji **Wykryte**.
3. Wybierz **Dodaj** na karcie.
4. Sprawdź wykryty numer seryjny i adres IP, a następnie prześlij formularz.
5. Wykonaj [kroki 3–5 konfiguracji lokalnej](#local-setup).

> ![Home Assistant: Open Devices & services](docs/images/ha-add-integration-1.jpg)

---

> ![Home Assistant: Discovered ecoMain card with Add](docs/images/ecomain-solar-discovered.jpg)

---

> ![ecoMain: Confirm the serial number and IP address from the Discovered card](docs/images/ecomain-solar-local-confirm.jpg)

### Sposób 2: przez „Dodaj integrację”

1. Otwórz **Ustawienia → Urządzenia i usługi → Dodaj integrację**.
2. Wyszukaj **enecess**. Jeśli Home Assistant wyświetli listę wykrytych urządzeń, wybierz **Set up another instance of enecess**, aby samodzielnie wskazać typ urządzenia.
3. Wybierz typ urządzenia:
   - **ecoMain**: następnie **Automatyczne wykrywanie (lokalnie)**, **Konfiguracja ręczna (lokalnie)** lub **Logowanie do konta (chmura)**.
   - **ecoPlug**: przejście bezpośrednio do logowania do chmury.

> ![Home Assistant: Search for enecess in Add Integration](docs/images/ha-add-integration-2.jpg)

---

> ![Home Assistant: Set up another instance of enecess](docs/images/ha-add-integration-3.jpg)

---

> ![enecess: Add Device with ecoMain selected](docs/images/select-device-type.jpg)

---

> ![ecoMain: Choose the local or cloud Add Method](docs/images/select-add-method.jpg)

---

## Konfiguracja ecoMain

ecoMain udostępnia **Automatyczne wykrywanie (lokalnie)**, **Konfiguracja ręczna (lokalnie)** i **Logowanie do konta (chmura)**. Wykrywanie automatyczne można też rozpocząć z karty wykrytego ecoMain.

<a id="local-setup"></a>

### A) Automatyczne wykrywanie (lokalnie)

Dla ecoMain i Home Assistant w tej samej sieci LAN, która zezwala na mDNS:

1. Rozpocznij przez **Dodaj integrację → enecess → ecoMain → Automatyczne wykrywanie (lokalnie)** albo **Dodaj** na karcie wykrytego ecoMain.
2. Jeśli pojawi się lista, wybierz ecoMain na podstawie numeru seryjnego i adresu, a następnie zatwierdź **Dalej**. Sprawdź dane na ekranie **Potwierdź urządzenie** i prześlij formularz.
3. W **Konfiguracja urządzenia** wybierz dostępne urządzenia ecoSub lub **ecoSolarMonitor**, które chcesz dodać. W polu **Interwał odpytywania Modbus** wybierz **1, 5, 10, 30 lub 60 sekund** (domyślnie **5 sekund**), a następnie wybierz **Dalej**. Interwał można ustawić także wtedy, gdy żadne urządzenie podrzędne nie jest online.
4. W sekcji **Rodzaje pomiarów** zaznacz łącznie co najmniej jeden rodzaj pomiaru z grup **ecoSolarMonitor** (jeśli wybrano) i **ecoMain / ecoSub**. Następnie wybierz **Zapisz**.
5. W razie potrzeby skonfiguruj **Dodatkowe encje**, np. aby zmienić znak mocy czynnej, obliczyć jej wartość bezwzględną lub wyznaczyć sumę albo średnią. Na końcu wybierz **Zakończ**.

Jeśli lista jest pusta, zatwierdź **Spróbuj ponownie**, aby powtórzyć wyszukiwanie. Sprawdź, czy urządzenia są w tej samej podsieci lub sieci VLAN i czy router obsługuje multicast i mDNS. Możesz też wybrać opcję **Konfiguracja ręczna (lokalnie)**.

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

### B) Konfiguracja ręczna (lokalnie)

Jeśli wykrywanie automatyczne zawiedzie, odczytaj **IP / nazwę hosta** ecoMain z routera lub ustawień urządzenia i przygotuj numer seryjny z etykiety.

1. Wybierz **ecoMain → Konfiguracja ręczna (lokalnie)**.
2. Wpisz **Numer seryjny urządzenia głównego** i **Adres (IP lub nazwa hosta)**, a potem potwierdź dane.
3. Wykonaj [kroki 3–5 konfiguracji lokalnej](#local-setup), aby wybrać urządzenia, interwał odpytywania, pomiary i ewentualne dodatkowe encje.

Home Assistant musi mieć dostęp do adresu przez sieć i zaporę. Modbus TCP używa portu **502**, którego nie trzeba wpisywać w interfejsie. Przy problemach sprawdź adres, kabel i uprawnienia sieciowe.

> ![ecoMain: Select Manual Setup (Local)](docs/images/ecomain-manual-input-1.jpg)

---

> ![ecoMain: Manual Setup with serial number and address fields](docs/images/ecomain-manual-input-2.jpg)

### C) Logowanie do konta (chmura)

Aby odczytywać ecoMain przez **chmurę enecess**, najpierw przypisz urządzenie do konta w **oficjalnej aplikacji enecess (Android / iOS)**. Użyj tej samej nazwy użytkownika i hasła; integracja nie tworzy konta.

1. Wybierz **ecoMain → Logowanie do konta (chmura)** i wpisz **Nazwa użytkownika** oraz **Hasło** z aplikacji.
2. Wybierz urządzenie z listy **ecoMain główny**. Na ekranie **Potwierdź urządzenie** sprawdź numer seryjny, zaznacz potrzebne urządzenia ecoSub i zatwierdź **Dalej**.
3. W sekcji **Rodzaje pomiarów** wybierz co najmniej jeden rodzaj pomiaru i zatwierdź **Zapisz**. W razie potrzeby skonfiguruj **Dodatkowe encje**, a następnie zatwierdź **Zakończ**.

Dane chmurowe aktualizują się co około **60 sekund**. Domyślny interwał lokalnego odpytywania przez Modbus wynosi **5 sekund**.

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

> ![Opcja Zakończ w menu Dodatkowe encje podczas konfiguracji w chmurze](docs/images/ecomain-solar-finish.jpg)

---

> ![Home Assistant: Name and assign cloud ecoMain and ecoSub to areas](docs/images/ecomain-cloud-accomplish.jpg)

---

## Konfiguracja chmurowa i encje ecoPlug

ecoPlug obsługuje **tylko chmurę enecess**, bez konfiguracji lokalnej i dodatkowych encji.

1. Otwórz **Ustawienia → Urządzenia i usługi → Dodaj integrację** i wybierz **enecess**.
2. Wybierz **ecoPlug**.
3. Wpisz nazwę użytkownika i hasło z aplikacji enecess.
4. W polu **Wybierz gniazdka do dodania** zaznacz co najmniej jedno gniazdko. Każda pozycja zawiera nazwę i numer seryjny.
5. Wybierz **Zapisz** i prześlij formularz. Home Assistant utworzy dla tego konta jeden wpis ecoPlug ze wszystkimi zaznaczonymi gniazdkami.
6. Aby zmienić wybór, otwórz **Ustawienia → Urządzenia i usługi → enecess** i wybierz **Konfiguruj** obok wpisu ecoPlug. W sekcji **Dostosuj ecoPlug → Wybierz gniazdka, które mają pozostać** zostaw zaznaczone co najmniej jedno gniazdko. Wybierz **Zapisz** i prześlij formularz. Odznaczone gniazdka zostaną usunięte z integracji.

> ![enecess: Add Device with ecoPlug selected](docs/images/ecoplug-select-device-type.jpg)

---

> ![ecoPlug: Account Login with username and password fields](docs/images/ecoplug-cloud-login.jpg)

---

> ![Gniazdko Desk lamp zaznaczone do dodania i wybrana opcja Zapisz](docs/images/ecoplug-select.jpg)

---

> ![Home Assistant: Name and assign ecoPlug to an area](docs/images/ecoplug-complete.jpg)

---

> ![ecoPlug: Open configuration from the integration entry](docs/images/ecoplug-options.jpg)

---

> ![Na ekranie Dostosuj ecoPlug zaznaczono Desk lamp jako gniazdko do pozostawienia](docs/images/ecoplug-selection-options.jpg)

Każde wybrane gniazdko udostępnia:

- **Przełącznik** do włączania i wyłączania przez chmurę.
- `power_rt`: moc czynną w **W**.
- `energy_total`: skumulowaną energię czynną w **kWh**.

Aktualizacja następuje co około **60 sekund**. Po udanym poleceniu stan docelowy pojawia się od razu; kolejne aktualizacje z chmury określają aktualny stan.

> ![Włączone gniazdko Desk lamp z odczytami energii 1,400 kWh i mocy 15,000 W](docs/images/ecoplug-entities.jpg)

---

## Konfiguracja i opcje

### Edycja istniejącego wpisu

Otwórz **Ustawienia → Urządzenia i usługi → enecess** i kliknij ikonę koła zębatego **Konfiguruj** obok wpisu.

> ![Home Assistant: Configure gear next to the local ecoMain entry](docs/images/ecomain-integration-entry.jpg)

- ecoMain: zmień wybrane ecoSub/ecoSolarMonitor, pomiary, dodatkowe encje i lokalne ustawienia instalacji.
- We wpisie lokalnym ecoMain w sekcji **Konfiguracja urządzenia → Interwał odpytywania Modbus** wybierz **1, 5, 10, 30 lub 60 sekund**. Pole pokazuje zapisany interwał lub **5 sekund**, jeśli nie zapisano wartości. W polu **Następna akcja** wybierz **Zakończ**, aby zastosować zmianę.
- ecoPlug: zmień wybrane gniazdka.
- Zmiana typu urządzenia, metody połączenia lub głównego ecoMain wymaga usunięcia wpisu i ponownego dodania.

Aby dodać lub zmienić rodzaje pomiarów ecoSolarMonitor w istniejącym wpisie lokalnym:

1. W **Konfiguracja urządzenia → Wybierz urządzenia podrzędne do dodania** wybierz **ecoSolarMonitor** i potrzebne ecoSub, potem **Rodzaje pomiarów**.
2. Wybierz rodzaje pomiarów dla **ecoSolarMonitor** i **ecoMain / ecoSub**, a potem **Zapisz**.
3. W razie potrzeby otwórz **Konfiguracja kanałów** lub **Konfiguracja ecoSolarMonitor**. Po powrocie do menu wybierz **Zakończ**.

> ![Modbus polling interval options in seconds](docs/images/ecomain-polling-interval.jpg)

### Rodzaje pomiarów

Wybierz rodzaje pomiarów po dodaniu urządzeń. Późniejsza zmiana: **Konfiguruj → Następna akcja → Rodzaje pomiarów**.

- Rodzaje pomiarów dla **ecoSolarMonitor** i **ecoMain / ecoSub** wybiera się osobno. Łącznie musi pozostać co najmniej jeden rodzaj pomiaru; można wybrać tylko rodzaje pomiarów ecoSolarMonitor.
- Wybierz **Zapisz**, a na końcu **Zakończ** w menu.
- Przed odznaczeniem urządzeń lub pomiarów usuń zależne dodatkowe encje.
- Przed odznaczeniem ecoSolarMonitor lub któregokolwiek z dwóch pomiarów mocy ustaw [moc możliwą do optymalizacji](#solar-power) na **Wyłączone** i zapisz zmianę.
- Wskazówka o aktualizacji oprogramowania pojawia się tu tylko dla lokalnych urządzeń ecoMain z wersją starszą niż 139.

Lokalne rodzaje pomiarów ecoMain / ecoSub są wymienione poniżej. Rodzaje pomiarów ecoSolarMonitor znajdują się w sekcji [ecoSolarMonitor](#solar-entities).

| Rodzaj pomiaru | Znaczenie | Wybór domyślny |
| --- | --- | --- |
| Energia Czynna W Kierunku Zgodnym | Skumulowana energia czynna zgodnie ze strzałką CT (Wh) | Tak |
| Energia Czynna W Kierunku Przeciwnym | Skumulowana energia czynna przeciwnie do strzałki CT (Wh) | Tak |
| Energia Bierna W Kierunku Zgodnym | Skumulowana energia bierna w kierunku zgodnym (varh) | Nie |
| Energia Bierna W Kierunku Przeciwnym | Skumulowana energia bierna w kierunku przeciwnym (varh) | Nie |
| Energia Pozorna | Energia pozorna (VAh) | Nie |
| Moc Czynna | Chwilowa moc czynna (W) | Tak |
| Moc Bierna | Moc bierna (var) | Nie |
| Moc Pozorna | Moc pozorna (VA) | Nie |
| Napięcie | Napięcie (V) | Nie |
| Prąd | Prąd (A) | Nie |
| Współczynnik Mocy | Stosunek mocy czynnej do pozornej, bez jednostki | Nie |
| Częstotliwość | Częstotliwość sieci (Hz), tylko ecoMain | Nie |

Tabele encji wskazują dostępne fazy, sumy i kanały. Chmura oferuje tylko **Moc Czynna** i **Energia Czynna (Skumulowana I Przyrost Minutowy)**, domyślnie wybrane. ecoPlug ma stałe encje przełącznika, mocy czynnej i skumulowanej energii czynnej.

<a id="solar-power"></a>

### Moc możliwa do optymalizacji w ecoSolarMonitor

Moc możliwa do optymalizacji wskazuje, o ile watów moc rzeczywista jest niższa od wartości odniesienia. W obliczeniach bezpośrednich jest nią moc szacowana, a w obu trybach kalibracji moc bazowa. Ustawienie domyślne to **Wyłączone**. Funkcja wymaga lokalnego połączenia z ecoMain z oprogramowaniem w wersji **140 lub nowszej** oraz wybranego urządzenia **ecoSolarMonitor**.

- W trybie **Obliczenia bezpośrednie** od bieżącej mocy szacowanej odejmuje się moc rzeczywistą. Nie potrzeba kalibracji ani historii. Możesz pominąć ustawienia historii.
- **Automatyczna kalibracja** na podstawie historii szacuje typową moc w bieżących warunkach (**moc bazową**). Home Assistant próbuje aktualizować wynik przy uruchomieniu i codziennie o 00:10 czasu lokalnego. Wynik wygasa po siedmiu dniach.
- **Kalibracja ręczna** zachowuje wybrany wynik. Nie aktualizuje się on automatycznie i nie wygasa. Moc bazowa nadal zmienia się wraz z bieżącą mocą szacowaną.

Wszystkie trzy metody traktują ujemną moc rzeczywistą jako **0 W**. Gdy moc rzeczywista osiąga lub przekracza wartość odniesienia, moc możliwa do optymalizacji wynosi **0 W**.

Panel pokazuje **dane symulowane**. O 13:00 moc rzeczywista wynosi 4 200 W. Dla mocy szacowanej 6 000 W obliczenia bezpośrednie dają **1 800 W**. Przy mocy bazowej 5 400 W zielona linia kończy się na poziomie **1 200 W**. Szczyt około 10:00 odpowiada chwilowemu spadkowi mocy rzeczywistej.

> ![Porównanie symulowanej mocy szacowanej, bazowej, rzeczywistej i możliwej do optymalizacji w watach](docs/images/ecomain-solar-power-comparison.jpg)

#### Konfiguracja obliczeń

1. Po dodaniu lokalnego ecoMain wybierz **Konfiguruj** obok wpisu. W sekcji **Rodzaje pomiarów** zaznacz dla ecoSolarMonitor opcje **Moc Szacowana** i **Moc Rzeczywista**, a następnie zapisz wybór.
2. W polu **Następna akcja** wybierz **Moc możliwa do optymalizacji w ecoSolarMonitor** i prześlij formularz. Ustaw opcję **Metoda obliczeń**.

> ![W polu Następna akcja wybrano Moc możliwa do optymalizacji w ecoSolarMonitor](docs/images/ecomain-configuration-actions.jpg)

---

> ![Wybrano Obliczenia bezpośrednie, bieżący stan to nadal Wyłączone, ustawienia historii są widoczne](docs/images/ecomain-solar-direct.jpg)

---

> ![Wybrano automatyczną kalibrację, bieżący stan to nadal Wyłączone](docs/images/ecomain-solar-calibration.jpg)

Nowa kalibracja korzysta z historii mocy szacowanej i rzeczywistej w Home Assistant. W polu **Okres historii** możesz wybrać limit systemowy lub krótszy okres spośród **3, 7 i 14 dni**. Liczą się tylko pary pomiarów z tych samych pięciominutowych przedziałów sprzed początku dzisiejszego dnia w strefie czasowej Home Assistant. Ustaw **Początek**, aby pominąć starsze dane. Opcja **Wyczyść czas rozpoczęcia przy zapisie** usuwa to ograniczenie. W trybie ręcznym zmiany dotyczą kolejnej kalibracji.

> ![Okresy 3 i 7 dni oraz limit systemowy 10 dni](docs/images/ecomain-solar-history-period.jpg)

#### Zachowaj wynik lub sprawdź nowy

- Wybierz **Zapisz** i prześlij formularz. Po przejściu na tryb **Kalibracja ręczna** zachowasz ważny wynik automatyczny. W przeciwnym razie system przywróci ostatni wynik ręczny, jeśli jest dostępny. Zachowanie wyniku nie wymaga historii.
- Aby zobaczyć podgląd, zatwierdź **Kalibracja ręczna → Uruchom kalibrację**. W tym przykładzie domyślny okres to **10 dni**. Jeśli nie ma wcześniejszego wyniku, zobaczysz tylko nowe wartości.

> ![Kalibracja ręczna z okresem 10 dni i wybraną opcją Uruchom kalibrację](docs/images/ecomain-solar-calibration-save.jpg)

Poniżej widać podgląd innej kalibracji z okresu **7 dni**. **Typowy błąd** to mediana bezwzględnych różnic między mocą bazową a rzeczywistą. Dla tych samych **6 dni z prawidłowymi danymi** wynosi **60 W** dla bieżącej kalibracji i **12 W** dla nowej. Jeśli moc bazowa znacznie spadła, sprawdź zacienienie i ograniczenia mocy.

> ![Zmiany mocy bazowej o −120 W, −60 W i +60 W oraz wybrana opcja Użyj tego wyniku](docs/images/ecomain-solar-calibration-result.jpg)

Zatwierdź **Użyj tego wyniku** lub wybierz **Wstecz**, aby zmienić ustawienia. Jeśli kolejna próba się nie powiedzie, poprzedni wybór pozostanie w mocy.

Po zatwierdzeniu **Zapisz** lub **Użyj tego wyniku** wrócisz do ekranu **Konfiguracja urządzenia** z wybraną opcją **Zakończ**. Prześlij formularz, aby zastosować zmiany. **Anuluj** pozostawia aktywną kalibrację bez zmian.

> ![Wybrano Zakończ na ekranie Konfiguracja urządzenia](docs/images/ecomain-settings-finish.jpg)

#### Sprawdź odczyty

Otwórz ponownie ustawienia, aby sprawdzić aktywny wynik. Tutaj nadal działa kalibracja automatyczna. Jej typowy błąd **24 W** pochodzi z pierwotnego okresu **10 dni**, z których **8** zawierało prawidłowe dane. Po zmianie parametrów instalacji lub kanałów falownika wynik ręczny pozostaje aktywny i pojawia się zalecenie ponownej kalibracji.

> ![Automatyczna kalibracja z 8 prawidłowymi dniami na 10, mocą bazową 5 400 W przy szacowanej 6 000 W i typowym błędem 24 W](docs/images/ecomain-solar-calibration-status.jpg)

Otwórz stronę urządzenia **ecoSolarMonitor**, aby odczytać moc możliwą do optymalizacji. W obu trybach kalibracji zobaczysz też moc bazową.

> ![Wszystkie 14 pomiarów oraz moc bazowa 5 400 W i moc możliwa do optymalizacji 1 200 W](docs/images/ecomain-solar-baseline-entities.jpg)

W obu trybach kalibracji czujniki są **niedostępne**, gdy brakuje jednego z bieżących odczytów lub ważnego wyniku. Przy stanie **Oczekiwanie na kalibrację ręczną** uruchom kalibrację i zaakceptuj wynik.

### Przekształcanie mocy czynnej i usuwanie dodatkowych encji

W polu **Następna akcja** wybierz **Dodaj encję mocy czynnej (zmiana znaku lub wartość bezwzględna)**. Wpisz nazwę, wybierz **Odwróć znak** lub **Wartość bezwzględna**, wskaż źródło na liście rozwijanej i zapisz zmiany.

> ![ecoMain: Absolute Value with main_l1_power_rt selected in the source dropdown](docs/images/ecomain-transform-source.jpg)

Aby usunąć encję, wybierz **Usuń dodatkową encję**, wskaż encję i prześlij formularz z opcją **Dalej**. Wybranie **Wstecz** lub **Anuluj** czyści bieżące zaznaczenie. W menu wybierz **Zakończ**, aby zastosować zmiany.

> ![Lista dodatkowych encji do usunięcia z pozycją L1 power magnitude](docs/images/ecomain-remove-entity.jpg)

### Własne encje formuł

Twórz czujniki z pomiarów, np. różnicę lub średnią dwóch wartości mocy czynnej. Poniższy przykład tworzy osobny czujnik za pomocą formuły. Wbudowana funkcja [mocy możliwej do optymalizacji](#solar-power) działa bez formuły.

1. Włącz potrzebne rodzaje pomiarów w **Rodzaje pomiarów**, potem wybierz **Dodaj encję formuły**.
2. Na ekranie **Ustawienia encji formuły** podaj nazwę i wybierz **Typ wyniku / jednostka**.
3. W **Wybierz encje źródłowe** wybierz co najmniej jedno źródło. Źródła są grupowane według pomiaru i można łączyć różne grupy.
4. Wypełnij **Wyrażenie** zmiennymi `a`, `b` itd. pokazanymi na stronie i sprawdź jednostkę wyniku.

Odczyty mocy ecoSolarMonitor znajdziesz w grupie **Moc Czynna (W)**, a energię skumulowaną oraz energię za wczoraj i dziś w grupie **Energia Czynna (Skumulowana, Wh)**. Promieniowanie, temperatura modułu, nachylenie i współczynnik wydajności mają osobne grupy. Opcje pokazują rzeczywiste nazwy i jednostki, np. `solar_today_actual_energy (Wh)`.

Po wybraniu źródeł sprawdź przypisanie zmiennych i ponownie wpisz wyrażenie, także podczas edycji. Dla wyniku bez jednostki wybierz opcję **Liczba (Bez Jednostki)**.

> ![ecoMain: Extra Entities with Add Formula Entity selected](docs/images/ecomain-formula-add.jpg)

---

> ![Ustawienia encji formuły z nazwą Solar power difference i typem wyniku Moc czynna (W)](docs/images/ecomain-formula-setup.jpg)

---

> ![ecoMain: Select Source Entities with estimated and actual ecoSolarMonitor power in W](docs/images/ecomain-solar-formula-sources.jpg)

---

> ![ecoMain: Custom formula max(a-b,0) with estimated power as a and actual power as b](docs/images/ecomain-formula-expression.jpg)

| Formuła | Wynik dla dwóch wartości mocy czynnej |
| --- | --- |
| `max(a-b,0)` | a minus b, z wynikiem ujemnym zastąpionym przez 0 |
| `(a+b)/2` | Średnia moc czynna dla a i b |

- Obsługiwane: `+`, `-`, `*`, `/`, nawiasy, `abs`, `min`, `max` i `round`.
- **Edytuj encję formuły** zmienia nazwę, źródła lub wyrażenie. Zmiana typu wyniku lub jednostki wymaga nowej encji.
- Usuń formułę przez **Usuń dodatkową encję**, zanim odznaczysz używane przez nią pomiary.
- Brak danych lub błąd obliczeń powoduje niedostępność wyniku.

### Ustawienia instalacji (lokalne oprogramowanie od 139)

Otwórz **Konfiguruj → Konfiguracja urządzenia** i wybierz **Konfiguracja kanałów** w **Następna akcja**.

#### Konfiguracja kanałów

1. W **Urządzenie** wybierz ecoMain lub wybrany ecoSub dostępny online.
2. Rozwiń sekcje od **Kanał 1** do **Kanał 10** i ustaw **Faza** (**L1, L2 lub L3**). Od wersji 140 widoczne jest także pole **Przekładnik prądowy** (**30 A** lub **100 A**).
3. Wybierz **Zapisz**, a po powrocie do menu **Zakończ**.

> ![Meter selection for Channel Configuration](docs/images/ecomain-channel-device.jpg)

---

> ![Kanał 1 urządzenia ecoMain z fazą L1 i przekładnikiem prądowym 100 A](docs/images/ecomain-channel-configuration.jpg)

#### Konfiguracja ecoSolarMonitor

Ta strona wymaga oprogramowania w wersji 140 lub nowszej i pojawia się po wybraniu **ecoSolarMonitor**.

1. Wpisz **Łączna moc maksymalna w STC** w **W**, jako liczbę całkowitą.
2. W polu **Współczynnik temperaturowy Pmax** wpisz wartość z karty katalogowej modułu w **%/°C**, z maksymalnie trzema miejscami po przecinku.
3. Wybierz kanały falownika od **Kanał 1** do **Kanał 10** z list **ecoMain, ecoSub 1, ecoSub 2, ecoSub 3**.
4. Pusta lista usuwa kanały falownika danej grupy.
5. Wybierz **Zapisz**, a po powrocie do menu **Zakończ**.

> ![Ustawienia ecoSolarMonitor z mocą 10 000 W, współczynnikiem −0,35 %/°C i kanałami 1–3 urządzenia ecoMain](docs/images/ecomain-solar-configuration.jpg)

> **Ustawienia kanałów i instalacji fotowoltaicznej obowiązują od razu po zapisaniu. Opcje Wstecz i Anuluj nie cofają zapisanych zmian.**

## Nazwy urządzeń

Domyślne tytuły wpisów integracji:

- **Lokalnie:** `ecoMain <serial> (Local)`
- **Chmura:** `ecoMain <serial> (Cloud)`

Na przykład: `ecoMain 12345678 (Local)` lub `ecoMain 12345678 (Cloud)`.

---

## Nazwy i znaczenie encji

Tabele łączą znaczenie pomiarów z rzeczywistymi nazwami encji HA. Do automatyzacji skopiuj pełny identyfikator `sensor.…` ze strony encji w HA. Dodatkowe encje używają nazwy podanej podczas konfiguracji; można je też przemianować w HA.

### Punkty pomiarowe i nazwy

Nazwy ecoMain / ecoSub łączą prefiks punktu pomiarowego z przyrostkiem pomiaru:

| Punkt pomiarowy | Prefiks nazwy | Dostępność |
| --- | --- | --- |
| Fazy ecoMain | `main_l1`, `main_l2`, `main_l3` | Tylko lokalnie |
| Suma trzech faz ecoMain | `main_all` | Część pomiarów lokalnych i chmura |
| Kanały ecoMain | `main_ch1` … `main_ch10` | Lokalnie i w chmurze |
| Kanały wybranych ecoSub | `sub1_ch1` … `sub3_ch10` | Dziesięć na wybrany ecoSub |

ecoSub nie ma osobnych encji L1/L2/L3, sumy trzech faz ani częstotliwości. „Kanały” poniżej obejmują dziesięć kanałów ecoMain i po dziesięć każdego wybranego ecoSub.

### Pełny katalog pomiarów lokalnych (Modbus)

Oprogramowanie **136–138** obsługuje pierwsze trzy pomiary; **od 139** wszystkie dwanaście. Domyślnie wybrane są tylko pierwsze trzy; pozostałe włącz w **Rodzaje pomiarów**. Niewybrane pomiary nie tworzą czujników.

| Rodzaj pomiaru | Przyrostek / pełna nazwa HA | Jednostka | Fazy ecoMain | Suma ecoMain | Kanały | Wybór domyślny |
| --- | --- | --- | --- | --- | --- | --- |
| Moc Czynna | `power_rt` | W | ✓ | ✓ | ✓ | Tak |
| Energia Czynna W Kierunku Zgodnym | `energy_fwd_total` | Wh | ✓ | ✓ | ✓ | Tak |
| Energia Czynna W Kierunku Przeciwnym | `energy_rev_total` | Wh | ✓ | ✓ | ✓ | Tak |
| Energia Bierna W Kierunku Zgodnym | `reactive_energy_fwd_total` | varh | ✓ | ✓ | ✓ | Nie |
| Energia Bierna W Kierunku Przeciwnym | `reactive_energy_rev_total` | varh | ✓ | ✓ | ✓ | Nie |
| Energia Pozorna | `apparent_energy_total` | VAh | ✓ | ✓ | ✓ | Nie |
| Moc Pozorna | `apparent_power_rt` | VA | ✓ | ✓ | ✓ | Nie |
| Moc Bierna | `reactive_power_rt` | var | ✓ | ✓ | ✓ | Nie |
| Napięcie | `voltage_rt` | V | ✓ | — | ✓ | Nie |
| Prąd | `current_rt` | A | ✓ | — | ✓ | Nie |
| Współczynnik Mocy | `power_factor_rt` | Bez jednostki | ✓ | — | ✓ | Nie |
| Częstotliwość | `main_frequency_rt` (pełna nazwa) | Hz | — | — | — | Nie; jeden czujnik ecoMain |

Tabela podaje jednostki natywne; HA może je przeliczyć do wyświetlania według Twoich ustawień.

Przykłady: `main_l1_power_rt` to moc czynna ecoMain na L1, `main_all_reactive_power_rt` jego łączna moc bierna trzech faz, `main_ch1_voltage_rt` napięcie kanału 1 ecoMain, a `sub1_ch1_reactive_energy_fwd_total` skumulowana energia bierna w kierunku zgodnym kanału 1 ecoSub 1.

#### Kierunek przekładnika prądowego (CT)

Strzałka CT wyznacza kierunek zgodny. `energy_fwd_total` zlicza energię czynną w kierunku zgodnym, `energy_rev_total` w przeciwnym; energia bierna też rozróżnia kierunki. `_rt` oznacza wartość chwilową, `_total` skumulowaną.

<a id="solar-entities"></a>

### ecoSolarMonitor

ecoSolarMonitor należy do bieżącego ecoMain i oferuje czternaście rodzajów pomiarów. Pierwsze pięć jest wybranych domyślnie; rodzaje pomiarów z wczoraj/dzisiaj i pozostałe włącz według potrzeb.

| Rodzaj pomiaru | Nazwa encji HA | Jednostka | Wybór domyślny |
| --- | --- | --- | --- |
| Natężenie Promieniowania | `solar_irradiance` | W/m² | Tak |
| Kąt Nachylenia | `solar_tilt_angle` | ° | Tak |
| Temperatura Modułu | `solar_module_temperature` | °C | Tak |
| Moc Rzeczywista | `solar_actual_power` | W | Tak |
| Moc Szacowana | `solar_estimated_power` | W | Tak |
| Współczynnik Wydajności | `solar_performance_ratio` | % | Nie |
| Skumulowana Energia Rzeczywista | `solar_actual_energy` | Wh | Nie |
| Skumulowana Energia Szacowana | `solar_estimated_energy` | Wh | Nie |
| Wczorajszy Współczynnik Wydajności | `solar_yesterday_performance_ratio` | % | Nie |
| Wczorajsza Energia Szacowana | `solar_yesterday_estimated_energy` | Wh | Nie |
| Wczorajsza Energia Rzeczywista | `solar_yesterday_actual_energy` | Wh | Nie |
| Dzisiejszy Współczynnik Wydajności | `solar_today_performance_ratio` | % | Nie |
| Dzisiejsza Energia Szacowana | `solar_today_estimated_energy` | Wh | Nie |
| Dzisiejsza Energia Rzeczywista | `solar_today_actual_energy` | Wh | Nie |

Dzisiejsza energia zaczyna gromadzić się od nowa każdego dnia. Wczorajsza energia i współczynnik wydajności pokazują dane z poprzedniego dnia.

> ![ecoSolarMonitor: All fourteen enabled readings with names and units](docs/images/ecomain-solar-entities-all.jpg)

Każda z trzech [metod obliczeń](#solar-power) dodaje do 14 pomiarów czujnik `solar_optimizable_power` (W). **Automatyczna kalibracja** i **Kalibracja ręczna** korzystają z tego samego czujnika mocy bazowej `solar_baseline_power` (W).

### Pełny katalog pomiarów chmurowych

**Moc Czynna** i **Energia Czynna (Skumulowana I Przyrost Minutowy)** są wybrane domyślnie. Dotyczą sumy ecoMain i kanałów wybranych urządzeń, bez odczytów fazowych.

| Rodzaj pomiaru | Znaczenie | Przyrostek nazwy HA | Jednostka |
| --- | --- | --- | --- |
| Moc Czynna | Średnia moc czynna z jednej minuty | `power_avg_1m` | W |
| Energia Czynna (Skumulowana I Przyrost Minutowy) | Minutowy przyrost energii czynnej | `energy_total_1m` | Wh |
| Energia Czynna (Skumulowana I Przyrost Minutowy) | Szacowana skumulowana energia czynna | `energy_accumulated` | Wh |

Sumy ecoMain to np. `main_all_power_avg_1m`, `main_all_energy_total_1m` i `main_all_energy_accumulated`. Dla kanałów zastąp prefiks przez `main_ch1` lub `sub1_ch1`.

W panelu Energia wybierz skumulowaną encję `energy_accumulated`, zamiast minutowego przyrostu `energy_total_1m`. Suma chmurowa jest szacunkowa; przerwy w połączeniu lub restarty mogą powodować rozbieżności.

### Encje ecoPlug

Każdy ecoPlug udostępnia trzy stałe encje chmurowe:

| Znaczenie | Nazwa encji HA | Jednostka |
| --- | --- | --- |
| Przełącznik gniazdka | Używa nazwy urządzenia | — |
| Moc Czynna | `power_rt` | W |
| Skumulowana Energia Czynna | `energy_total` | kWh |

ecoPlug używa kWh dla energii, ecoMain Wh.

### Dodatkowe encje ecoMain

Konfiguruj je ręcznie dla ecoMain lokalnego lub chmurowego:

| Operacja | Źródła i wynik |
| --- | --- |
| Odwróć znak | Jedno źródło mocy czynnej; wynik `-a` |
| Wartość bezwzględna | Jedno źródło mocy czynnej; wynik `abs(a)` |
| Suma | Suma kilku źródeł tego samego typu: mocy czynnej lub skumulowanej energii czynnej |
| Średnia | Średnia kilku źródeł tego samego typu: mocy czynnej lub skumulowanej energii czynnej |
| Własna formuła | Włączone i obsługiwane pomiary; można łączyć typy, samodzielnie sprawdzając jednostki |

Typy wyników obejmują moc, energię, napięcie, prąd, współczynnik mocy, częstotliwość i liczbę bez jednostki. Dopasuj typ i jednostkę do obliczenia. Konfigurację i składnię opisuje sekcja „Własne encje formuł”.

---

## FAQ / Rozwiązywanie problemów

### P1: ecoMain nie pojawia się w sekcji „Wykryte”

Sprawdź wspólną podsieć / VLAN oraz czy router i zapora pozwalają na multicast / mDNS między właściwymi interfejsami. Jeśli wykrywanie nadal nie działa, użyj **Konfiguracja ręczna (lokalnie)** z IP i numerem seryjnym.

### P2: Nie znaleziono zgodnych urządzeń

- **Lokalnie:** sprawdź zasilanie i LAN; spróbuj **Konfiguracja ręczna (lokalnie)**, gdy wykrywanie zawiedzie.
- **Chmura:** sprawdź przypisanie ecoMain do bieżącego konta aplikacji enecess.

### P3: Nie można połączyć się z urządzeniem

Sprawdź IP / nazwę hosta, sieć i zaporę. HA musi mieć dostęp do **portu TCP 502**. Ponów próbę po restarcie urządzenia; wersje starsze niż **136** najpierw zaktualizuj oficjalnymi narzędziami.

### P4: Jakiej wersji oprogramowania wymaga połączenie lokalne?

Co najmniej **136**. Dodatkowe pomiary i funkcje instalacji wymieniono na początku. Aktualizuj oficjalnymi narzędziami enecess lub aplikacją; w razie potrzeby skontaktuj się z instalatorem lub oficjalnym wsparciem.

### P5: Nie można połączyć się z chmurą

Sprawdź Internet i DNS Home Assistant. Jeśli chmura enecess jest chwilowo niedostępna, spróbuj później.

### P6: Nieprawidłowa nazwa użytkownika lub hasło

Użyj danych aplikacji enecess i najpierw sprawdź logowanie w aplikacji. W razie potrzeby odzyskaj tam konto lub zresetuj hasło, a potem wpisz je w integracji.

### P7: Urządzenie jest już skonfigurowane

Nie można dodać tego samego ecoMain dwa razy z tą samą metodą połączenia. Znajdź wpis w **Ustawienia → Urządzenia i usługi** i otwórz **Konfiguruj**. Zmiana urządzenia lub metody wymaga usunięcia wpisu i ponownego dodania.

### P8: Co można zmienić po dodaniu?

ecoMain: urządzenia podrzędne, pomiary, dodatkowe encje i lokalne ustawienia instalacji. ecoPlug: wybór gniazdek. Zobacz „Konfiguracja i opcje”. Inny typ, metoda lub główny ecoMain wymaga ponownego dodania.

### P9: Wpis przestał działać po aktualizacji

Przeczytaj informacje o wydaniu i wykonaj instrukcje aktualizacji. Jeśli potrzebna jest ponowna konfiguracja, usuń stary wpis i dodaj go ponownie.

### P10: Dlaczego brakuje urządzeń podrzędnych lub kanałów?

Sprawdź zasilanie i okablowanie. W **Konfiguruj** wybierz urządzenia, włącz potrzebne **Rodzaje pomiarów**, a potem **Zakończ**.

Nowe urządzenia podrzędne muszą być online. Już wybrane pozostają zapisane offline, a ich czujniki są niedostępne. Usuń zależne dodatkowe encje przed odznaczeniem urządzeń lub pomiarów.

### P11: Dlaczego wartości są zerowe lub ujemne?

- **Kierunek CT:** porównaj strzałkę z oczekiwanym kierunkiem prądu; odwrotny CT może powodować moc ujemną lub wzrost energii w kierunku przeciwnym.
- **Brak obciążenia:** bez zużycia moc i zmiany energii są bliskie zeru.
- **Opóźnienie chmury:** średnia moc i energia minutowa zmieniają się wolniej niż odczyty lokalne.

`*_energy_fwd_total` to skumulowana energia w kierunku zgodnym, `*_energy_rev_total` w przeciwnym.

### P12: Dlaczego nie ma encji L1/L2/L3 w chmurze?

Pomiary fazowe są tylko lokalne. Chmura oferuje sumę ecoMain i kanały: średnią moc minutową, minutowe przyrosty energii i szacunkową energię skumulowaną. Nazwy podano w katalogu chmurowym powyżej.

### P13: Jak często aktualizowane są dane?

Domyślnie lokalny ecoMain jest odpytywany co **5 sekund**. W sekcji **Konfiguruj → Konfiguracja urządzenia → Interwał odpytywania Modbus** możesz wybrać **1, 5, 10, 30 lub 60 sekund**. Dane chmurowe aktualizują się co około **60 sekund**. Moc i energia chmurowa są już przetwarzane minutowo, więc zmiany pojawiają się wolniej.

### P14: Jak są zapisywane dane logowania do chmury?

Dane logowania pozostają w konfiguracji Home Assistant do kolejnych połączeń. Chroń HA i kopie zapasowe; usuń wpis, gdy nie potrzebujesz dostępu do chmury.

---

## Wsparcie i zgłoszenia

Do zgłoszenia dołącz logi HA, metodę dodania (wykrywanie lokalne / konfiguracja ręczna / chmura), model ecoMain / ecoSub, opis instalacji i sieci oraz dokładny komunikat z interfejsu.
