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
