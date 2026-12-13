# SoberPro 2.1

Aplikacja PyQt6 dla użytkowników Sobera na Linuksie. Łączy dotychczasowy ruchomy
celownik z katalogiem Roblox, przeglądarką serwerów i lokalną historią gier.
Interfejs pozostał po polsku.

![Przegląd SoberPro w motywie Leśna zieleń](SoberPro-2.1.png)

[Architektura i źródła](RESEARCH.md) · [Testy i ograniczenia](VERIFICATION.md)

## Instalacja i aktualizacja

Zamknij poprzedni panel. W sesji graficznej umieść trzy pliki wydania w jednym katalogu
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
tar -xf SoberPro-2.1.0-Linux.tar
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
Testy wykonano na Fedorze z KDE oraz labwc. Void i musl wymagają osobnego sprawdzenia.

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

## Quick Overlay

Podczas gry naciśnij **F9**. Drugie F9 lub **Esc** zamyka panel. SoberPro musi działać
w tle. Możesz ukryć jego okno ikoną oka. Krzyżyk kończy proces.
**Ustawienia → Quick Overlay** pozwala zmienić skrót, wyłączyć go pustym polem
i wyświetlić podgląd. Jeśli dawny skrót celownika używa F9, wybierz inny dla panelu.

![Panel w grze na przykładowych danych](SoberPro-Quick.png)

- **Zmień serwer → Dokładna liczba graczy → 2 → Dołącz** losuje wolny
  serwer z dwiema osobami. Pomija bieżący serwer i preferuje nieodwiedzane
  przez ostatnią dobę. Możesz też wybrać najmniej lub najwięcej osób w wynikach,
  losowanie, zakres albo zapisany filtr.
- **Serwery** otwiera tę samą przeglądarkę co aplikacja. **Połącz ponownie**
  kieruje do dokładnie tej samej instancji, jeśli gra nadal ją udostępnia.
- **Celownik** przełącza nakładkę, pokazuje wzory i otwiera pełny edytor.
  Gdy panel ma fokus, celownik pozostaje ukryty. Wraca po aktywacji gry.
- Nazwa, grafika, czas sesji i przyciski zależą od danych bieżącej gry.
  W przypadku nieznanej gry wybierz pobranie nazwy i ikony. Automatyczne
  zapytania o metadane innych gier nadal wymagają włączenia w ustawieniach.

### Znajomi

W panelu wybierz **Dołącz do znajomego**, podaj login lub ID i kliknij **Dodaj**.
Do 50 kontaktów przechowujesz lokalnie. Masz wyszukiwanie, ulubionych, filtry
online i dostępnego celu oraz listę potwierdzonych dołączeń przy włączonej historii.
SoberPro wysyła podane identyfikatory do Roblox w celu pobrania profili,
awatarów i dozwolonych danych o statusie.

Roblox [wymaga uwierzytelnienia do listy znajomych i wprowadza je dla obecności](https://devforum.roblox.com/t/official-list-of-deprecated-web-endpoints/62889?page=5).
SoberPro nie importuje automatycznie listy z konta i nie odczytuje ciasteczek.
Brak odpowiedzi oznacza nieznany status. Sam login nie wystarczy do dołączenia.
Jeśli Roblox ujawni miejsce i serwer, aplikacja sprawdza jego dostępność na
dwóch stronach publicznych wyników i ponownie odpytuje status znajomego.
Prywatne, ukryte i niepotwierdzone cele są pomijane. Roblox może odmówić połączenia.

### Skróty KDE i labwc

F9 działa automatycznie dla aktywnych okien X11 i XWayland, gdy serwer zezwala
na rejestrację. Dla gier przechwytujących klawiaturę skorzystaj z polecenia
`~/.local/bin/soberpro quick`. Uruchomi też aplikację w tle, jeśli jest zamknięta.
Wyłącz wewnętrzny skrót panelu przed przypisaniem tej samej kombinacji w systemie.
W KDE wybierz **Ustawienia systemowe → Skróty → Dodaj polecenie**, wpisz pełną
ścieżkę i argument `quick`. Menu SoberPro zawiera też akcję **Quick Overlay**.
W labwc dodaj poniższy wpis do istniejącej sekcji `<keyboard>` w
`~/.config/labwc/rc.xml`, podmień ścieżkę i wykonaj `labwc --reconfigure`.
Zastąp istniejące przypisanie F9, jeżeli jest zajęte.

```xml
<keybind key="F9">
  <action name="Execute" command="/ścieżka/do/.local/bin/soberpro quick" />
</keybind>
```

DMS korzysta ze skrótów kompozytora. Wywołanie systemowe nie daje dostępu do geometrii
natywnej gry Wayland. Użyj Sobera uruchomionego przez SoberPro z obsługą XWayland.
W trybie pełnoekranowym o kolejności okien i przekazaniu fokusu decyduje kompozytor.

## Gry i serwery

- **Przegląd** pokazuje wykrytą instalację, grę, czas sesji, stan nakładki i ostatnią aktywność.
  Alt+1 do Alt+9 wybiera stronę. Ctrl+K przenosi do wyszukiwarki.
- **Odkrywaj gry** przyjmuje nazwę, publiczny adres strony gry lub ID.
  Dla MM2 wpisz `place:142823291` lub `universe:66654135`. Sama liczba najpierw
  oznacza miejsce. Gwiazdka zapisuje grę lokalnie. Opis rozwija tekst gry.
- **Serwery** oferują dokładną liczbę osób, minimum, maksimum, przedział domknięty,
  puste serwery, prawie puste (0–2) i prawie pełne (od 75%). Użyj przycisków 0–5
  lub wpisz liczbę do limitu gry. Dostępne są sortowanie oraz ukrywanie pełnych,
  aktualnego i odwiedzonych serwerów. Filtry zapisują się osobno dla każdej gry.
- Aplikacja automatycznie pobiera po dwie strony do 50 pozycji, a **Skanuj dalej**
  wczytuje następną partię. Obowiązuje limit 30 stron na wyszukiwanie.
  **Wstecz** i **Dalej** przeglądają zebrane wyniki po osiem pozycji.
  **Anuluj** zatrzymuje skanowanie. **Odśwież** pomija 20-sekundową pamięć podręczną.
  Wyniki dotyczą sprawdzonej części listy. API może pominąć puste lub inne serwery.
  Po błędzie 429 poczekaj czas wskazany w komunikacie.
- Przed połączeniem z listy aplikacja odświeża stronę źródłową. Jeśli wybrany
  serwer zniknął, jest pełny albo przestał spełniać warunki, uruchomienie zostaje
  wstrzymane. Gracze mogą dołączyć lub wyjść jeszcze w trakcie łączenia.

![Serwery z dwiema osobami na danych przykładowych](SoberPro-Servers.png)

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

Zamknij SoberPro. Uruchom `python3 uninstall.py` z katalogu wersji 2.1,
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
3. Włącz przełącznik i kliknij **Launch Roblox**. F8 przełącza celownik.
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
Pozostałe polecenia obejmują `quick`, `show`, `launch`, `mode enabled`, `mode disabled`,
`diagnose`. Stare `mode follow` pozostaje aliasem `mode enabled`.
Jeśli ręcznie ustawiono dawny skrót F9 w compositorze, można go usunąć.

Nakładka pojawia się nad aktywnym normalnym oknem Sobera, również nad jego
ekranem startowym, gdy kursor jest w środku. Nie zmienia oryginalnego
celownika gry. Pełny restart serwera XWayland może wymagać restartu Qt.
Natywne okna Wayland wymagają ponownego uruchomienia gry z obsługą X11.
