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
