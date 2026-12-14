# SoberPro 2.1.4

SoberPro to aplikacja dla graczy korzystających z Sobera na Linuksie.
Dopasuj celownik do gry, znajdź serwer i wróć do ostatniej sesji.

[Instalacja](#instalacja-i-aktualizacja) · [Quick Overlay](#quick-overlay) · [Gry i serwery](#gry-i-serwery) · [Celownik](#celownik)

![Edytor celownika z biblioteką wzorów, podglądem wzoru Scope i ustawieniami rozmiaru, krycia i koloru](docs/screenshots/editor.png)

| Quick Overlay pod klawiszem F9 | Serwery z dokładnie dwoma graczami |
| :---: | :---: |
| [![Panel F9 z opcjami zmiany serwera, dołączenia do znajomego i ponownego połączenia](docs/screenshots/quick.png)](docs/screenshots/quick.png) | [![Przeglądarka serwerów z wybranym filtrem „Dokładnie 2” i wynikami dla Murder Mystery 2](docs/screenshots/servers.png)](docs/screenshots/servers.png) |

*Kliknij miniaturę, aby ją powiększyć. Dane sesji, historii gier i serwerów na zrzutach są przykładowe.*

## Quick Overlay

Podczas gry naciśnij **F9**. Ponowne F9 lub **Esc** zamyka panel i prosi
menedżer okien o przywrócenie fokusu grze. F8 nadal przełącza celownik.
Zapisane skróty mają pierwszeństwo. Konflikt rozwiąż w Ustawieniach.

- **Zmień serwer → Dokładnie 2 graczy → Dołącz** pomija bieżący serwer i pełne
  instancje. Liczba dotyczy chwili sprawdzenia przed dołączeniem gracza.
- **Serwery** obsługują dokładną liczbę, minimum, maksimum i zakres włącznie.
  Przycisk **Dalej** przechodzi przez pobrane wyniki i w razie potrzeby pobiera kolejną stronę. **Skanuj dalej** pobiera dodatkową stronę bez zmiany widoku. Limit wynosi 30 stron. Możesz anulować odczyt.
  Wspólny limit trzech zapytań na minutę obejmuje ponowne sprawdzenie serwera.
  Gdy ostatnie zapytanie pobrało właśnie tę stronę, przez 10 sekund można
  użyć tego wyniku do sprawdzenia celu. Starsze dane wymagają nowego odczytu.
  Przy krótkiej blokadzie widać odliczanie. Nastąpi jedna ponowna próba.
  Anuluj, wyjdź z widoku lub zamknij F9, aby przerwać oczekiwanie.
- **Dołącz do znajomego** umożliwia wyszukanie profilu w pobranych wynikach.
  Wpisz swój login lub ID i wybierz **Pobierz znajomych**. Profile są ładowane
  partiami po 50. Roblox może odmówić dostępu (HTTP 403). Możesz wtedy wpisać
  login lub ID znajomego i wybrać **Dodaj**, aby zapisać lokalny kontakt.
  Aplikacja nie pobiera ciasteczek. Korzysta z publicznych danych Roblox.
  **Dołącz** wymaga ujawnienia miejsca i instancji, wolnego miejsca wśród
  maksymalnie trzech stron publicznych serwerów i ponownego potwierdzenia
  obecności. Brak potwierdzenia pozostawia bieżącą grę otwartą.
- **Połącz ponownie** używa ID aktualnego serwera. **Celownik** daje dostęp
  do przełącznika i zapisanych wzorów.

## Grafika i wydajność

W Ustawieniach wybierz tryb dla następnego uruchomienia Sobera. Dotyczy też
szybkiego startu, skrótów SoberPro, ponownego wejścia i zmiany serwera.
Panel używa grafiki systemowej. Bezpośredni start z ikony samego Sobera omija panel.

- **Automatyczny** preferuje rozpoznaną kartę dedykowaną, także na baterii.
  To ustawienie początkowe również po migracji bez zapisanej preferencji.
- **Domyślny systemu** pozostawia polecenie startowe bez zmian.
- **Oszczędzanie energii** preferuje układ zintegrowany.
- **Wybór ręczny** zapisuje adres PCI z identyfikatorem producenta i urządzenia.
  Po wymianie sprzętu sprawdź wybór i kliknij Odśwież.

Przy jednej karcie, niepewnym celu lub błędzie próby sterownika obowiązuje wybór
systemu. Przy kilku pasujących kartach tryb automatyczny sprawdza pierwszą
obsługiwaną według adresu PCI. Dla kilku kart ze sterownikiem nvidia nie można
jednoznacznie wskazać jednej przez użyte zmienne. Wybór takiej karty jest pomijany.
Przy braku nazw PCI część klasyfikacji AMD i Intel może pozostać nieznana.

Wykrywanie korzysta z sysfs. Opcjonalna lokalna baza pci.ids (hwdata lub
pci.ids) poprawia nazwy i klasyfikację. Do ręcznego porównania służą
lspci -nnk (pciutils), switcherooctl list (switcheroo-control), vulkaninfo
--summary (vulkan-tools), glxinfo -B (mesa-utils) i nvidia-smi. Narzędzia
sterownika mogą obudzić GPU. Nie są wymagane. Nie ma nowych zależności Python,
usługi systemd, automatycznej instalacji sterowników ani stałych zmian Flatpak.

Przed startem z wymuszeniem SoberPro sprawdza zmienne i pliki sterownika
w krótkiej sesji powłoki w piaskownicy Sobera. Flatpak może jeszcze przez kilka
sekund pokazywać wpis zakończonego testu. Poczekaj na jego zniknięcie.
Przy zmianie serwera z tym samym ustawieniem i znanym procesem nie trzeba
powtarzać testu. Po starcie kliknij Odśwież,
aby odczytać środowisko procesu i dostępne liczniki renderowania DRM.
Jeżeli Roblox zapisze identyfikator karty w bieżącym logu Vulkan, pojawi się
on w panelu. Brak danych z liczników DRM nie oznacza awarii sterownika.
Jeżeli sterownik uniemożliwia uruchomienie, wybierz **Domyślny systemu**
i ponów próbę. Patrz VERIFICATION.md.

Instalacja i aktualizacja przez `sh install-soberpro.sh` używają tego samego manifestu.
Odinstalowanie zachowuje preferencje zgodnie z RECOVERY.md.

Niezależny projekt społecznościowy. Roblox i twórcy Sobera nie wydają ani nie wspierają tego programu.

[Odzyskiwanie i problemy](RECOVERY.md) · [Zmiany](CHANGELOG.md) · [Praca na laptopie](PUBLISH.md)

[Architektura i źródła](RESEARCH.md) · [Testy i ograniczenia](VERIFICATION.md)

## Instalacja i aktualizacja

Zamknij poprzedni panel. W sesji graficznej umieść cztery pliki wydania w jednym katalogu
i uruchom poniższe polecenia jako zwykły użytkownik. Pobieraj je z zaufanego wydania.
Instalator sprawdza sumę archiwum przed jego rozpakowaniem. Podmiana obu plików
może ominąć tę kontrolę, więc sama suma nie stanowi podpisu autora.

```sh
sha256sum -c SHA256SUMS
sh install-soberpro.sh
~/.local/bin/soberpro show
```

Jeśli masz tylko archiwum, rozpakuj je w pustym katalogu. Z repozytorium możesz
od razu wywołać ostatnie polecenie w katalogu źródłowym.

```sh
tar -xf SoberPro-2.1.4-Linux.tar.gz
cd SoberPro
sh install.sh
```

Wymagany jest Linux z Pythonem 3.10+ i SQLite, Flatpakiem z org.vinegarhq.Sober,
DISPLAY i prywatnym XDG_RUNTIME_DIR, X11 z SHAPE lub Wayland z XWayland.
Automatyczny restart wymaga pidfd w Linuksie i Pythonie. Instalator działa bez
systemd i bez sudo. Nie instaluje systemowych pakietów ani samej gry.

### Void Linux

Na Void zacznij od systemowych pakietów. Nazwy sprawdzisz w [repozytorium Void](https://github.com/void-linux/void-packages/blob/master/srcpkgs/python3-pyqt6/template).
W razie potrzeby administrator może zainstalować poniższy zestaw przez
[XBPS](https://docs.voidlinux.org/xbps/packages/management.html). Przejrzyj
proponowaną transakcję. Na Xorg możesz pominąć xorg-server-xwayland.

```sh
xbps-install -S python3 python3-pyqt6 python3-pyqt6-gui python3-pyqt6-widgets \
  python3-pyqt6-network python3-pyqt6-svg python3-xlib xcb-util-cursor \
  xorg-server-xwayland flatpak
```

Wróć do zwykłego użytkownika i wywołaj instalator w sesji graficznej.
Obsługa Void zależy od działającego Flatpaka, X11 i pakietów dla danej architektury.
Wyniki testów 2.1.4 są w VERIFICATION.md. W rc1 na Fedorze 45 potwierdzono dwa połączenia MM2 na RTX 4060. W rc2 sprawdzono F9 z publiczną listą MM2 i klientem testowym. Fizyczne GTX 1650, labwc i DMS wymagają weryfikacji.

### Tryby instalacji

- Domyślnie instalator sprawdza istniejące środowisko SoberPro, Pythona systemowego
  i zgodne środowiska poprzedniej wersji. Potem próbuje utworzyć venv z PyPI
  z PyQt6 6.11.0, Qt 6.11 oraz python-xlib 0.33. Wymaga to venv, pip, sieci
  i dostępnych pakietów binarnych dla platformy.
- `sh install.sh --isolated` preferuje własne środowisko SoberPro.
- `sh install.sh --python /usr/bin/python3` korzysta z podanego Pythona.
  Dodaj `--check`, aby sprawdzić tylko zależności. Te same opcje obsługuje
  `install-soberpro.sh`. Start z kodu źródłowego zapewnia `python3 -B -m soberpro`.
- Instalator zapisuje kopię `backup-*.tar.gz` w katalogu danych SoberPro.
  Przenosi ustawienia, ulubione, PNG, bazę i kopie ustawień Sobera, pozostawiając
  wcześniejsze dane na miejscu. Istniejące dane SoberPro mają pierwszeństwo.
  Instalator odmawia nadpisania plików aplikacji zmienionych lokalnie.
- W menu pojawia się **SoberPro**. Polecenie `sobercrosshair` i ukryty wpis
  `sobercrosshair.desktop` po aktualizacji pozwalają nadal używać starych
  skrótów i przypisań URI. Instalator nie zmienia ręcznie domyślnych programów.

[Tworzenie paczki i publikacja](PUBLISH.md)

## Gry i serwery

![Ekran Przegląd w motywie Leśna zieleń z przykładową historią gier i listą ulubionych](docs/screenshots/overview.png)

- **Przegląd** pokazuje wykrytą instalację, grę, czas sesji, stan nakładki i ostatnią aktywność.
  Alt+1 do Alt+9 wybiera stronę. Ctrl+K przenosi do wyszukiwarki.
- **Odkrywaj gry** przyjmuje nazwę, publiczny adres strony gry lub ID.
  Dla MM2 wpisz `place:142823291` lub `universe:66654135`. Sama liczba najpierw
  oznacza miejsce. Gwiazdka zapisuje grę lokalnie. Opis rozwija tekst gry.
- **Serwery** pobiera strony po maksymalnie 100 pozycji. Sortowanie działa na serwerze
  Roblox. Filtry, losowanie i zmiana serwera obejmują pobrane strony. Możesz pominąć
  odwiedzone w ciągu 24 godzin. Historia pozwala wrócić na konkretny serwer.
  Wyniki mają 10 s pamięci podręcznej. Po 20 s aplikacja sama sprawdza wskazany serwer przed dołączeniem.
  Ręczny wybór pozostaje związany z tą samą instancją. Przy zmianie listy możesz wybrać nowy cel.
  Przy braku wyników dla filtra sprawdź kolejną stronę lub zmień kierunek sortowania.
- **Dołącz** zachowuje dokładną parę miejsca i instancji. Przy pierwszym starcie
  aplikacja korzysta z dotychczasowego polecenia Flatpak. Gdy Sober działa,
  SoberPro pyta o zgodę na jego normalne zamknięcie. Po zakończeniu procesów
  i sprawdzeniu okien uruchamia grę ponownie. Może to przerwać niezapisany postęp.
  Samo otwarcie okna nie potwierdza połączenia. Wynik pochodzi z bieżącego logu gry.
- **Ustawienia → Zmiana serwera** pozwala wcześniej wyrazić zgodę na kolejne
  restarty po wyborze konkretnego serwera w aplikacji. Domyślnie opcja jest
  wyłączona. Zewnętrzny link zawsze wymaga potwierdzenia restartu.
  **Anuluj** zatrzymuje oczekujące kroki. Nie cofa wysłanego zamknięcia ani startu.
  Aplikacja nie zabija zawieszonego procesu. Przy błędzie zamknij Sober ręcznie
  i spróbuj ponownie. Serwer może być pełny lub zakończyć działanie w trakcie zmiany.
- Przycisk **Uruchom Sober** bez adresu podłącza nakładkę do istniejącego okna.
  **Sober** udostępnia diagnostykę, logi, ustawienia dostawcy i prywatne kopie
  pliku konfiguracyjnego. Przywracanie wymaga zamknięcia Sobera i potwierdzenia.

## Prywatność i statystyki

Historia, ulubione gry i statystyki są w `$XDG_DATA_HOME/soberpro/library.sqlite3`.
Kopie konfiguracji Sobera trafiają do `$XDG_DATA_HOME/soberpro/backups`.
Przy braku XDG_DATA_HOME obowiązuje `~/.local/share`. Wyłącz nagrywanie w ustawieniach,
aby zachować dotychczasową historię bez nowych wpisów. Aplikacja obserwuje bieżący log
w `~/.var/app/org.vinegarhq.Sober/data/sober/sober_logs`. Nie importuje starych sesji.
Wykres obsługuje wskaźnik i strzałki. Czasy są szacowane od chwili wykrycia połączenia
przy włączonej aplikacji. Start pośrodku gry lub restart panelu mogą skrócić albo podzielić sesję.

Wyszukiwanie i przeglądanie serwerów korzystają z publicznych usług Roblox i ich CDN.
Automatyczne pobieranie nazw gier uruchomionych poza aplikacją jest opcjonalne.
Bez niego nieznany tytuł zobaczysz jako ID miejsca. Możesz wybrać **Pobierz nazwę**.
Discord Rich Presence jest domyślnie wyłączony. Włącz go tylko z publicznym Application ID
własnej aplikacji Discord. Nie wklejaj tokenów ani sekretów. Osobno wybierz udostępnianie
tytułu, grafiki i czasu. Sober może mieć włączoną własną integrację.

## Powrót do 1.2

Zamknij SoberPro. Uruchom `python3 uninstall.py` z katalogu wersji 2.1.4,
potem `python3 install.py --isolated` z rozpakowanej poprzedniej wersji.
Deinstalator usuwa wyłącznie niezmienione pliki z manifestu. Zachowuje dane,
kopie i środowisko. Poprzednia wersja użyje wcześniejszych danych.
Zmiany zapisane w osobnym katalogu SoberPro pozostają dostępne po jego ponownej instalacji.

## Celownik

Oryginalny celownik podąża za kursorem w aktywnym oknie Sobera. Nie zastępuje
kursora systemowego ani nie przełącza na środek ekranu. W zakładce **Celownik**
znajdziesz bibliotekę, podgląd, import PNG i ustawienia z wersji 1.2.

### Motyw aplikacji

Kliknij ikonę suwaków → **Motyw aplikacji**. Domyślne **Automatycznie**
korzysta na KDE z kolorów Plasmy, a na labwc szuka palety DMS. Opcja
**Pobierz z DMS** wybiera ją także w innej sesji. Bez palety aplikacja użyje
kolorów KDE lub Qt. Pod listą widać aktywne źródło. **Systemowy (KDE / Qt)**
pomija DMS. Ręczne motywy to Leśna zieleń, Ocean, Bursztyn, Koral i Jasna mięta.
Wybór jest zapisywany. Kolor nakładki i PNG pozostają niezależne od motywu.

Paleta oraz wariant jasny/ciemny są odczytywane lokalnie i odświeżane przy
zmianie plików. SoberPro nie wymaga instalacji Matugen.

### Obsługa

1. Wybierz kartę Celownik. Kliknij miniaturę albo **Import PNG**.
   Wbudowane 70 wzorów działa bez sieci. Lista **Wszystkie** wybiera kategorię.
   Gwiazdka obok nazwy dodaje wzór do ulubionych, ta przy filtrze wyświetla ulubione.
2. Przeciągnij suwak albo wpisz wartość obok. `+` otwiera próbnik kolorów.
   PNG zachowuje własne kolory. Ikona krajobrazu przełącza tło podglądu.
   Bardzo duże obrazy są dopasowane do podglądu. Rozmiar w grze podano w px Qt.
3. Włącz przełącznik i kliknij **Uruchom Roblox**. F8 przełącza celownik.
   **Ukryj okno** usuwa panel z pulpitu, paska zadań i Alt+Tab. Nakładka
   i skrót działają dalej. Wybierz SoberPro z menu, aby wrócić do
   tego samego okna. Krzyżyk głównego okna kończy aplikację.
4. Ikona suwaków otwiera ustawienia. Wpisz np. `Ctrl+F8` i kliknij **Zastosuj**.
   Puste pole wyłącza skrót. Przesunięcia X/Y dotyczą gry, nie miniatur.
   Diagnostyka i eksport ostatnich 100 zdarzeń są dostępne w tym samym oknie.
   Możesz też włączyć **Automatycznie ukrywaj okno po uruchomieniu Robloxa**
   (domyślnie wyłączone). Wymaga potwierdzenia okna Sobera w XWayland.
   Samo przekazanie linku lub nieudany start nie ukrywa panelu.

Zapis automatyczny po 350 ms i przy normalnym zamknięciu. PNG: do 64 MiB i 16 MP,
kopiowane do `$XDG_DATA_HOME/soberpro/assets`. Kafelek PNG przywołuje
ostatni import. Wcześniejsze pliki można otworzyć przez Import PNG z tego katalogu.
Konfiguracja: `$XDG_CONFIG_HOME/soberpro/config.json`. Log rotacyjny:
`$XDG_STATE_HOME/soberpro/application.log`. Domyślne katalogi XDG:
`~/.local/share`, `~/.config`, `~/.local/state`.

## Pakiety systemowe

Potrzebne są python-xlib oraz PyQt6 QtCore, QtGui, QtWidgets, QtNetwork i QtSvg.
Przy brakach sprawdź nazwy pakietów w swojej dystrybucji.

- Fedora: `python3-pyqt6 python3-xlib xcb-util-cursor xorg-x11-server-Xwayland flatpak`
- Void glibc: `python3-pyqt6 python3-pyqt6-gui python3-pyqt6-widgets
  python3-pyqt6-network python3-pyqt6-svg python3-xlib xcb-util-cursor xorg-server-xwayland flatpak`

Bez usług, zmian uprawnień Flatpaka i reguł compositora. Polecenie startowe gry to
`flatpak run --socket=x11 --nosocket=wayland org.vinegarhq.Sober`.
W menu dostępna jest też akcja bezpośredniego uruchomienia gry. Zachowano
obsługę `roblox:` i `roblox-player:` bez zmiany domyślnego handlera.
`python3 uninstall.py` usuwa niezmienione pliki z manifestu, zostawia dane i venv.

## Skróty compositora

XGrabKey może być niedostępne przy przechwyceniu klawiatury przez grę.
Wtedy wyczyść skrót aplikacji i przypisz w compositorze polecenie
`~/.local/bin/soberpro toggle` (użyj pełnej ścieżki).
Pozostałe polecenia: `show`, `launch`, `mode enabled`, `mode disabled`,
`diagnose`. Stare `mode follow` pozostaje aliasem `mode enabled`.
Dla panelu F9 użyj polecenia `~/.local/bin/soberpro quick` w KDE lub labwc. Wyczyść wtedy skrót panelu w ustawieniach SoberPro.

Nakładka pojawia się nad aktywnym normalnym oknem Sobera, również nad jego
ekranem startowym, gdy kursor jest w środku. Nie zmienia oryginalnego
celownika gry. Pełny restart serwera XWayland może wymagać restartu Qt.
Natywne okna Wayland wymagają ponownego uruchomienia gry z obsługą X11.
