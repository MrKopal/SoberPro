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

## Publikacja i rozwój

9. Stabilne wydanie zainstalowane i opublikowane na https://github.com/MrKopal/SoberPro
przez lokalne gh konta MrKopal. Repozytorium pozostaje PRIVATE.
https://github.com/MrKopal/SoberPro/releases/tag/v2.1.1
main i v2.1.1 wskazują d44fdae42e48c9e3cad95eedb45cf04348608ad8.
Wszystkie cztery pobrane pliki identyczne bajtowo, tar.gz ma 230394 bajty.
SHA-256 e17675ccc0c599dbb34488684fa0a545f25dfe4a52cc079cc5fa45e459bfda78.
Gałąź domyślna school-work pozostała bez zmian. Rozwój jest oddzielony od instalacji.
- 9. Na develop przygotowano punkt wznowienia. Następny krok to izolowane testy dokładnych filtrów.
- 10. feature/server-filters, 2.2.0-dev. 85/85 PASS. Publiczne MM2, 15 z 50 zgodnych z dokładnie 2, ten sam serwer potwierdzony drugim zapytaniem. Zmiana zaludnienia i anulowanie sprawdzone w testach. Następnie panel F9, bez zmian na main.
- 11. feature/quick-overlay, 91/91 PASS. Xvfb potwierdził panel F9 i Esc, KWin potwierdził IPC i powrót fokusu na testowym oknie także pełnoekranowym. Symulowane F9 pod KWin nie otworzyło panelu. W grze sprawdzenie fizycznego skrótu pozostaje otwarte. Następnie osobna integracja kontaktów.

12. Funkcję kontaktów zachowano na osobnej gałęzi feature/join-friend.
Obie listy znajomych zwróciły HTTP 403. Na 97 testów tej gałęzi wszystkie przeszły.
Potwierdzono anonimowy odczyt publicznego profilu, statusu i awatara.
Faktyczne dołączenie do znajomego pozostaje niezweryfikowane.
- 13. Na develop weryfikowane są filtry i panel, bez integracji kontaktów i bez instalacji na pulpicie. Stabilne wydanie pozostaje v2.1.1.
- 13. Panel w MM2 widoczny. Ręczny wybór utracił potwierdzenie, poprawnie zablokowano zamknięcie. Nowy test wykazał, że automatyczny wybór wymaga odświeżenia całej strony przed losowaniem. Po poprawce 93/93 PASS. Przed próbą rzeczywistego automatycznego wyboru z panelu.

13. Na develop panel i automatyczny wybór z dokładnie 2 graczami zadziałały w MM2.
Pierwsza próba ujawniła utratę dopasowania, druga wymagała wznowienia sondy
testowej z potwierdzonym PID po chwilowo niepełnych danych Flatpaka.
Połączenie z docelową instancją potwierdzone po 6,590 s. Klient publiczny
pobrał dwie strony i jedno sprawdzenie. Zainstalowana nakładka była aktywna
przed i po. Brak pozostałych instancji gry. Test kontrolny bazy wykazał jedną
dodatkową sesję MM2 i zero utraconych lub zmienionych wcześniejszych wpisów.
Testy instalacji i usuwania paczki rozwojowej w izolacji, ShellCheck i 4 Bats PASS.

14. DEFERRED. Nie tworzono wydania 2.2.0. Symulowane F9 na docelowym typie
compositora nie otworzyło panelu. Brak potwierdzenia pełnej integracji nakładki
rozwojowej w samodzielnej grze oraz importu znajomych. Na pulpicie działa 2.1.1.
Prototyp kontaktów 206dfd9 opiera się na 4975406, sprzed poprawki a3bc37e.
Do dalszej integracji użyj osobnej gałęzi od develop i przenieś tylko różnice
kontaktu po audycie. Nie zastępuj wersji stabilnej.
- 14. Przed osobną publikacją develop i feature/join-friend. Sprawdzić całe historie, uprawnienia, prywatność oraz zgodność zdalnych gałęzi.
- 15. Zdalne develop i feature/join-friend zgodne z 6d20051 oraz 206dfd9 przed raportem. Raport i dalsze kroki są w FINAL_REPORT.md. Kontynuować na develop od testu KWin. Wydaniem produkcyjnym pozostaje v2.1.1.
