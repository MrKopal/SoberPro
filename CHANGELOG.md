# Zmiany w SoberPro

## 2.1.3 · Quick Overlay

- F9 otwiera panel gry. Esc zamyka panel. F8 nadal obsługuje celownik.
- Wspólna przeglądarka, filtry liczby graczy, zmiana serwera i powrót na bieżący serwer.
- Wyszukiwanie znajomych i lokalnych kontaktów z weryfikacją publicznego celu.
- Zachowano GPU Manager i kontrolowany restart Sobera. Wersja do powrotu to 2.1.2.

## 2.1.2 · GPU Manager

- Cztery tryby wyboru grafiki, zapis w konfiguracji v2 i diagnostyka na żądanie.
- Wspólny start przez SessionManager z próbą sterownika Flatpak i ponowną kontrolą instancji.
- Automatyczna preferencja karty dedykowanej, NVIDIA PRIME i Mesa po PCI. Przy braku potwierdzenia pozostaje wybór systemu. Powrót przez v2.1.1.

## 2.1.1 · odzyskanie stabilnej wersji

- Zachowano oryginalny start Flatpak i przełączanie przez kontrolowany restart.
  Potwierdzenie wymaga zgodności nowego procesu i bieżącego logu z celem.
- Zgoda na przyszłe restarty jest opcjonalna. Można ją cofnąć w ustawieniach.
- Lista serwerów pobiera jedną stronę na żądanie. Współdzieli odczyty, ogranicza
  liczbę wywołań, uwzględnia odpowiedzi 429 i pomija nieaktualne wyniki.
- Instalator zachowuje dane i usuwa tylko niezmienione moduły dawnego eksperymentu
  objęte manifestem. Dostępne są archiwa tar i tar.gz.
- Dokładne filtry, Quick Overlay i Join Friend pozostają poza tym wydaniem.

## Wcześniejsze wersje lokalne

Wersja 2.1.0 była eksperymentem z dodatkowymi filtrami i panelem F9.
Bazą odzyskiwania jest archiwum 2.0.0. Wersja 1.2 zawierała ruchomy celownik.
