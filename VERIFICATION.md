# Weryfikacja SoberPro 2.1.3

## Quick Overlay · 14 grudnia 2026

Void glibc, Python 3.14.8, Qt 6.12.1, tryb offscreen. Z 117 testów
115 przeszło, instalator zatrzymał się na próbie połączenia z ekranem X11,
a test lokalnego połączenia Discord pominięto z powodu blokady gniazd.
Oddzielne testy instalatora z zastąpioną kontrolą zależności przeszły.
Cztery przypadki install.bats wykonano w Bash bez programu Bats. ShellCheck przeszedł.

Sprawdzono sygnał skrótu F9, Esc, żądanie przywrócenia fokusu, wzory celownika,
filtry, anulowanie, obsługę limitów i dokładne cele na kontrolowanych danych.
Testy SessionManager obejmują zgodę, uruchomienie na zimno, blokadę duplikatów,
zakończenie obu procesów oraz wybór GPU. Nie zmieniono launcher.py ani switching.py.

Do sprawdzenia na komputerze z grą pozostają fizyczne F8 i F9, fokus po Esc
w oknie i na pełnym ekranie, ruch celownika Sheriff w MM2, KDE, labwc/DMS,
instalacja z XWayland oraz rzeczywiste użycie GTX 1650 przed i po zmianie serwera.
Sprawdź też połączenie z publicznym serwerem dla dwóch graczy i znajomego.
W tej sesji nie było sieci. Wcześniejsze próby anonimowego pobrania listy
znajomych zwracały 403. Przy odmowie użyj lokalnych kontaktów. Brak danych
o instancji powinien uniemożliwić dołączenie bez zamykania gry.

## Poprzednie wydanie 2.1.1

Środowisko testowe z 14 grudnia 2026 obejmowało Fedorę 45, KDE Plasma,
Wayland z XWayland, Flatpak Sober 1.8.0, Python 3.15.2 i Qt 6.11.2.
Test z prawdziwą grą użył komponentów aplikacji, osobnej bazy i tymczasowej
zgody wyłącznie dla własnej instancji. Sukces wymagał wpisu Joining game,
utworzenia replikatora, zgodnego miejsca, identyfikatora instancji dla
konkretnego serwera i PID nowo uruchomionego procesu.

| Próba MM2 | Zamykanie | Po wyjściu do startu | Okno | Łączenie | Razem z kontrolami |
| --- | --- | --- | --- | --- | --- |
| Wybór serwera przy wyłączonej grze | — | — | 4,819 s | 2,054 s | 6,917 s |
| Zmiana na inny serwer | 0,368 s | 0,014 s | 2,985 s | 2,013 s | 5,446 s |
| Start z samym ID miejsca | — | — | 3,327 s | 1,579 s | 4,951 s |

Pojedyncze pomiary, bez gwarancji czasu. Jedno zapytanie o 50 serwerów
wystarczyło do obu wyborów. Obserwacja Flatpaka co 220 ms wykazała maksymalnie
jedną instancję. Po testach potwierdzono brak gry. Bez automatyzacji rozgrywki.

| Funkcja | Wynik | Dowód i granice |
| --- | --- | --- |
| Start panelu, lista, dokładny cel, zmiana, start gry | PASS | Kontrola trzech sesji MM2 w logu |
| Podwójne kliknięcie i inny cel podczas przełączenia | PASS | Przyciski i obsługa żądań w teście MM2, blokada w testach |
| Celownik i powrót po zmianie | PASS | Widoczność w aktywnym oknie i pusty kształt wejścia X11 we wszystkich sesjach |
| Ruch i F8 | PASS | Oddzielny serwer Xvfb, dwa położenia kursora, wyłączenie i włączenie skrótem. Wirtualny KWin nie przemieścił wskaźnika testowego |
| Rola Sheriff w grze, fizyczne F8 podczas gry | UNVERIFIED | Nie sterowano grą ani klawiaturą użytkownika |
| Presety, PNG, trwałość ustawień i motywy | PASS | Testy renderowania, importu, zapisu i palet |
| Void glibc, musl, sesja labwc i rzeczywisty DMS | UNVERIFIED | Nie powtarzano testów na tych systemach |
| Filtr dokładny, F9, znajomi | DEFERRED | Poza stabilną paczką |
| Rejoin, błędny serwer, wygaśnięcie i ponowna próba | PASS | Symulowane zdarzenia, ta sama para identyfikatorów, brak losowego zastępstwa. Rzeczywiste ponowne wejście na ten sam serwer UNVERIFIED |
| Zamknięcie, przerwanie, timeout i konflikt instancji | PASS | Testy pidfd na dwóch procesach, błędów i anulowania bez wymuszania zamknięcia |
| Wyszukiwanie, miniatury, lista i sortowanie | PASS | Publiczne API, 12 wyników i ikon, 50 + 50 rosnąco i 50 malejąco |
| Filtry, offline, timeout, HTTP 429 i duplikaty | PASS | Odpowiedzi kontrolowane, wygasłe strony i anulowanie po nawigacji |
| Migracja i deinstalacja | PASS | Testy z oddzielnym katalogiem domowym |
| Rzeczywisty powrót na ten sam serwer i niedostępny serwer | UNVERIFIED | Nie powtarzano wejść dla testu błędu |

## Powtórzenie testów

