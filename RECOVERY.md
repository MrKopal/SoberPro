# Odzyskiwanie i diagnostyka

Punkt powrotu to SoberPro 2.1.1. Kod bazowy odtworzono z archiwum
`archive/2.0/SoberPro` jako niezależne drzewo cf02bbb. Lokalna gałąź
`backup/interrupted-build` zachowuje starsze eksperymenty. Nie publikuj kopii.
Źródła 2.0 i 2.1 miały taki sam mechanizm startu. W 2.1 dodatkowe pobieranie
stron i ponowne przeszukiwanie tego samego kursora przed startem mogły zużyć
budżet zapytań lub odrzucić serwer przesunięty na inną stronę. Brak potwierdzenia
w historycznym logu nie wyjaśnia konkretnej odmowy Roblox.

## Mechanizm

SessionManager sprawdza poprawność ID oraz dostępność Flatpaka i X11.
Dla zamkniętej gry zachowuje jedno wywołanie bez powłoki. Adres jest jednym
argumentem między znacznikami przekazania URI.

```text
flatpak run --socket=x11 --nosocket=wayland --file-forwarding org.vinegarhq.Sober -- @@u roblox://experiences/start?placeId=PLACE&gameInstanceId=JOB @@
```

Dla samej gry pomija się parametr instancji. Przy zmianie serwera RestartBackend
po zgodzie ponownie sprawdza tożsamość klienta, wysyła WM_DELETE_WINDOW,
czeka przez pidfd na oba procesy i sprawdza Flatpak oraz okna przed startem.
Blokada sesji, numer operacji i nadzór procesów zabezpieczają przed duplikatami.
Inne programy mogą niezależnie uruchomić grę. Nie ma gwarancji rezerwacji miejsca.
Anulowanie nie cofnie już wysłanego zamknięcia ani startu. Przy braku potwierdzenia
nie ma automatycznego losowania ani ponawiania. Historia pozwala wskazać ten sam cel.
Nie potwierdzono obsługi zmiany instancji bez restartu. Szczegóły w RESEARCH.md.

## Powrót do wydania

Zamknij panel. Zachowaj osobną kopię bieżących danych, w tym katalogów
`~/.config/soberpro` i `~/.local/share/soberpro` lub odpowiedników XDG.
Pobierz paczkę v2.1.1 zgodnie z PUBLISH.md. Wywołaj instalator z README.md.
Jeśli zmodyfikowano pliki aplikacji, najpierw je porównaj i zachowaj.
Deinstalator `python3 ~/.local/share/soberpro/app/uninstall.py` pozostawia dane.
Instalator odkłada poprzednie pliki w `~/.local/share/soberpro/backup-*.tar.gz`.
Pełna lokalna kopia przed odzyskiem ma postać
`~/.local/state/soberpro-recovery/*/before.tar`. W jej katalogu sprawdź
`sha256sum -c before.sha256`. Rozpakowuj do nowego prywatnego katalogu,
porównaj dane i przywracaj wybrane pliki przy zamkniętym panelu. Nie nakładaj
starej bazy na nową historię. Archiwum zawiera dane prywatne i nie należy go wysyłać.

## Problemy

- Sprawdź `~/.local/bin/soberpro diagnose`, DISPLAY, SHAPE i uruchomienie Sobera
  przez SoberPro. Natywne okna Wayland są poza zakresem działania celownika.
- Przy 429 odczekaj wskazany czas. Lokalny limit list wynosi trzy odczyty
  sieciowe na 60 s w jednym kliencie. Nie skanuj równolegle w innych aplikacjach.
- Gdy serwer zniknął lub jest pełny, odśwież i wybierz cel ręcznie. Brak wpisu
  połączenia w ciągu 90 s oznacza niepotwierdzony wynik. Sprawdź stan w grze.
- Przy konflikcie F8 przypisz inne połączenie klawiszy lub użyj skrótu
  compositora z poleceniem `soberpro toggle`. Brak odpowiedzi na zamknięcie
  w ciągu 20 s przerywa operację. Sprawdź okno przed kolejną próbą.
