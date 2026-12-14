# Raport odzyskania SoberPro · 14 grudnia 2026

**Wydanie 2.1.1 jest zainstalowane i uruchomione.** Przełączenie dwóch
konkretnych publicznych serwerów MM2 potwierdzono w logu. Wydanie zawiera
ruchomy celownik, klasyczne filtry i kontrolowane przełączanie. Panel F9
oraz dokładne filtry są w rozwoju. Prototyp kontaktów jest osobny.

## Kod i publikacja

- [Repozytorium prywatne](https://github.com/MrKopal/SoberPro) i
  [wydanie v2.1.1](https://github.com/MrKopal/SoberPro/releases/tag/v2.1.1).
  Lokalny GitHub CLI potwierdził aktywne konto MrKopal, właściciela, adres
  HTTPS i PRIVATE. Do uwierzytelnienia Git użyto gh w odrębnej konfiguracji.
- [main](https://github.com/MrKopal/SoberPro/tree/main), lokalne recovery/stable
  i tag v2.1.1 wskazują **d44fdae42e48c9e3cad95eedb45cf04348608ad8**.
  GitHub Release nie jest wersją wstępną ani roboczą. Wszystkie cztery
  załączniki pobrano i porównano bajtowo. Nie zmieniano domyślnej school-work.
- Kod odtworzono z archive/2.0/SoberPro jako niezależne drzewo
  cf02bbb653d499641db160df622d956f4e92d92e. Zachowano oryginalną wersję
  2c2f84eb0ab402b1aa5713303beca4ef207f1583 na school-work oraz lokalnej
  backup/interrupted-build. Oddzielny katalog roboczy można odnaleźć przez
  `git worktree list`. W bieżącej kopii jest na nim develop.
- [develop](https://github.com/MrKopal/SoberPro/tree/develop) zawiera
  filtry z 69cfcad, Quick Overlay z 4975406 i poprawkę wyboru z a3bc37e.
  Zweryfikowany zdalny punkt integracji przed tym raportem to
  6d20051fdc03f9e203f84714ddbc7f853e9ae32f.
  [feature/join-friend](https://github.com/MrKopal/SoberPro/tree/feature/join-friend)
  wskazuje 206dfd923a0288792592e0b0998a61e9c372ee72 i wymaga przeniesienia
  zmian na nowszą bazę przed dalszą integracją. feature/server-filters
  i feature/quick-overlay pozostają lokalnymi punktami odzyskiwania.
- Kontrola objęła wszystkie commity, unikatowe bloby, ścieżki i metadane
  publikowanych historii, indeks, reguły ignorowania, obraz panelu, ikonę,
  notatki wydania i 51 pozycji paczki. Zweryfikowano ręcznie wskazania
  skanera dotyczące przykładowego SSH i niedozwolonych adresów w testach.
  Nie znaleziono sekretów. Nie wysyłano historii kopii, środowisk, baz,
  logów, plików gry ani kodu zewnętrznych aplikacji. Zależności i ich
  licencje pozostają odrębne. SoberPro jest projektem niezależnym.

## Diagnoza i poprawki

Polecenie startowe Flatpaka w lokalnych 2.0 i 2.1 było identyczne.
Nie da się ustalić konkretnego powodu historycznej odmowy połączenia.
Odtworzono fałszywy sukces po samym otwarciu okna przy wejściu do gry.
Wersja eksperymentalna dodatkowo mogła zużyć trzy zapytania przy jednym
wyborze i odrzucić poprawny serwer po przemieszczeniu na inną stronę.

- `soberpro/launcher.py`, `application.py` i `settings.py` sprawdzają
  nowy proces i miejsce, a przy wyborze instancji również jej identyfikator.
  Zachowano pierwotny adres i backend restartu. Dodatkowa zgoda na przyszłe
  restarty jest dobrowolna. Po zamknięciu WM_DELETE_WINDOW sprawdzane są
  oba pidfd, stan Flatpaka i okna. Nie wymusza się zamknięcia.
- `roblox.py` i `discovery.py` współdzielą odczyty, ograniczają żądania
  listy do trzech w ruchomych 60 s i używają pamięci przez 10 s.
  Ponowienia mają limit i losowe rozproszenie. 429 respektuje nagłówki
  Retry-After i x-ratelimit-reset. Stare operacje nie zastępują nowego widoku.
- `ui.py`, `__init__.py`, `install.py`, `build_release.py` i szablon
  instalatora obejmują wersję, polskie etykiety, zachowanie danych, obsługę
  starych modułów i tar.gz. Zmieniono też testy aplikacji, instalacji, usług
  i przełączania, dokumentację i .gitignore. Pełne wykazy dla obu etapów
  zwracają `git diff --name-status cf02bbb main` i `git diff --name-status main develop`.
- Na develop browser.py i servers.py obsługują dokładną liczebność, minimum,
  maksimum, zakres, ukrywanie pełnych, bieżących i odwiedzonych serwerów.
  Wybór ręczny nie podstawia innej instancji. Strategia automatyczna po
  odświeżeniu losuje z aktualnych dopasowań. Panel quick.py i shortcuts.py
  dzieli API, historię, filtr i SessionManager z głównym oknem.

## Wyniki, pomiary i granice

Szczegółowa [macierz testów](VERIFICATION.md) zawiera scenariusze i polecenia.

| Funkcja | Wynik | Weryfikacja |
| --- | --- | --- |
| Start, instalacja, aktualizacja, pulpit i IPC | PASS | 76/76 unittest dla 2.1.1, 4/4 Bats, ShellCheck, instalacje i usuwanie w izolacji, kontrola PID i logu |
| Konkretna instancja, zwykła gra i zmiana serwera | PASS | MM2, odpowiednio 6,917 s, 4,951 s i 5,446 s. Przy zmianie zamykanie 0,368 s, do ponownego startu 0,014 s, okno 2,985 s, połączenie 2,013 s |
| Duplikaty, uszkodzony start, rejoin i anulowanie | PASS | Podwójne kliknięcie i równoległy cel w teście MM2. Ponowne wejście, wygaśnięcie, timeout i powrót po błędzie w symulacji |
| Przeglądarka, sortowanie, ograniczenia i filtry | PASS | Jedna strona 50 serwerów dla dwóch wyborów, oddzielnie 12 wyników, ikony i trzy strony po 50. Offline i 429 symulowane |
| Ruchomy celownik, ustawienia, motyw i F8 | PASS | W grze sprawdzono widoczność, pusty region wejścia i powrót po restarcie. Ruch i F8 na Xvfb. Import PNG i palety w testach |
| Sheriff, fizyczne F8 w grze, ponowne wejście na tę samą instancję na żywo, Void i labwc | UNVERIFIED | Nie symulowano rozgrywki. Testy bieżącego wydania na Fedorze 45, KDE, XWayland i Xvfb |
| Dokładne filtry i Server Hop na develop | PASS | 85 testów filtrów, 91 z panelem i 93 po integracji. MM2 potwierdziło cel po 6,590 s, dwie strony i weryfikacja zajętości przed zamknięciem. Połączenie nie gwarantuje stałej liczby osób |
| F9 i samodzielna wersja rozwojowa | PARTIAL | F9 i Esc działały na Xvfb. IPC przywróciło fokus okna i pełnego ekranu na wirtualnym KWin. Symulowane F9 na KWin nie otworzyło panelu. W grze użyto kontrolera bez naciskania klawiszy i celownika ze stabilnej instalacji |
| Pobranie listy znajomych | BLOCKED | Oba zapytania HTTP 403. Bez odczytu danych logowania |
| Kontakty lokalne | PARTIAL | 97 testów na osobnej gałęzi. Anonimowo odczytano profil, status i awatar. Dołączanie sprawdzone tylko na atrapach |
| Wydanie 2.2 | DEFERRED | Brak weryfikacji pełnego zestawu na docelowym pulpicie |

Pierwsze wywołanie panelu z menu pokazało okno po 0,340 s. Przy widocznym panelu
bez gry przez 20 s zmierzono średnio 1,05% jednego rdzenia i na końcu
114252 KiB RSS. W pomiarze rozwojowym sonda testowa napotkała niepełny rekord
Flatpaka. Wznowiono sprawdzenie tej samej sesji po potwierdzeniu PID, miejsca
i celu w logu. Po testach nie pozostały uruchomione instancje Sobera.
Pierwotnie uruchomiony panel zakończył pracę po teście pulpitu. Wznowiono go
w przejściowej jednostce użytkownika tej sesji KDE. Instalator nie wymaga systemd.

## Paczka, powrót i praca na drugim komputerze

Lokalne pliki wydania znajdują się w katalogu dist odzyskanego drzewa.
Archiwum SoberPro-2.1.1-Linux.tar.gz ma 230394 bajty i SHA-256
`e17675ccc0c599dbb34488684fa0a545f25dfe4a52cc079cc5fa45e459bfda78`.
W prywatnym katalogu kopii `~/.local/state/soberpro-recovery/20261214-2k4mCC`
są before.tar i before.sha256. Kopia sprzed wdrożenia znajduje się w
`~/.local/share/soberpro/backup-kr13ib1j.tar.gz`. Porównanie potwierdziło
30 plików manifestu, 23 moduły i 22 pola ustawień. W standardowych katalogach
nie było osobnych plików PNG użytkownika. Po ostatnim teście doszedł jeden
wpis MM2. Wszystkie wcześniejsze rekordy zostały zachowane bez zmian.

Po zamknięciu panelu można ponownie zainstalować wydanie poniższymi poleceniami.
Na laptopie sprawdź najpierw konto i prywatność według [PUBLISH.md](PUBLISH.md).

```sh
gh release download v2.1.1 --repo MrKopal/SoberPro --dir recovery
(cd recovery && sha256sum -c SHA256SUMS && sh install-soberpro.sh)
~/.local/bin/soberpro show
git clone -b main https://github.com/MrKopal/SoberPro.git
cd SoberPro
git fetch origin --tags
git switch develop
git pull --ff-only origin develop
git switch -c feature/verify-kwin
```

[RECOVERY.md](RECOVERY.md) opisuje przywracanie danych do osobnego katalogu,
deinstalację i powrót do wydania. Nie rozpakowuj kopii na aktualną bazę.
Następny krok to próba fizycznego F9 w samodzielnej sesji testowej KDE
z działającym XWayland i porównanie ze skrótem compositora. Następnie należy
sprawdzić tę samą wersję na Void glibc z labwc. Wydawanie 2.2 pozostaje wstrzymane.