W katalogu źródłowym po instalacji zależności wykonaj poniższe polecenia.
Testy nie wymagają konta. Uruchom w oddzielnej sesji graficznej z X11 lub
XWayland i prywatnym katalogiem XDG_RUNTIME_DIR, aby przetestować także instalator.
Wymagane są programy Flatpak i Xwayland. Sprawdź liczbę pominiętych testów.

```sh
python3 -B -m unittest discover -s tests -v
shellcheck install.sh packaging/install-archive.sh.in
bats tests/install.bats
```

Opcjonalnie `PYTHONPATH=. python3 -B tests/live_roblox.py` odpyta publiczny
katalog i trzy strony bez uruchamiania gry. Odczekaj pełne okno limitu API
po poprzedniej próbie. Testy `run_nested.py` wymagają labwc, wlrctl i grim.
Testy ręczne gry są widoczne na koncie. Zacznij przy wyłączonej grze, wybierz
serwer, sprawdź komunikat potwierdzenia, wybierz inny i potwierdź restart.
Porównaj wpisy bieżącego logu lokalnie. Sprawdź aktywne okno, celownik i F8.
Nie udostępniaj logów ani identyfikatorów sesji.

## Wydanie 2.1.2 · GPU Manager

Void Linux glibc 2.41, Python 3.14.8, Qt 6.12.1, PyQt6 i python-xlib w tymczasowym
venv. PASS 90/90 unittest bez pominięć (76 istniejących i 14 nowych), 4/4 Bats,
ShellCheck. Qt offscreen poza próbą xcb instalatora. Instalacja, aktualizacja
i deinstalacja w tymczasowym HOME. Stabilne wyniki gry powyżej dotyczą 2.1.1.

PCI i lspci potwierdziły tylko Intel Comet Lake UHD 8086:9bca, 0000:00:02.0,
i915, renderD128. Wymuszono wyłącznie próbę dla fizycznej karty w powłoce
Flatpak Sober 1.8.0. Odczyt zmiennej DRI_PRIME, dostęp do węzła i kontrole
plików OpenGL oraz Vulkan PASS. Normalny start na jednej karcie pomija próbę.
Nie tworzono kontekstu graficznego ani nie uruchamiano gry. Hybrydy NVIDIA,
AMD i Intel, wiele kart i odczyt liczników procesu sprawdzono w symulacji.

### Kryteria i źródła

[Mesa](https://docs.mesa3d.org/envvars.html) używa adresu pci-DDDD_BB_SS_F.
Dla Vulkan dodajemy ! i wymagamy warstwy wyboru urządzenia. Dla OpenGL bez !.
[NVIDIA PRIME](https://download.nvidia.com/XFree86/Linux-x86_64/570.169/README/primerenderoffload.html)
wymaga tutaj jednej karty z modułem nvidia. Do __NV_PRIME_RENDER_OFFLOAD=1
dodajemy __GLX_VENDOR_LIBRARY_NAME=nvidia przy use_opengl lub
__VK_LAYER_NV_optimus=NVIDIA_only dla preferencji Vulkan. Zachowujemy X11 również
na Wayland przez XWayland. Natywny Wayland pozostaje poza zakresem.
[Flatpak](https://docs.flatpak.org/en/latest/flatpak-command-reference.html)
otrzymuje --env tylko przy danym wywołaniu. Próba wymaga zgodnego
[rozszerzenia NVIDIA](https://docs.flatpak.org/en/latest/extension.html)
i typowych ścieżek runtime x86_64. Inny układ plików może spowodować zachowawczy
powrót do wyboru systemu. Test dostępności nie gwarantuje działania sterownika.
[switcherooctl](https://man.archlinux.org/man/switcherooctl.1.en) jest pomocniczy.
Nie uruchamiamy drugiego menedżera startu ani nie polegamy na numerach kart.

Odczyt /proc dotyczy child-pid instancji zgodnej z PID ostatniego uruchomienia.
[Dodatni czas silnika DRM](https://docs.kernel.org/gpu/drm-usage-stats.html)
oznacza zarejestrowaną pracę, nie dowodzi wyłączności GPU ani aktualnego FPS.
Brak dostępu, osobny proces renderera, brak liczników lub PID oznacza brak
potwierdzenia. Samo otwarcie urządzenia, nazwa GPU w wykazie Vulkan, obecność
procesu w nvidia-smi lub wpis inicjalizacji w logu nie wystarczają.

### Próba sprzętowa po wydaniu

1. Na Fedorze i laptopie Intel + GTX 1650 sprawdź lspci -nnk, flatpak --gl-drivers
   i flatpak list --runtime. Zamknij panel i grę, uruchom python3 -B -m soberpro show
   ze źródeł z zależnościami. Porównaj wykaz i tryb domyślny systemu.
2. Ustaw Automatyczny. Uruchom konkretny serwer, zmień na drugi i wróć przez
   historię. Potwierdź dokładne ID i nowy PID, brak dwóch klientów, celownik,
   F8 i ruch Sheriff. Po każdym starcie odśwież diagnostykę. Sprawdź bieżący
   renderer w logu gry, jeśli dostępny. Na laptopie porównaj PID z nvidia-smi.
3. Powtórz dla oszczędzania, wyboru ręcznego i obu backendów Sobera.
   Zmiana trybu podczas gry nie powinna zmienić PID. Zamknij i otwórz panel,
   sprawdź zapis, przywróć ustawienia. Zapisz wyniki osobno dla X11 i XWayland.
