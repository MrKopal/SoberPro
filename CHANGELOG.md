# Zmiany w SoberPro

## 2.1.4 · dołączanie z nakładki i start z wybraną kartą GPU

- Usunięto blokadę po wybraniu serwera z filtrem w F9 po dwóch odczytach
  w głównym panelu. Oba widoki korzystają z tej samej kontroli limitów.
- Dodano widoczne odliczanie, anulowanie i jedno ponowienie zapytania.
  Ręcznie wskazany serwer zachowuje identyfikator. Zmiana liczby graczy
  poza zakresem filtra lub zmiana sesji unieważnia wybór.
- Test GPU ma własny PID. Menedżer czeka na usunięcie jego wpisu z listy
  Flatpaka i wstrzymuje start po wykryciu innego klienta.
- W ustawieniach można sprawdzić model zgłoszony przez grę w logu Vulkan.
- Dalej pobiera kolejną stronę po przejrzeniu wyników lokalnych. Filtry liczby
  graczy korzystają z trwającego odczytu. Nieudane odświeżenie zachowuje listę.
- Starszy cel podlega ponownemu sprawdzeniu. Ręczny wybór nie zmienia celu.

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
