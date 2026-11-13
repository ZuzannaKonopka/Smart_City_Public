# **Milestone 2 - wyniki pomiarów i analiza danych**

**Środowisko:** PostgreSQL 16.4, PostGIS 3.4.3, baza `osm`.  
**Dane:** kampus AGH z Geofabrik, zaimportowany 12.11.2026.  
**Liczba obiektów `nodes`:** 96 067.  
**Liczba obiektów `ways`:** 16 906.

## **Porównanie indeksów przestrzennych i planów wykonania**

W celu oceny wydajności zapytań przestrzennych porównano dwa sposoby obliczania odległości: z wykorzystaniem typu `geography` oraz geometrii przetransformowanej do układu EPSG:2180.

Dla każdej metody wykonano pomiar przed utworzeniem indeksu funkcyjnego GiST oraz po jego utworzeniu. Do analizy wykorzystano `EXPLAIN (ANALYZE, BUFFERS)`, umożliwiające odczyt rzeczywistego czasu wykonania zapytania, wybranego planu oraz informacji o wykorzystaniu buforów.

### Wyniki pomiarów

| Wariant | Indeks użyty w planie? | Execution Time (ms) |
|---|---|---:|
| Geography - przed indeksem | Nie | 989,744 |
| Geography - po indeksie | Tak | 52,194 |
| EPSG:2180 - przed indeksem | Nie | 805,613 |
| EPSG:2180 - po indeksie | Tak | 55,598 |

### Analiza planów wykonania

Przed utworzeniem indeksów w obu wariantach wyszukiwanie latarni odbywało się za pomocą `Seq Scan`, czyli skanowania tabeli. Po utworzeniu indeksów funkcyjnych PostgreSQL wykorzystał odpowiednio:

- `idx_nodes_geom_geography_gist` - w wariancie `geography`,
- `idx_nodes_geom_2180_gist` - w wariancie EPSG:2180.

W obu przypadkach w planie pojawił się `Index Scan` dla wyszukiwania latarni. Wyszukiwanie przejść nadal wykorzystywało `Parallel Seq Scan`, ponieważ indeksy eksperymentalne dotyczyły wyrażeń geometrycznych wykorzystywanych w warunku wyszukiwania latarni.

### Porównanie czasów

Utworzenie indeksu GiST zmniejszyło czas wykonania zapytania:

- **Geography:** z 989,744 ms do 52,194 ms, czyli około 18,96-krotnie.
- **EPSG:2180:** z 805,613 ms do 55,598 ms, czyli około 14,49-krotnie.

W obu wariantach zaobserwowano znaczną poprawę wydajności. Po utworzeniu indeksów wariant `geography` uzyskał nieco krótszy czas wykonania niż EPSG:2180. Różnica wyniosła około 3,4 ms. Wyniki wskazują, że indeksy funkcyjne GiST znacząco ograniczyły koszt przestrzennego wyszukiwania latarni w analizowanym zapytaniu.

## **Analiza kompletności tagu `lit`**

W celu oceny jakości informacji o oświetleniu przeanalizowano wartości tagu `lit` przypisane do obiektów liniowych `ways`.

### Wyniki

| Miara | Liczba obiektów |
|---|---:|
| Wszystkie `ways` | 16 906 |
| `ways` z tagiem `lit` | 1 848 |
| `ways` bez tagu `lit` | 15 058 |
| `lit=yes` | 1 727 |
| `lit=no` | 121 |
| Inne wartości | 0 |

Tag `lit` występuje w około 10,93% wszystkich obiektów `ways`. Pozostałe 89,07% obiektów nie zawiera informacji o oświetleniu. Wśród obiektów posiadających tag `lit` dominuje wartość `yes`, która występuje w 1 727 przypadkach. Wartość `no` odnotowano dla 121 obiektów. Nie znaleziono innych wartości tego tagu. 

### Tylko drogi w obszarze projektu

Tabela `ways` obejmuje także budynki, ogrodzenia i inne obiekty liniowe, a dzięki `completeWays=yes` również drogi wykraczające poza bbox. Dlatego dodatkowo policzono tag `lit` wyłącznie dla obiektów `highway=*` przecinających obszar projektu.

| Wartość `lit` (drogi w bbox) | Liczba | Udział |
|---|---:|---:|
| brak tagu | 3 369 | 65,9% |
| `yes` | 1 635 | 32,0% |
| `no` | 106 | 2,1% |
| **razem** | **5 110** | 100% |

| Rodzaj drogi | Wszystkie | Z tagiem `lit` | Udział |
|---|---:|---:|---:|
| piesze (`footway`, `path`, `pedestrian`, `steps`, `living_street`, `crossing`) | 3 495 | 1 304 | 37,3% |
| jezdnie i pozostałe | 1 615 | 437 | 27,1% |

Wśród dróg w obszarze projektu tag `lit` ma około 34,1% odcinków, czyli ponad trzykrotnie więcej niż w całej tabeli `ways`. Ścieżki piesze są opisane częściej niż jezdnie.

Wyniki wskazują na ograniczoną kompletność informacji o oświetleniu w analizowanym zbiorze OSM. Brak tagu `lit` nie może być interpretowany jako brak oświetlenia, ponieważ oznacza jedynie brak jawnej informacji w danych.

## **Porównanie poprawności wyników metod geography i EPSG:2180**

W celu sprawdzenia zgodności obu metod porównano zbiory identyfikatorów przejść dla pieszych, dla których nie znaleziono zmapowanej latarni w promieniu 50 metrów.

| Miara | Wynik |
|---|---:|
| `geography_count` | 103 |
| `epsg2180_count` | 103 |
| `tylko_geography` | 0 |
| `tylko_epsg2180` | 0 |

Obie metody zwróciły identyczny zbiór 103 przejść. Nie stwierdzono identyfikatorów występujących wyłącznie w jednym z porównywanych zbiorów. Oznacza to zgodność wyników dla analizowanego obszaru, danych i przyjętego progu odległości 50 metrów.

## **Wnioski**
1. Indeksy funkcyjne GiST znacząco poprawiły wydajność obu wariantów zapytania przestrzennego. Czas wykonania zmniejszył się około 18,96-krotnie dla `geography` i 14,49-krotnie dla EPSG:2180.
2. PostgreSQL wykorzystał utworzone indeksy podczas wyszukiwania latarni, co potwierdzają operacje `Index Scan` w planach wykonania.
3. Po utworzeniu indeksów wariant `geography` uzyskał nieznacznie krótszy czas wykonania niż wariant EPSG:2180. Różnica nie jest jednak wystarczająca, aby na podstawie pojedynczego pomiaru stwierdzić ogólną przewagę tej metody.
4. Obie metody zwróciły identyczne wyniki analizy przejść bez zmapowanych latarni w promieniu 50 metrów.
5. Informacja o oświetleniu w tagu `lit` jest niekompletna - występuje w około 10,93% wszystkich obiektów `ways` i w około 34,1% dróg w obszarze projektu (37,3% ścieżek pieszych, 27,1% jezdni). Dla około 2/3 odcinków sieci brak informacji o oświetleniu.
6. Brak tagu `lit` nie może być utożsamiany z wartością `lit=no`. W dalszym modelowaniu tras należy uwzględnić możliwość braku informacji o oświetleniu.
