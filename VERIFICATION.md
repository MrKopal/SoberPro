# Weryfikacja SoberPro 2.1.1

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

## Kontrola po instalacji wydania 2.1.1

| Zakres | Wynik | Dowód |
| --- | --- | --- |
| Testy automatyczne | PASS | 76/76 unittest w wydzielonej sesji KWin, 4/4 Bats, ShellCheck |
| Czysta instalacja i aktualizacja | PASS | Rozpakowanie tar.gz i instalacja, usunięcie, później aktualizacja z 2.1.0 przez instalator tar, pulpit i IPC w oddzielnym katalogu domowym |
| Wpis pulpitu, zgodność starszych skrótów | PASS | desktop-file-validate, gtk-launch, PID i katalog procesu, oba polecenia show, przełączenie i przywrócenie trybu, log bez błędów |
| Stan po instalacji | PASS | 30 sum manifestu, 23 moduły zgodne z main, 22 pola ustawień i logiczna zawartość bazy zgodne w chwili instalacji |
| Pliki PNG użytkownika | UNVERIFIED | Standardowe katalogi nie zawierały osobnych plików. Import i migracja przykładowego PNG przeszły |
| Publikacja | PASS | Zgodne main, tag, wersja, widoczność prywatna, rozmiary i bajty czterech pobranych załączników |

## Rozwój po v2.1.1

| Zakres | Wynik | Dowód |
| --- | --- | --- |
| Filtry | PASS | 85 testów na gałęzi filtrów, potwierdzony publiczny serwer 2-osobowy. Jedna strona i jedno sprawdzenie |
| Panel i hop | PASS | 91 testów na gałęzi panelu i 93 po poprawce. Odrzucenie utraconego celu, brak podmiany przy ręcznym wyborze, automatyczny wybór po odświeżeniu |
| F9 i Esc | PARTIAL | Xvfb otworzył i zamknął panel. Próba syntetycznego F9 na wirtualnym KWin nie otworzyła panelu. Brak testu fizycznego F9 w grze |
| Fokus i ukrywanie | PASS | Wirtualny KWin z testowym oknem X11 i poleceniem quick, przywrócenie fokusu w oknie i na pełnym ekranie. Położenie przy ujemnych współrzędnych sprawdzone w testach |
| Panel w grze | PASS | Otwarty przez kontroler w rzeczywistej grze, bez wysyłania klawiszy. Wznowiono pomiar z tym samym PID po błędzie sondy podczas rejestracji Flatpaka. Potwierdzono PID i zgodność pierwotnego celu z logiem |
| Zmiana z filtrem dokładnie 2 | PASS | Dwie strony po 50 i ostatnie sprawdzenie, 38 pasujących pozycji przed odświeżeniem. Jedna instancja, cel potwierdzony, nakładka aktywna przed i po. W tej próbie celownik zapewniała instalacja v2.1.1. Zamknięcie 0,780 s, do uruchomienia 0,020 s, okno 2,903 s, połączenie 2,512 s, łącznie 6,590 s |
| Lista znajomych | BLOCKED | HTTP 403 obu anonimowych list. Brak obsługiwanej autoryzacji w tej aplikacji |
| Kontakty | PARTIAL | 97 testów na osobnej gałęzi. Publiczny profil, status i awatar odczytane. Przejście na serwer znajomego sprawdzone wyłącznie w symulacji |
| Wydanie 2.2 | DEFERRED | Skrót na docelowym KWin i działanie całej wersji rozwojowej bez współpracującej instalacji stabilnej wymagają osobnej weryfikacji |
