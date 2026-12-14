# SoberPro · postęp prac

Cel to przywrócenie sprawdzonych połączeń i wydanie prywatne. Gałąź recovery/stable
powstała z niezależnego drzewa cf02bbb odtworzonego z archiwum 2.0.0.
Gałęzie school-work i lokalna backup/interrupted-build zachowują 2c2f84e.
Pełna kopia lokalna i suma są w ~/.local/state/soberpro-recovery/20261214-2k4mCC.
Zainstalowany wcześniej 2.1.0, dwa pliki różnią się od źródeł. Testy nowego wydania w toku.
Poprzednia sesja przerwała kontrolę PID z powodu limitu akceptacji. Wznowiono
z nowymi uprawnieniami. Lokalny gh potwierdził MrKopal i prywatne MrKopal/SoberPro.
Na początku dostępna była tylko gałąź school-work. Brak opublikowanej wersji stabilnej.

## Dziennik weryfikacji

- 0–1. Pełna kopia czytelna, pliki instalacji 35/35, pięć archiwów zgodnych z sumami.
  Archiwum 2.0 zawiera menedżer sesji, bibliotekę i nakładkę bez rozszerzeń 2.1.
  Następne kroki to uruchomienie i przełączenie serwera.
- 2. Test odtworzył fałszywy sukces po pojawieniu się okna. Naprawiono rozpoznawanie miejsca bez ID serwera, zachowano oryginalne argv. Testy zimnego startu i blokady duplikatów przeszły. Test gry w toku.
- 3. Sprawdzono anulowanie, duplikaty, utratę procesu, pidfd i ponowne dołączenie w testach. Wymagany jest PID nowego klienta. Zapamiętanie zgody jest opcjonalne. Trwa naprawa limitów API.
- 4. Kandydat 2.1.1. 74 testy PASS na izolowanym KWin. Limit trzech odczytów stron na 60 s, współdzielenie pobrań, ręczna paginacja, odrzucanie starych wyników. Przed testem MM2 i nakładki. Instalacja i GitHub bez zmian.
- 5. MM2 PASS dla dwóch dokładnych serwerów i startu miejsca. Nakładka widoczna po restarcie, ruch i F8 potwierdzone na Xvfb. Brak testu samej roli Sheriff. Wszystkie sesje testowe zamknięte. Następnie pełna regresja.
- 6. 76/76 testów regresji PASS w KWin. Publiczne API PASS, 12 wyników i ikon, trzy strony po 50 serwerów. Rejoin sprawdzony w symulacji. Następnie paczka i audyt przed wdrożeniem.
- 7. Tar i tar.gz zweryfikowane, 76 testów i 4 Bats PASS, ShellCheck PASS. Instalacja od zera, lokalna aktualizacja z 2.1.0, IPC i odinstalowanie w izolacji PASS. Audyt historii i paczki bez sekretów. Przed aktualizacją pulpitu, kopia before.tar ponownie zweryfikowana.

## Stan wydania v2.1.1 na recovery/stable

Punktem stabilnym jest to wydanie. Testy i ograniczenia są w VERIFICATION.md.
Zainstalowano z paczki, uruchomiono z menu i potwierdzono PID, katalog instalacji,
wpis wersji w logu, działanie IPC i powrót wszystkich 22 ustawień po przełączeniu.
Zgodne 30 plików manifestu, 23 moduły źródłowe i zawartość bazy. Nie znaleziono
osobnych plików PNG użytkownika w standardowych katalogach zasobów.
Pomiar z widocznym panelem bez gry wyniósł 0,340 s do okna, 1,05% jednego CPU
w 20 s oraz 114252 KiB RSS na końcu. Log bez błędów i ostrzeżeń.
Nie ma otwartych błędów krytycznych w wykonanych testach. Rola Sheriff,
fizyczne skróty w grze, Void i labwc pozostają do weryfikacji.
Bieżące informacje po publikacji znajdziesz na gałęzi develop.
- 8. Instalacja i pulpit PASS. Następny krok to weryfikacja uprawnień, publikacja main i tagu v2.1.1 w prywatnym repozytorium oraz sprawdzenie plików wydania.

## feature/gpu-manager · baza d44fdae, kopia backup/pre-gpu-d44fdae

1. Inwentaryzacja PCI/DRM, zasilanie, polityka i zapis JSON. 6/6 testów GPU PASS
   w /tmp/gpu-test. Void glibc wykrył Intel 8086:9bca i915. Hybrydy symulowane.
   Następnie integracja SessionManager, próba Flatpak i panel.
2. SessionManager i panel Grafika i wydajność gotowe. 89/89 unittest PASS
   na Void glibc (w tym 76 regresji, instalator X11 i socket). Bats 4/4,
   ShellCheck PASS. Próby w piaskownicy Sober 1.8.0 dla Intel GL i Vulkan PASS.
   Bez gry, brak dowodu renderowania i fizycznych hybryd. Następnie dokumentacja,
   audyt historii i paczki, publikacja tylko gałęzi funkcji.
3. Doprecyzowano klasyfikację AMD RX Vega i kontrolę węzła NVIDIA. PASS 90/90,
   4/4 Bats, ShellCheck i sumy paczki gpu-preview. Skan wzorców sekretów w plikach
   i historii bez trafień. Nie publikować wydania. Po wypchnięciu feature/gpu-manager
   wykonać próby z VERIFICATION.md na Fedorze i laptopie Intel + GTX 1650.
   Brak potwierdzenia renderera gry, Sheriff, F8 w grze, labwc i DMS.

## Wydanie produkcyjne 2.1.2 · GPU Manager

Baza e4e13c2, zdalny main d44fdae bez rozbieżności. Automatyczny wybór jest
domyślny. Pozostają mechanizm kontrolowanego restartu i dokładne cele serwera.
Na Void glibc PASS 90/90 unittest bez pominięć, 4/4 Bats i ShellCheck.
Instalator z paczki 2.1.2 PASS na czystym koncie testowym i przy aktualizacji
z 2.1.1 w oddzielnych katalogach HOME. Potwierdzono wersję, wpis pulpitu,
kopię, zgodność sum konfiguracji i PNG. Poprzednie wydanie pozostaje do powrotu.
Po publikacji sprawdzić GTX 1650 w grze na labwc/DMS oraz Fedorę według
VERIFICATION.md. Nie potwierdzono fizycznego renderowania na NVIDIA.
