# Wyniki weryfikacji — 2026-12-10

## Środowisko

- Fedora 45, KDE Plasma / KWin, sesja Wayland.
- Python 3.15.2, PyQt6 6.11.0, Qt 6.11.2.
- XWayland 24.1.15, python-xlib 0.33.
- Python-xlib zainstalowano tylko w lokalnych środowiskach wirtualnych.
- Nie instalowano pakietów systemowych ani nie zmieniano konfiguracji KDE.
- Sober 1.8.0 był już uruchomiony; nie restartowano go i nie wysyłano wejścia.

## Testy automatyczne

```bash
QT_QPA_PLATFORM=offscreen .runtime/bin/python -B -m unittest discover -s tests -v
```

15 testów:

- walidacja, ograniczenia i atomowy zapis konfiguracji;
- zachowanie uszkodzonej konfiguracji;
- poprawne przekazanie argumentów Flatpaka i walidacja URL;
- istniejąca instancja z potwierdzonym i niepotwierdzonym oknem X11;
- wybór instalacji i brak Sobera;
- niejednoznaczne instancje/instalacje;
- timeout weryfikacji bez fałszywego zgłoszenia sukcesu;
- alfa obrazu i buforowanie renderera;
- niekwadratowe PNG oraz błędny plik;
- mapowanie współrzędnych monitora z ujemnym początkiem;
- parser skrótów;
- instalacja, ponowna instalacja i deinstalacja w tymczasowym HOME/XDG;
- walidacja `.desktop`, również ze spacjami w ścieżkach;
- zachowanie danych użytkownika oraz odmowa nadpisania obcego launchera.

Testy instalatora wykonano na Fedorze, nie na Void.

## Zagnieżdżony labwc

Pobrano RPM-y `labwc`, `wlroots`, `libsfdo`, `libseat`, `libliftoff`,
`xcb-util-errors` do `/tmp/opencode` i rozpakowano je tam bez instalacji.
labwc 0.20.2 / wlroots 0.20.2 uruchomiono jako klienta Wayland w KDE,
z własnym katalogiem konfiguracji i własnym serwerem XWayland (`:2`).

```bash
.runtime/bin/python -B tests/run_nested.py \
  --labwc /tmp/opencode/sobercrosshair-labwc/usr/bin/labwc \
  --library-path /tmp/opencode/sobercrosshair-labwc/usr/lib64
```

**27 warunków sprawdzonych pomyślnie:**

1. Identyfikacja aktywnego okna testowego X11.
2. Dopasowanie współrzędnych monitora.
3. Mapowanie nakładki.
4. Pusty region wejściowy SHAPE.
5. Brak przejęcia focusu przez nakładkę.
6. Gra pozostaje aktywna po pokazaniu nakładki.
7. Wyrównanie Center Lock.
8. Timer Follow Mouse 8 ms.
9. Zgodność punktu zaczepienia z `QCursor.pos()`.
10. Disabled ukrywa okno i zatrzymuje timer.
11. Identyfikacja pełnoekranowego okna testowego.
12. Mapowanie nakładki przy fullscreenie.
13. Kolejność XWM: nakładka nad fullscreenem.
14. Inna aplikacja X11 powoduje utratę aktywności gry.
15. Ukrycie nakładki po utracie focusu.
16. Ponowne rozpoznanie aktywnej gry.
17. Uruchomienie natywnego okna Wayland.
18. Natywne okno Wayland nie pozostawia fałszywej aktywności gry X11.
19. Rejestracja F8.
20. Wykrywanie konfliktu F8 na drugim połączeniu X11.
21. Zwolnienie F8.
22. Usunięcie zamkniętego okna z wykrywanych gier.
23. Uruchomienie pełnego GUI.
24. Komunikacja CLI z istniejącą instancją przez IPC.
25. Zmiana trybu przez IPC i automatyczny zapis.
26. Jawne ustawienie Disabled przez IPC.
27. Zapis konfiguracji przy normalnym zakończeniu.

Test używa własnego okna z klasą Sobera, nie prawdziwego Robloxa. Sprawdzono
region wejściowy i kolejność okien; nie wysyłano syntetycznych kliknięć ani
klawiszy. Nie jest to pomiar opóźnienia prezentacji ani test rozgrywki.

W logach testowej sesji występowały ostrzeżenia xkbcomp i błędy XWM `BadWindow`
podczas niszczenia okien, a przy zakończeniu XWayland `Broken pipe`.
W pierwszym przebiegu wystąpił także komunikat `No free output buffer slot`.
Warunki testu przeszły; komunikatów nie traktujemy jako potwierdzenia
bezproblemowej pracy długotrwałej na sprzęcie docelowym.

## Fedora KDE — rzeczywista sesja

- Diagnostyka wykryła rozszerzenia XWAYLAND/SHAPE, monitor HDMI-A-1
  i istniejące okno Sobera.
- GUI uruchomiono na backendzie xcb, sprawdzono jego zrzut i zakończenie
  kodem 0; konfigurację oraz log zapisano w tymczasowych katalogach XDG.
- Rzeczywiste zapytania `flatpak list` i `flatpak ps` przeszły.
- Launcher potwierdził istniejące okno Sobera w XWayland. Uruchamianie
  nowej instancji było w tym teście zablokowane, aby nie ingerować w grę.

## Zależności Void — repozytorium binarne

Odczytano indeks:
`https://repo-default.voidlinux.org/current/x86_64-repodata`.

| Pakiet | Dostępna wersja |
|---|---|
| python3-pyqt6 | 6.11.0_2 |
| python3-pyqt6-gui | 6.11.0_2 |
| python3-pyqt6-widgets | 6.11.0_2 |
| python3-pyqt6-network | 6.11.0_2 |
| python3-xlib | 0.33_4 |
| xorg-server-xwayland | 24.1.15_1 |
| flatpak | 1.18.6_1 |
| labwc | 0.20.3_1 |

Dotyczy x86_64 glibc. Dostępność pakietów nie oznacza potwierdzenia działania
aplikacji na Void ani integracji z DankMaterialShell.

## Testy ręczne do wykonania

- MM2: celowanie Sheriffem bez Shift Locka, fizyczne F8 i ręczne przełączanie.
- Kliknięcia, scroll i przeciąganie w grze przez obszar nakładki.
- Start zimny Sobera przez launcher i otwieranie rzeczywistych linków
  z przeglądarki; dodatkowo Sober wcześniej uruchomiony natywnie w Wayland.
- Wizualna widoczność nad pełnoekranową grą, Alt+Tab, minimalizacja i pulpity.
- Co najmniej dwa monitory, mieszane DPI, fractional scaling, resize
  oraz przeciąganie gry między monitorami.
- Długotrwała gra oraz pomiar CPU/RAM i opóźnienia obrazu.
- Void glibc + runit + labwc + DankMaterialShell na docelowym komputerze.

## Referencja

`overlay.py` oraz `reference/overlay.py`:

```text
0a87284446ee673d87d8b8c05dea558395db95250b7bb7b2cfc19cef8ba40d4e
```
