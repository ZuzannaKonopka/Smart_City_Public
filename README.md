# Smart City - wyznaczanie oświetlonych tras dla pieszych z wykorzystaniem PostGIS i Memgraph

## **Opis projektu**

Celem projektu jest stworzenie prototypu systemu wspomagającego wyznaczanie tras pieszych z uwzględnieniem oświetlenia infrastruktury drogowej. Rozwiązanie bazuje na danych przestrzennych OpenStreetMap (OSM) i łączy relacyjną bazę danych PostgreSQL (z rozszerzeniem PostGIS) z grafową bazą danych Memgraph.

Obszarem badawczym jest Miasteczko Studenckie AGH w Krakowie i jego najbliższe otoczenie. Analiza koncentruje się na identyfikacji przejść dla pieszych, dla których w danych OSM nie odnotowano latarni ulicznych w określonym promieniu, oraz na przygotowaniu danych do późniejszego wyznaczania tras uwzględniających poziom oświetlenia.

Dane OSM zostały uzupełnione punktami latarni pozyskanymi przez ręczną digitalizację wizualizacji usług WMS GESUT. Na tej podstawie przygotowano klasyfikację odcinków sieci i eksperymentalne wagi wykorzystywane w algorytmie routingu.

## **Motywacja i uzasadnienie**

Oświetlenie infrastruktury drogowej jest jednym z czynników wpływających na komfort i bezpieczeństwo pieszych, szczególnie po zmroku. Standardowe algorytmy wyznaczania tras pieszych koncentrują się przede wszystkim na długości drogi lub czasie przejścia, nie uwzględniając bezpośrednio informacji o oświetleniu poszczególnych odcinków i przejść.

Projekt ma na celu zbadanie możliwości rozszerzenia klasycznego podejścia do routingu o dodatkowe kryterium związane z dostępnością informacji o oświetleniu. Wykorzystanie danych OpenStreetMap umożliwia przeprowadzenie analizy przestrzennej bez konieczności pozyskiwania zamkniętych zbiorów danych. Jednocześnie otwarty charakter tych danych wiąże się z ryzykiem niekompletności i nierównomiernego poziomu szczegółowości mapowania.

Istotnym aspektem projektu jest również wykorzystanie i porównanie różnych modeli przechowywania oraz przetwarzania danych przestrzennych i sieciowych. PostGIS umożliwia wykonywanie operacji geometrycznych i zapytań przestrzennych, natomiast baza grafowa pozwala reprezentować sieć komunikacyjną w postaci węzłów i krawędzi, co jest naturalnym modelem dla problemów wyznaczania tras.

## **Cel i zakres projektu**

Głównym celem jest opracowanie prototypu umożliwiającego analizę oświetlenia infrastruktury pieszej oraz wyznaczanie tras uwzględniających to kryterium.

Cele szczegółowe:

1. **Analiza infrastruktury oświetleniowej** - identyfikacja przejść dla pieszych, w pobliżu których w danych OSM nie występują zmapowane latarnie uliczne w promieniu 50 metrów.
2. **Analiza informacji o oświetleniu** - wykorzystanie tagów OSM, w szczególności `lit=yes` i `lit=no`, do oceny dostępnych informacji o oświetleniu odcinków dróg.
3. **Przetwarzanie i optymalizacja danych przestrzennych** - wykorzystanie indeksów przestrzennych GiST oraz analiza planów wykonania zapytań.
4. **Modelowanie sieci pieszej** - przygotowanie grafowej reprezentacji infrastruktury komunikacyjnej na potrzeby wyznaczania tras.
5. **Wyznaczanie tras** - porównanie trasy najkrótszej z trasą uwzględniającą dodatkowy koszt związany z brakiem informacji o oświetleniu.
6. **Wizualizacja wyników** - prezentacja infrastruktury, wyników analizy oraz wyznaczonych tras na mapie.

Końcowym rezultatem projektu ma być prototyp umożliwiający wskazanie punktów początkowego i końcowego oraz porównanie trasy najkrótszej z trasą preferującą lepiej oświetlone odcinki.

## **Założenia i ryzyka**

| Obszar | Założenie lub ryzyko | Sposób uwzględnienia |
|---|---|---|
| Dane OSM | Dane mogą nie zawierać wszystkich istniejących latarni i informacji o oświetleniu. | Wyniki interpretowane są jako brak informacji w danych, a nie jednoznaczny dowód braku oświetlenia w terenie. |
| Tag `lit` | Informacja o oświetleniu odcinków może być nieuzupełniona lub niejednoznaczna. | Oddzielna analiza wartości `yes`, `no`, innych wartości i braków danych. |
| Wyznaczanie tras | Całkowite wykluczenie nieoświetlonych odcinków może uniemożliwić znalezienie trasy. | Planowane jest wykorzystanie dodatkowego kosztu przejścia zamiast bezwzględnego wykluczania krawędzi. |
| Integracja baz | Aktualizacja danych w dwóch bazach nie jest objęta jedną transakcją. | Warstwa integracyjna powinna umożliwiać ponowne uruchomienie operacji i obsługę błędów. |
| Wydajność | Wybór indeksu zależy od rozmiaru danych i selektywności zapytania. | Weryfikacja za pomocą `EXPLAIN ANALYZE` i pomiarów czasu wykonania. |

Należy podkreślić, że brak obiektu `highway=street_lamp` w określonym promieniu nie oznacza automatycznie, że dane przejście jest faktycznie nieoświetlone. Oznacza wyłącznie brak zmapowanej latarni w analizowanym zbiorze danych.

## **Stos technologiczny**

| Technologia | Rola w projekcie | Uzasadnienie wyboru |
|---|---|---|
| PostgreSQL 16 | Relacyjny system zarządzania bazą danych. | Przechowywanie danych OSM i obsługa zapytań SQL. |
| PostGIS 3.4.3 | Rozszerzenie przestrzenne PostgreSQL. | Obsługa geometrii, obliczeń odległości, funkcji przestrzennych i indeksów GiST. |
| HSTORE | Rozszerzenie PostgreSQL. | Przechowywanie tagów OSM w postaci par klucz-wartość. |
| Osmosis 0.49.2 | Import i przetwarzanie danych OSM. | Obsługa plików `.osm.pbf` oraz ekstrakcja danych dla wybranego obszaru. |
| Memgraph | Grafowa baza danych. | Docelowe odwzorowanie sieci pieszej w postaci grafu i analiza połączeń. Wykorzystuje język `Cypher` i model grafowy do przechowywania oraz przetwarzania relacji pomiędzy węzłami, umożliwiając wykonywanie zapytań dotyczących połączeń i wyszukiwania ścieżek”|
| Memgraph Lab | Interfejs do obsługi bazy grafowej. | Wizualizacja i interfejs do komunikacji z bazą. |
| Python | Warstwa integracyjna i przetwarzanie danych. | Komunikacja pomiędzy bazami oraz przygotowanie danych do modelowania sieci. |
| Shapely | Biblioteka do przetwarzania geometrii w Pythonie. | Operacje geometryczne i przygotowywanie danych przestrzennych na potrzeby integracji.|
| pgRouting 3.8.0 | Rozszerzenie PostgreSQL | Umożliwiające wyznaczanie tras w sieciach za pomocą algorytmów grafowych, w tym `pgr_dijkstra` |
| Streamlit | Framework do tworzenia aplikacji webowych w Pythonie | Interaktywny interfejs umożliwiający wybór punktów A i B, wyznaczanie tras oraz porównanie silników routingu. |
| QGIS | Wizualizacja danych przestrzennych. | Prezentacja infrastruktury i wyników analiz na mapie. |
| Docker Compose | Zarządzanie środowiskiem. | Powtarzalne uruchamianie usług bazodanowych w kontenerach. |


### Uzasadnienie architektury bazodanowej

PostgreSQL z rozszerzeniem PostGIS odpowiada za przechowywanie danych geograficznych i wykonywanie operacji przestrzennych. Funkcja `ST_DWithin` pozwala sprawdzać, czy obiekty znajdują się w określonej odległości od siebie, natomiast indeksy GiST umożliwiają przyspieszanie wybranych operacji przestrzennych.

Memgraph został wybrany jako baza grafowa przeznaczona do reprezentacji sieci pieszej. Model grafowy pozwala odwzorować skrzyżowania i odcinki infrastruktury jako węzły i relacje, co ułatwia późniejsze zastosowanie algorytmów wyszukiwania ścieżek.

Python pełni funkcję warstwy integracyjnej, odpowiedzialnej za wymianę danych pomiędzy systemami. Docker Compose zapewnia natomiast jednolite środowisko uruchomieniowe dla wykorzystywanych usług.

## **Architektura rozwiązania**

Przepływ danych w systemie obejmuje następujące etapy:

1. **Źródło danych - OpenStreetMap:** pozyskanie danych infrastruktury pieszej, przejść dla pieszych, latarni i informacji o oświetleniu.
2. **Ekstrakcja i import - Osmosis:** przygotowanie wycinka danych `.osm.pbf` dla wybranego obszaru i zaimportowanie go do PostgreSQL.
3. **Analiza przestrzenna - PostGIS:** identyfikacja przejść bez zmapowanych latarni w promieniu 50 metrów, analiza tagów oraz optymalizacja zapytań.
4. **Integracja - Python:** przygotowanie danych i przekazanie informacji o oświetleniu do modelu grafowego.
5. **Modelowanie sieci - Memgraph:** odwzorowanie infrastruktury pieszej i przygotowanie do wyznaczania tras.
6. **Interfejs użytkownika - Streamlit**: interaktywna mapa, wybór punktów A i B, wyznaczanie tras oraz porównanie wyników routingu w Memgraph i pgRouting.
7. **Wizualizacja uzupełniająca - QGIS**: prezentacja danych przestrzennych, infrastruktury oraz wyników analiz.

## **Struktura projektu**

```text
smart_city/
│
├── app/
│   ├── Mapa_tras_pieszych.py
│   ├── Dockerfile
│   └── pages/
│       └── 1_Porownanie_silnikow.py
│
├── data/
│   ├── agh.osm.pbf
│   ├── backup_gesut_latarnie.sql
│   └── routing_pairs.csv
│
├── docs/
│   ├── M2_WYNIKI_POMIAROW.md
│   └── M2_EXPLAIN_WYNIKI.txt
│
├── init/
│   ├── 00_extensions.sql
│   ├── 01_pgsnapshot_schema_0.6.sql
│   └── 02_pgsnapshot_schema_0.6_linestring.sql
│
├── python/
│   ├── import_graph.py
│   ├── update_routing_cost.py
│   ├── validate_m3_geometries.py
│   ├── export_geodata.py
│   └── run_routing_experiments.py
│ 
├── sql/
│   ├── 00_weryfikacja_srodowiska.sql
│   ├── 01_kontrola_danych.sql
│   ├── 02_przejscia_bez_latarni.sql
│   ├── 03_widok_qgis.sql
│   ├── 04_m2_indeksy_i_explain.sql
│   ├── 05_m2_jakosc_lit.sql
│   ├── 06_m2_porownanie_wynikow.sql
│   ├── 07_m2_gesut_jakosc.sql
│   ├── 08_m3_siec_piesza.sql
│   ├── 09_m3_weryfikacja_grafu.sql
│   ├── 10_m3_routing_cost_test.sql
│   └── 11_m4_pgrouting.sql
│
├── docker-compose.yml
├── requirements.txt
└── README.md
```

Katalog `data/` przeznaczony jest na pliki z danymi OSM, `app/` zawiera aplikację Streamlit: mapa tras oraz porównanie silników routingu. Katalog `sql/` zawiera zapytania kontrolne, analityczne i optymalizacyjne. Katalog `init/` zawiera skrypty inicjalizujące bazę i schemat zgodny z formatem pgsnapshot wykorzystywanym przez Osmosis.

Katalog `python/` zawiera skrypty integrujące PostgreSQL z Memgraph. Katalog `docs/` przechowuje wyniki eksperymentów i plany wykonania zapytań z Milestone 2.

Punkty latarni pozyskane przez digitalizację są przechowywane w tabeli `gesut_latarnie` w bazie PostgreSQL. Kopia tabeli znajduje się w pliku data/backup_gesut_latarnie.sql:

```bash
Get-Content .\data\backup_gesut_latarnie.sql -Raw |
    docker exec -i smartcity_postgis psql -v ON_ERROR_STOP=1 -U postgres -d osm
```

## **Konfiguracja środowiska**

### Wymagania

- Docker Desktop z obsługą Docker Compose,
- Java Runtime Environment (do uruchomienia Osmosis),
- Osmosis 0.49.2,
- QGIS,
- plik danych OSM w formacie `.osm.pbf`,
- klient PostgreSQL, np. `psql` lub pgAdmin.

### Uruchomienie usług

Uruchomienie kontenerów z poziomu katalogu projektu:

```bash
docker compose up -d --build    # Uruchomienie kontenerów i aplikacji z poziomu katalogu projektu
docker compose ps       # Kontrola statusu usług
python -m pip install -r requirements.txt # instalacja wymaganych bibliotek
docker exec -it smartcity_postgis psql -U postgres -d osm # wejście do bazy przez terminal
```

Aplikację uruchamiamy w przeglądarce pod adresem `http://localhost:8501`.

Środowisko obejmuje trzy usługi:
| Usługa | Port hosta | Przeznaczenie |
|---|---:|---|
| PostgreSQL + PostGIS | 5433 | Relacyjna baza danych i analiza przestrzenna |
| Memgraph | 7687 | Grafowa baza danych |
| Memgraph Lab | 3000 | Interfejs administracyjny i wizualizacja grafu |

Po uruchomieniu kontenerów skrypt inicjalizacyjny przygotowuje bazę PostgreSQL. Tworzone są rozszerzenia PostGIS i HSTORE oraz schemat `pgsnapshot` wykorzystywany przez Osmosis.

### Zatrzymanie środowiska

Po zakończeniu pracy kontenery można zatrzymać poleceniem:

```bash
docker compose down
```

Polecenie zatrzymuje i usuwa kontenery oraz sieć projektu, ale zachowuje wolumeny z danymi bazodanowymi. Natomiast polecenie `docker compose down -v` usuwa również wolumeny, a tym samym zaimportowane dane i zawartość baz. Należy go używać wyłącznie wtedy, gdy zamierzamy świadomie zresetować środowisko.

## **Milestone 1 - przygotowanie środowiska i import danych OSM**

### Cel etapu

Celem pierwszego etapu jest uruchomienie środowiska bazodanowego, przygotowanie schematu PostgreSQL/PostGIS oraz pozyskanie i zaimportowanie danych OpenStreetMap dla obszaru Miasteczka Studenckiego AGH. Przygotowana baza stanowi podstawę do dalszych eksperymentów związanych z optymalizacją zapytań i modelowaniem sieci pieszej.


### Pozyskanie i ekstrakcja danych

Dane źródłowe pochodzą z serwisu [Geofabrik](https://download.geofabrik.de/), który udostępnia regionalne zrzuty bazy OpenStreetMap. W projekcie wykorzystano pakiet danych dla województwa małopolskiego: [malopolskie-latest.osm.pbf](https://download.geofabrik.de/europe/poland/malopolskie-latest.osm.pbf). Plik pobrano w skompresowanym formacie PBF (Protocolbuffer Binary Format), co zapewnia wysoką wydajność przechowywania i przetwarzania dużych wolumenów danych przestrzennych.

```bash
Invoke-WebRequest `
  -Uri "https://download.geofabrik.de/europe/poland/malopolskie-latest.osm.pbf" `
  -OutFile ".\data\malopolskie-latest.osm.pbf"
```

Ze względu na zakres projektu ograniczono dane do obszaru obejmującego AGH i Miasteczko Studenckie w Krakowie. Do wyodrębnienia fragmentu danych wykorzystano narzędzie **Osmosis 0.49.2**. Zastosowano prostokątny obszar ograniczony współrzędnymi geograficznymi:
 Parametr | Wartość |
|---|---:|
| left | 19.897 |
| bottom | 50.062 |
| right | 19.927 |
| top | 50.073 |

Wycięcie obszaru wraz z kompletnymi geometriami dróg (`completeWays=yes`) wykonano poleceniem

```bash
osmosis --read-pbf file="data/malopolskie-latest.osm.pbf" --bounding-box left=19.897 bottom=50.062 right=19.927 top=50.073 completeWays=yes --write-pbf file="data/agh.osm.pbf"
```

W wyniku operacji powstał plik `agh.osm.pbf`, zawierający dane dla wybranego obszaru badawczego. Jego rozmiar wynosił około 1 MB.

### Import danych do PostgreSQL/PostGIS

Przed importem danych uruchomiono kontener PostgreSQL z rozszerzeniem PostGIS, dostępny na porcie `5433`. Wykorzystano bazę danych `osm` oraz schemat `pgsnapshot`, przygotowany wcześniej za pomocą skryptów inicjalizacyjnych. Dane z pliku `data/agh.osm.pbf` zaimportowano przy użyciu narzędzia Osmosis i modułu `write-pgsql`:

```bash
osmosis --read-pbf file="data/agh.osm.pbf" --write-pgsql host=localhost:5433 database=osm user=postgres password=postgres
```

Po zakończeniu importu dane OpenStreetMap są dostępne w tabelach:
- `nodes` - obiekty punktowe wraz ze współrzędnymi i tagami,
- `ways` - obiekty liniowe, w tym geometrie dróg,
- `relations` - relacje grupujące obiekty OSM.

W bazie wykorzystano rozszerzenia `postgis` oraz `hstore`, umożliwiające odpowiednio obsługę danych przestrzennych i przechowywanie tagów OSM.

### Weryfikacja poprawności importu

Po imporcie przeprowadzono kontrolę konfiguracji bazy danych oraz poprawności załadowanych danych. Weryfikację podzielono na dwa skrypty SQL, znajdujące się w katalogu `sql/`.

Pierwszy skrypt, `00_weryfikacja_srodowiska.sql`, sprawdza wersję PostgreSQL, dostępność rozszerzeń `postgis` i `hstore`, wersję schematu Osmosis, definicje kolumn geometrycznych oraz obecność indeksów przestrzennych GiST.

```bash
Get-Content .\sql\00_weryfikacja_srodowiska.sql -Raw |
    docker exec -i smartcity_postgis psql -v ON_ERROR_STOP=1 -U postgres -d osm
```

Drugi skrypt, `01_kontrola_danych.sql`, służy do sprawdzenia liczby rekordów w tabelach `nodes`, `ways` i `relations`, liczby obiektów oznaczonych tagami `crossing` i `street_lamp` w analizowanym obszarze oraz wartości tagu `lit` przypisanych do obiektów liniowych.

```bash
Get-Content .\sql\01_kontrola_danych.sql -Raw |
    docker exec -i smartcity_postgis psql -v ON_ERROR_STOP=1 -U postgres -d osm
```

W wyniku kontroli potwierdzono następujące dane:

| Element | Wynik |
|---|---:|
| Rekordy w `nodes` | 96 067 |
| Rekordy w `ways` | 16 906 |
| Rekordy w `relations` | 299 |
| `nodes.geom` | POINT, SRID 4326 |
| `ways.linestring` | GEOMETRY, SRID 4326 |
| Indeks przestrzenny | GiST na geometrii `nodes` i `ways` |

Po weryfikacji baza danych jest gotowa do przeprowadzenia zapytań przestrzennych i dalszej analizy oświetlenia przejść dla pieszych.

### Wstępna analiza przestrzenna

W kolejnym etapie wykonano analizę rozmieszczenia przejść dla pieszych względem zmapowanych latarni ulicznych. Wykorzystano skrypt `02_przejscia_bez_latarni.sql`, który identyfikuje obiekty `crossing`, dla których nie znaleziono obiektu `street_lamp` w promieniu 50 metrów.

Zapytanie wykorzystuje funkcję `ST_DWithin()` z typem `geography`, dzięki czemu odległość jest obliczana w metrach, mimo że geometrie źródłowe przechowywane są w układzie EPSG:4326. Obszar przejść ograniczono do przyjętego prostokąta geograficznego. Nie zastosowano analogicznego ograniczenia dla latarni, aby uwzględnić również obiekty znajdujące się poza granicą obszaru, ale w odległości do 50 metrów od przejścia.

```bash
Get-Content .\sql\02_przejscia_bez_latarni.sql -Raw |
    docker exec -i smartcity_postgis psql -v ON_ERROR_STOP=1 -U postgres -d osm
```

W analizowanym obszarze zidentyfikowano 346 przejść dla pieszych, z których 103 nie miały zmapowanego obiektu `street_lamp` w promieniu 50 metrów. Wynik oznacza brak odpowiedniego obiektu w analizowanym zbiorze OpenStreetMap, a nie potwierdzenie rzeczywistego braku oświetlenia.

### Przygotowanie danych do wizualizacji w QGIS

W celu umożliwienia przestrzennej prezentacji wyników przygotowano widok bazodanowy `v_crossings_lighting_50m`. Definicja widoku znajduje się w skrypcie `03_widok_qgis.sql`.

Widok zawiera identyfikator przejścia, jego geometrię oraz atrybut `status_oswietlenia`, przyjmujący jedną z dwóch wartości:
- `latarnia_zmapowana_w_50m` - w promieniu 50 metrów od przejścia znajduje się zmapowana latarnia,
- `brak_zmapowanej_latarni_w_50m` - w przyjętym promieniu nie znaleziono zmapowanej latarni.

Widok może zostać dodany w QGIS jako warstwa punktowa, co umożliwia wizualne rozróżnienie przejść według wyników analizy.

```bash
Get-Content .\sql\03_widok_qgis.sql -Raw |
    docker exec -i smartcity_postgis psql -v ON_ERROR_STOP=1 -U postgres -d osm
```

Przygotowany widok stanowi podstawę do dalszej wizualizacji i analizy dostępności oświetlenia w badanym obszarze.

## **Milestone 2 - optymalizacja zapytań i ocena jakości danych**

### Cel etapu

Celem drugiego etapu jest analiza wydajności zapytań przestrzennych wykorzystywanych do identyfikacji przejść dla pieszych bez zmapowanych latarni w promieniu 50 metrów. Porównano dwa sposoby wykonywania obliczeń odległości z wykorzystaniem:
- typu `geography`, który umożliwia obliczanie odległości w metrach dla danych źródłowych przechowywanych w układzie EPSG:4326.
- geometrii przekształconej do układu metrycznego EPSG:2180 za pomocą funkcji `ST_Transform()`, który umożliwia wykonywanie obliczeń odległości w jednostkach metrycznych.

W obu przypadkach zastosowano ten sam warunek przestrzenny `ST_DWithin()` oraz tę samą logikę identyfikacji przejść bez zmapowanych latarni.

Zbadano również wpływ funkcyjnych indeksów GiST na plany wykonania zapytań oraz przeanalizowano kompletność informacji o oświetleniu zapisanych w tagu `lit`.

### Indeksy przestrzenne GiST

Eksperyment obejmował pomiary przed utworzeniem i po utworzeniu indeksów funkcyjnych GiST. 
* Dla wariantu `geography`:
    ```sql
    CREATE INDEX idx_nodes_geom_geography_gist
    ON nodes USING gist ((geom::geography));
    ```
* Dla wariantu EPSG:2180:
    ```sql
    CREATE INDEX idx_nodes_geom_2180_gist
    ON nodes USING gist (ST_Transform(geom, 2180));
    ```

Po utworzeniu indeksów wykonano aktualizację statystyk poleceniem `ANALYZE nodes`, a następnie ponownie uruchomiono zapytania z wykorzystaniem `EXPLAIN (ANALYZE, BUFFERS)`. Eksperyment przeprowadzono za pomocą skryptu `04_m2_indeksy_i_explain.sql`:

```bash
Get-Content .\sql\04_m2_indeksy_i_explain.sql -Raw |
    docker exec -i smartcity_postgis psql -v ON_ERROR_STOP=1 -U postgres -d osm 2>&1 |
    Tee-Object -FilePath .\docs\M2_EXPLAIN_WYNIKI.txt
```

Pełne plany wykonania, informacje o buforach oraz czasy wykonania zapisano w pliku `docs/M2_EXPLAIN_WYNIKI.txt`.


#### Wyniki pomiarów

W obu wariantach przed utworzeniem indeksu planer wykorzystywał skanowanie sekwencyjne (`Seq Scan`) tabeli z latarniami. Powodowało to wielokrotne sprawdzanie warunku odległości dla kolejnych przejść.

| Wariant | Wykorzystanie indeksu GiST | Execution Time |
|---|---|---:|
| `geography` - przed utworzeniem indeksu | Nie | 980,939 ms |
| `geography` - po utworzeniu indeksu | Tak | 49,328 ms |
| EPSG:2180 - przed utworzeniem indeksu | Nie | 831,741 ms |
| EPSG:2180 - po utworzeniu indeksu | Tak | 52,926 ms |

Po utworzeniu indeksów funkcyjnych GiST w planach pojawił się `Index Scan`, a samo wykorzystanie indeksów ograniczyło liczbę operacji przestrzennych i znacząco skróciło czas wykonania zapytań.
- Dla wariantu `geography`: `idx_nodes_geom_geography_gist` i czas wykonania zmniejszył się z 980,939 ms do 49,328 ms, czyli około  19,89-krotne. 
- Dla wariantu EPSG:2180:`idx_nodes_geom_2180_gist` i czas zmniejszył się z 831,741 ms do 52,926 ms, czyli około 15,71-krotnie.

W przeprowadzonym eksperymencie wariant `geography` z indeksem GiST uzyskał najkrótszy czas wykonania. Różnica pomiędzy wariantami po indeksowaniu wyniosła około 3,60 ms.

**Indeks nie musi być wykorzystywany w każdej części zapytania.** W badanych planach skanowanie przejść (`nodes c`) nadal odbywało się sekwencyjnie, natomiast indeks GiST był wykorzystywany przy wyszukiwaniu latarni (`nodes l`), więc planer PostgreSQL dobiera sposób dostępu do danych niezależnie dla poszczególnych operacji.

### Porównanie zgodności wyników

W celu sprawdzenia poprawności obu metod porównano identyfikatory przejść zwracanych przez zapytania wykorzystujące `geography` i EPSG:2180. Wykorzystano skrypt `06_m2_porownanie_wynikow.sql`.

```bash
Get-Content .\sql\06_m2_porownanie_wynikow.sql -Raw |
    docker exec -i smartcity_postgis psql -v ON_ERROR_STOP=1 -U postgres -d osm
```

Obie metody zwróciły po 103 identyfikatory przejść, a różnice pomiędzy zbiorami wynikowymi nie wystąpiły. W badanym obszarze i przy przyjętym progu 50 metrów obie metody dały zatem zgodne wyniki.

| Miara | Wynik |
|---|---:|
| `geography_count` | 103 |
| `epsg2180_count` | 103 |
| `tylko_geography` | 0 |
| `tylko_epsg2180` | 0 |

### Analiza jakości danych - tag `lit`

Drugą częścią Milestone 2 była analiza kompletności informacji o oświetleniu zapisanych w tagu `lit` obiektów `ways`. Wykorzystano skrypt `05_m2_jakosc_lit.sql`.

```bash
Get-Content .\sql\05_m2_jakosc_lit.sql -Raw |
    docker exec -i smartcity_postgis psql -v ON_ERROR_STOP=1 -U postgres -d osm
```

Tag `lit` występuje w 1 848 obiektach, co stanowi około 10,93% wszystkich obiektów `ways`, a około 89,07% obiektów nie zawiera jawnej informacji o oświetleniu.

| Miara | Liczba |
|---|---:|
| Wszystkie obiekty `ways` | 16 906 |
| Obiekty z tagiem `lit` | 1 848 |
| Obiekty bez tagu `lit` | 15 058 |
| `lit=yes` | 1 727 |
| `lit=no` | 121 |
| Inne wartości tagu `lit` | 0 |

Wśród obiektów posiadających tag `lit` dominują wartości `yes` - 1 727 przypadków. Wartość `no` występuje w 121 przypadkach. W analizowanym zbiorze nie stwierdzono innych wartości tego tagu.

### Kompletność tagu `lit` wśród dróg w obszarze projektu

Tabela `ways` zawiera nie tylko drogi, ale również m.in. budynki i ogrodzenia, a dzięki opcji `completeWays=yes` także drogi wykraczające poza bbox. Dla sieci pieszej istotniejsza jest kompletność tagu `lit` wśród obiektów `highway=*` w obszarze projektu. Tę część analizy obejmują dwa ostatnie zapytania skryptu `05_m2_jakosc_lit.sql`.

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

Wśród obiektów `highway` przecinających obszar projektu informację o oświetleniu ma około **34,1% obiektów**czyli znacznie więcej niż wynika z analizy wszystkich obiektów `ways`. Zestawienie dotyczy obiektów OSM ways, a nie odcinków grafu utworzonych później w M3. Ścieżki piesze są opisane częściej niż jezdnie. Nadal jednak dla około dwóch trzecich odcinków sieci brak jawnej informacji o oświetleniu.

Brak tagu `lit` nie jest równoważny wartości `lit=no`. Oznacza jedynie, że w danych OSM nie zapisano informacji o oświetleniu danego obiektu. Rozróżnienie tych przypadków jest istotne przy późniejszym przypisywaniu kosztów do krawędzi grafu.

### **Uzupełnienie bazy danych**

Analiza tagu lit wykazała braki informacji o oświetleniu w danych OSM. W celu ich uzupełnienia przeanalizowano dwa źródła danych przestrzennych: **GESUT (Geodezyjna Ewidencja Sieci Uzbrojenia Terenu)**, zawierający informacje o sieciach uzbrojenia i związanych z nimi urządzeniach, oraz **BDOT500**, obejmujący obiekty topograficzne.

Do dalszej analizy wybrano GESUT, ponieważ zawiera informacje o infrastrukturze elektroenergetycznej, w tym urządzeniach oświetleniowych. Wykorzystano dwie usługi mapowe:
1. **Krajowa Integracja Uzbrojenia Terenu (KIUT) - GUGiK:**  
   [https://integracja.gugik.gov.pl/cgi-bin/KrajowaIntegracjaUzbrojeniaTerenu](https://integracja.gugik.gov.pl/cgi-bin/KrajowaIntegracjaUzbrojeniaTerenu)
2. **GESUT - Małopolska Infrastruktura Informacji Przestrzennej (MSIP Kraków):**  
   [https://geodezja.eco.um.krakow.pl/cgi-bin/krakow-gesut](https://geodezja.eco.um.krakow.pl/cgi-bin/krakow-gesut)

Usługi prezentowały pokrywające się dane, dlatego nie traktowano ich jako dwóch niezależnych zbiorów. Ponieważ udostępniają dane w formie mapowej (WMS), lokalizacje latarni odczytano i zwektoryzowano ręcznie w QGIS, zapisując je w tabeli gesut_latarnie w bazie PostGIS.

#### Weryfikacja i pozyskanie danych

Usługi GESUT dodano do QGIS jako warstwy WMS. Na podstawie widocznych obiektów ręcznie zdigitalizowano punkty lokalizacji latarni ulicznych, które zapisano w tabeli `gesut_latarnie` w PostgreSQL.

Tabela zawiera 3 154 punkty, kolumnę `id_0` (identyfikator i klucz główny) oraz `geom` (geometria punktowa w układzie EPSG:2180). Dla geometrii utworzono indeks przestrzenny GiST `sidx_gesut_latarnie_geom`.

Dane pochodzą z ręcznej digitalizacji wizualizacji usług mapowych, a nie z bezpośredniego importu pełnej bazy wektorowej GESUT. Ich dokładność zależy więc od widoczności obiektów i precyzji digitalizacji.

### Przyjęcie tolerancji przestrzennej 15 metrów

Do przypisywania punktów GESUT do odcinków dróg zastosowano funkcję `ST_DWithin()` z progiem 15 metrów. Tolerancja uwzględnia fakt, że latarnie mogą znajdować się w pewnej odległości od osi drogi.

Wartość 15 metrów jest parametrem przyjętym na potrzeby analizy, a nie normatywnym zasięgiem oświetlenia. Znalezienie latarni w tym promieniu oznacza przestrzenne powiązanie jej z odcinkiem, ale nie potwierdza, że cały odcinek jest oświetlony.

Próg 15 metrów pełni inną funkcję niż zastosowane wcześniej 50 metrów:
- **15 m** - przypisanie punktu latarni do geometrii odcinka drogi;
- **50 m** - wyszukiwanie latarni w sąsiedztwie przejścia dla pieszych.

#### Porównanie informacji OSM i GESUT

Do porównania kompletności danych o oświetleniu wykorzystano skrypt `07_m2_gesut_jakosc.sql`.

```bash
Get-Content .\sql\07_m2_gesut_jakosc.sql -Raw |
    docker exec -i smartcity_postgis psql -v ON_ERROR_STOP=1 -U postgres -d osm
```

Pierwsze zapytanie przypisało obiekty `highway` do pięciu kategorii na podstawie tagu `lit` w OSM oraz obecności punktu GESUT w odległości do 15 m.

| Status informacji o oświetleniu | Liczba | Udział |
|---|---:|---:|
| `lit=yes` (OSM) | 1 635 | 32,0% |
| Brak `lit` w OSM - punkt GESUT do 15 m | 2 169 | 42,4% |
| `lit=no` w OSM - punkt GESUT do 15 m | 93 | 1,8% |
| `lit=no` w OSM - brak punktu GESUT do 15 m | 13 | 0,3% |
| Brak informacji w obu źródłach | 1 200 | 23,5% |
| **Razem** | **5 110** | **100%** |

W 2 169 przypadkach przy obiekcie bez tagu `lit` w OSM znaleziono punkt GESUT w odległości do 15 metrów. Jest to dodatkowa informacja przestrzenna, a nie uzupełnienie atrybutu OSM ani potwierdzenie oświetlenia całego odcinka. Z kolei 93 obiekty wykazały rozbieżność między źródłami: tag `lit=no` w OSM, ale punkt GESUT w pobliżu drogi.

Drugie zapytanie porównało dostępność informacji dla infrastruktury pieszej oraz jezdni i pozostałych dróg. Za dostępność informacji uznano obecność tagu `lit` w OSM lub punktu GESUT w odległości do 15 m.

| Rodzaj drogi | Wszystkie | Informacja z OSM | Udział OSM | Informacja z OSM lub GESUT | Udział OSM lub GESUT |
|---|---:|---:|---:|---:|---:|
| Jezdnie i pozostałe | 1 615 | 437 | 27,1% | 1 244 | 77,0% |
| Piesze | 3 495 | 1 304 | 37,3% | 2 666 | 76,3% |

Po uwzględnieniu obu źródeł dostępność informacji wzrosła do około **76,5%** analizowanych obiektów. Dla infrastruktury pieszej wzrost wyniósł z **37,3% do 76,3%,** a dla jezdni i pozostałych dróg - z **27,1% do 77,0%.**

Dane GESUT znacząco uzupełniają informacje dostępne w OSM. Nie oznacza to jednak, że każdy odcinek z przypisanym punktem GESUT jest faktycznie oświetlony. W dalszej analizie należy zatem rozróżniać informacje pochodzące z OSM, powiązania przestrzenne z punktami GESUT oraz obiekty bez dostępnych danych.

## **Milestone 3 - modelowanie sieci i wyznaczanie tras**

Celem trzeciego etapu jest zbudowanie grafu sieci pieszej w Memgraph na podstawie danych OSM, przeniesienie informacji o oświetleniu z PostGIS do Memgraph oraz wyznaczenie trzech tras pomiędzy wybranymi punktami A i B:
- **najkrótszej** - minimalizującej długość drogi;
- **trasa z podstawowymi wagami oświetlenia**;
- **preferującej oświetlone odcinki** - minimalizującej długość z uwzględnieniem dodatkowego kosztu odcinków bez potwierdzonej informacji o oświetleniu.

### Model grafu

Graf reprezentuje sieć pieszą jako skierowane relacje pomiędzy węzłami OSM. Każdy węzeł odpowiada punktowi OSM, a każda relacja `SEGMENT` - odcinkowi pomiędzy dwoma kolejnymi punktami tej samej drogi.

**Węzeł `OSMNode`:**

| Właściwość | Znaczenie |
|---|---|
| `osm_id` | identyfikator węzła OSM |
| `lon`, `lat` | współrzędne geograficzne |

**Relacja `SEGMENT`:**

| Właściwość | Znaczenie |
|---|---|
| `edge_key` | identyfikator odcinka (`way_id` + kolejność) |
| `way_id` | identyfikator drogi OSM |
| `length_m` | długość odcinka w metrach |
| `lit_status` | klasyfikacja informacji o oświetleniu |
| `routing_cost` | koszt wykorzystywany przy wyznaczaniu trasy |

Relacje są zapisywane kierunkowo zgodnie z kolejnością węzłów OSM. Zapytania `WSHORTEST` wykorzystane w eksperymencie stosują jednak wzorzec relacji bez określenia kierunku, dlatego dopuszczają przechodzenie połączeń w obu kierunkach.

W obecnym modelu nie uwzględniono ograniczeń kierunkowych dla ruchu pieszego, np. `oneway:foot`.

Węzeł OSM nie musi odpowiadać skrzyżowaniu – może być również pośrednim wierzchołkiem geometrii drogi. Relacja `SEGMENT` reprezentuje połączenie dwóch kolejnych węzłów tej samej drogi OSM.

Widok `v_m3_segments` wybiera określone typy `highway`, m.in. `footway`, `path`, `pedestrian`, `residential`, `service`, `primary` i `cycleway`. Odrzuca obiekty z jawnym `foot=no/private` lub `access=no/private`. Nie jest to pełny model dostępności pieszej i nie uwzględnia wszystkich reguł dostępu ani barier terenowych.

Relacje są zapisane zgodnie z kolejnością węzłów OSM, ale zapytania routingu traktują je jako dwukierunkowe. Ograniczenia kierunkowe dla ruchu pieszego nie są obecnie modelowane.

### Przygotowanie odcinków w PostGIS

Do odtworzenia kolejności punktów wykorzystano tabelę `way_nodes` z kolumnami: `way_id`, `node_id`, `sequence_id`. Liczba rekordów `way_nodes`: **137 165**, a obiektów `ways` oznaczonych tagiem `highway`: **5 110**.

Widok `v_m3_segments`, zdefiniowany w `sql/08_m3_siec_piesza.sql`, przygotowuje kolejne odcinki dróg. Wykorzystuje funkcję okienkową `LEAD()` do pobrania następnego węzła w obrębie tej samej drogi.

Dla każdego odcinka obliczana jest długość w metrach w układzie EPSG:2180. Następnie przypisywany jest status oświetlenia na podstawie tagu `lit` w OSM i obecności punktu GESUT w odległości do 15 metrów.

Utworzenie widoku:

```bash
Get-Content .\sql\08_m3_siec_piesza.sql -Raw |
    docker exec -i smartcity_postgis psql -v ON_ERROR_STOP=1 -U postgres -d osm
```

**Klasyfikacja odcinków**
| Status | Warunek |
|---|---|
| `lit_yes_osm` | OSM zawiera `lit=yes` |
| `lit_no_osm` | OSM zawiera `lit=no`, bez punktu GESUT w pobliżu |
| `conflict_osm_no_gesut` | OSM zawiera `lit=no`, ale punkt GESUT znajduje się w pobliżu |
| `gesut_nearby` | Brak tagu `lit` w OSM i punkt GESUT w odległości do 15 m |
| `unknown` | Brak informacji w OSM i brak punktu GESUT w przyjętym promieniu |

### Wyniki przygotowania sieci

| Parametr | Wynik |
|---|---:|
| Odcinki sieci | 19 308 |
| Różne drogi (`way_id`) | 4 827 |
| Minimalna długość odcinka | 0,093 m |
| Średnia długość odcinka | 9,09 m |
| Maksymalna długość odcinka | 312,89 m |

Rozkład statusów:

| Status | Liczba odcinków | Udział |
|---|---:|---:|
| `lit_yes_osm` | 7 568 | 39,20% |
| `gesut_nearby` | 6 493 | 33,63% |
| `unknown` | 4 705 | 24,37% |
| `lit_no_osm` | 279 | 1,44% |
| `conflict_osm_no_gesut` | 263 | 1,36% |
| **Razem** | **19 308** | **100%** |

### Koszty routingu

Wagi kosztu są przyjętymi parametrami eksperymentalnymi. Nie stanowią modelu fotometrycznego ani oceny bezpieczeństwa. W pierwszym wariancie koszt relacji jest równy długości odcinka:

\[
C_1 = length_m
\]

W drugim wariancie zastosowano podstawowe wagi:

| Status | Koszt |
|---|---:|
| `lit_yes_osm` | \(1.0 \cdot length_m\) |
| `gesut_nearby` | \(1.0 \cdot length_m\) |
| `unknown` | \(1.5 \cdot length_m\) |
| `conflict_osm_no_gesut` | \(1.5 \cdot length_m\) |
| `lit_no_osm` | \(3.0 \cdot length_m\) |

Wartość `routing_cost` jest wagą eksperymentalną, a nie czasem przejścia ani rzeczywistą odległością.

W celu sprawdzenia wpływu siły kar przygotowano dodatkowy widok `v_m3_segments_test` z wzmocnionymi wagami:

```BASH
Get-Content .\sql\10_m3_routing_cost_test.sql -Raw |
  docker exec -i smartcity_postgis psql -v ON_ERROR_STOP=1 -U postgres -d osm
```

| Status | Koszt testowy |
|---|---:|
| `lit_yes_osm` | \(1.0 \cdot length_m\) |
| `gesut_nearby` | \(1.0 \cdot length_m\) |
| `unknown` | \(5.0 \cdot length_m\) |
| `conflict_osm_no_gesut` | \(7.0 \cdot length_m\) |
| `lit_no_osm` | \(10.0 \cdot length_m\) |

Po utworzeniu widoku `v_m3_segments` skrypt `sql/09_m3_weryfikacja_grafu.sql` sprawdza poprawność danych przed ich importem do bazy grafowej. Weryfikuje on:
- liczbę rekordów i rozkład statusów oświetlenia,
- poprawność długości oraz kosztów przejścia,
- brak pustych wartości (NULL) i unikalność identyfikatorów odcinków,
- spójność węzłów początkowych i końcowych z tabelą nodes.

```bash
Get-Content .\sql\09_m3_weryfikacja_grafu.sql -Raw |
    docker exec -i smartcity_postgis psql -v ON_ERROR_STOP=1 -U postgres -d osm
```

### Integracja PostGIS - Memgraph

Dane zostaną przeniesione do Memgraph za pomocą skryptu Python  `python/import_graph.py`. Do połączenia z PostgreSQL zostanie wykorzystany `psycopg2`, a do komunikacji z Memgraph - sterownik Python obsługujący protokół Bolt.

```bash 
python python/import_graph.py
```

Skrypt tworzy graf na podstawie widoku `v_m3_segments` z **17335 węzłami** i **19308 odcinkami**. Przed importem usuwa istniejące węzły i relacje, dlatego należy uruchamiać go wyłącznie na bazie przeznaczonej dla projektu. 

Wartość `routing_cost_test` została przekazana do istniejących relacji za pomocą `python/update_routing_cost.py`. Skrypt odczytuje wartości z widoku `v_m3_segments_test` i aktualizuje **19308 relacji** na podstawie `edge_key`, bez ponownego importowania grafu. Wszystkie relacje otrzymały testową właściwość kosztu.

```bash
python python/update_routing_cost.py
```

Walidacja Shapely porównuje długość odcinka odtworzonego z końcowych współrzędnych z `length_m` wyliczonym przez PostGIS w EPSG:2180. Domyślna tolerancja wynosi 5 cm.

```bash
python .\python\validate_m3_geometries.py
```

### Weryfikacja grafu

Po imporcie należy sprawdzić liczbę węzłów i relacji:

```cypher
MATCH (n:OSMNode)
RETURN count(n) AS liczba_wezlow;
```

```cypher
MATCH ()-[r:SEGMENT]->()
RETURN count(r) AS liczba_odcinkow;
```

| Element | PostgreSQL / widok | Memgraph |
|---|---:|---:|
| Węzły | 17 335 unikalnych punktów końcowych | 17 335 |
| Odcinki / relacje | 19 308 | 19 308 |

Rozkład statusów w Memgraph był zgodny z widokiem PostgreSQL:

| Status | Liczba relacji |
|---|---:|
| `lit_yes_osm` | 7 568 |
| `gesut_nearby` | 6 493 |
| `unknown` | 4 705 |
| `lit_no_osm` | 279 |
| `conflict_osm_no_gesut` | 263 |

Dodatkowo można sprawdzić spójność sieci za pomocą algorytmu składowych spójnych z MAGE `weakly_connected_components`. Pozwala to wykryć rozłączne części grafu i ocenić, czy sieć została poprawnie odtworzona.

```cypher
CALL mg.load_all();

CALL weakly_connected_components.get()
YIELD node, component_id
RETURN component_id, count(*) AS liczba_wezlow
ORDER BY liczba_wezlow DESC
LIMIT 10;
```

Największa składowa zawierała **16 812 węzłów**, czyli około **97,0% wszystkich węzłów**. Pozostałe węzły należały do mniejszych składowych. Węzły początkowy i końcowy wybranej trasy należały do tej samej składowej, co umożliwiało wyznaczenie ścieżki. Identyfikator składowej jest wynikiem obliczenia i nie należy traktować wartości `0` jako stałej identyfikującej największą składową.

Przed wyznaczeniem trasy sprawdzono, czy węzły początkowy i końcowy należą do tej samej składowej. Oba otrzymały `component_id = 0`, dlatego możliwe było wyznaczenie między nimi ścieżki.

### Wyznaczanie tras

Do routingu wykorzystano `WSHORTEST` – mechanizm ważonego wyszukiwania najkrótszej ścieżki w Memgraph. W zależności od wariantu jako wagę relacji wskazywano `length_m`, `routing_cost` lub `routing_cost_test`.

Wybrano następujące lokalizacje jako **punkt początkowy i końcowy**:
| Punkt | Współrzędne | Najbliższy węzeł OSM | Odległość |
|---|---|---:|---:|
| AGH Rektorat | 50.0649424, 19.9231884 | 2401456309 | 8,24 m |
| Dom Studencki DS1 Olimp | 50.069027, 19.904224 | 9788952915 | 16,64 m |

Współrzędne dopasowano do najbliższych węzłów sieci pieszej. Odległości oznaczają odległość punktu wskazanego przez użytkownika od wybranego węzła grafu.

#### Wariant 1 - najkrótsza trasa

W pierwszym wariancie minimalizowano sumę długości relacji:

```cypher
MATCH (start:OSMNode {osm_id: 2401456309}),
      (finish:OSMNode {osm_id: 9788952915})
MATCH path = (start)-[relationships:SEGMENT *WSHORTEST
    (r, n | r.length_m) total_cost]-(finish)
RETURN
    path,
    total_cost AS dlugosc_kosztowa_m,
    size(relationships) AS liczba_odcinkow,
    reduce(
        total = 0.0,
        r IN relationships | total + r.length_m
    ) AS dlugosc_trasy_m;
```

| Parametr | Wartość |
|---|---:|
| Długość trasy | 1 613,67 m |
| Liczba odcinków | 125 |
| Liczba węzłów na ścieżce | 126 |

#### Wariant 2 – trasa z podstawowymi wagami oświetlenia

W drugim wariancie minimalizowano sumę `routing_cost`:

```cypher
MATCH (start:OSMNode {osm_id: 2401456309}),
      (finish:OSMNode {osm_id: 9788952915})
MATCH path = (start)-[relationships:SEGMENT *WSHORTEST
    (r, n | r.routing_cost) total_cost]-(finish)
RETURN
    path,
    total_cost AS koszt_trasy,
    size(relationships) AS liczba_odcinkow,
    reduce(
        total = 0.0,
        r IN relationships | total + r.length_m
    ) AS rzeczywista_dlugosc_m,
    reduce(
        total = 0,
        r IN relationships |
        total + CASE WHEN r.lit_status = 'lit_yes_osm' THEN 1 ELSE 0 END
    ) AS lit_yes,
    reduce(
        total = 0,
        r IN relationships |
        total + CASE WHEN r.lit_status = 'gesut_nearby' THEN 1 ELSE 0 END
    ) AS gesut_nearby,
    reduce(
        total = 0,
        r IN relationships |
        total + CASE WHEN r.lit_status = 'unknown' THEN 1 ELSE 0 END
    ) AS unknown,
    reduce(
        total = 0,
        r IN relationships |
        total + CASE WHEN r.lit_status IN
            ['lit_no_osm', 'conflict_osm_no_gesut']
            THEN 1 ELSE 0 END
    ) AS no_or_conflict;
```

| Parametr | Wartość |
|---|---:|
| Długość fizyczna | 1 613,67 m |
| Koszt routingu | 1 623,23 |
| Liczba odcinków | 125 |
| `lit_yes_osm` | 118 |
| `gesut_nearby` | 5 |
| `unknown` | 2 |
| `lit_no_osm` lub konflikt | 0 |

#### Wariant 3 – trasa ze wzmocnionymi karami

W trzecim wariancie wykorzystano testową właściwość `routing_cost_test`, w której zwiększono koszty odcinków z brakiem lub negatywną informacją o oświetleniu. Zapytanie ma taką samą strukturę jak w wariancie drugim, ale jako wagę wykorzystuje `r.routing_cost_test`:

```cypher
MATCH (start:OSMNode {osm_id: 2401456309}),
      (finish:OSMNode {osm_id: 9788952915})
MATCH path = (start)-[relationships:SEGMENT *WSHORTEST
    (r, n | r.routing_cost_test) total_cost]-(finish)
RETURN
    path,
    total_cost AS koszt_trasy,
    size(relationships) AS liczba_odcinkow,
    reduce(
        total = 0.0,
        r IN relationships | total + r.length_m
    ) AS rzeczywista_dlugosc_m,
    reduce(
        total = 0,
        r IN relationships |
        total + CASE WHEN r.lit_status = 'lit_yes_osm' THEN 1 ELSE 0 END
    ) AS lit_yes,
    reduce(
        total = 0,
        r IN relationships |
        total + CASE WHEN r.lit_status = 'gesut_nearby' THEN 1 ELSE 0 END
    ) AS gesut_nearby,
    reduce(
        total = 0,
        r IN relationships |
        total + CASE WHEN r.lit_status = 'unknown' THEN 1 ELSE 0 END
    ) AS unknown,
    reduce(
        total = 0,
        r IN relationships |
        total + CASE WHEN r.lit_status IN
            ['lit_no_osm', 'conflict_osm_no_gesut']
            THEN 1 ELSE 0 END
    ) AS no_or_conflict;
```

| Parametr | Wartość |
|---|---:|
| Długość fizyczna | 1 613,67 m |
| Koszt routingu | 1 690,17 |
| Liczba odcinków | 125 |
| `lit_yes_osm` | 118 |
| `gesut_nearby` | 5 |
| `unknown` | 2 |
| `lit_no_osm` lub konflikt | 0 |

### Porównanie wyników routingu

Wszystkie trzy warianty zwróciły tę samą trasę. Zmiana wag nie spowodowała wyboru innego przebiegu, ponieważ najkrótsza trasa już zawierała 118 odcinków `lit_yes_osm`, 5 odcinków `gesut_nearby` i tylko 2 odcinki `unknown`. Nie zawierała odcinków sklasyfikowanych jako `lit_no_osm` lub konflikt.

| Parametr | Najkrótsza trasa | Podstawowe wagi | Wzmocnione wagi |
|---|---:|---:|---:|
| Długość fizyczna [m] | 1 613,67 | 1 613,67 | 1 613,67 |
| Koszt routingu | 1 613,67 | 1 623,23 | 1 690,17 |
| Liczba odcinków | 125 | 125 | 125 |
| `lit_yes_osm` | 118 | 118 | 118 |
| `gesut_nearby` | 5 | 5 | 5 |
| `unknown` | 2 | 2 | 2 |
| `lit_no_osm` lub konflikt | 0 | 0 | 0 |

Zwiększenie kar wpłynęło na wartość funkcji kosztu, ale nie zmieniło wybranej ścieżki. Koszt wzrósł z 1 623,23 do 1 690,17, podczas gdy długość fizyczna pozostała równa 1 613,67 m. W badanym przypadku wariant najkrótszy już prowadził przez odcinki z informacją o oświetleniu lub z punktem GESUT w pobliżu.

Eksport warstwy i statystyk:

```bash
python .\python\export_geodata.py
```

Wyniki w `data/processed/`:
- `m3_segments.gpkg` – warstwa odcinków z atrybutami i geometrią;
- `m3_status_summary.csv` – liczebność, udział i łączna długość klas;
- `m3_status_map.png` – mapa poglądowa klas informacji o oświetleniu.

## **Milestone 4 – porównanie silników routingu i aplikacja**

Celem etapu jest porównanie wyznaczania tras w Memgraph i pgRouting dla tej samej sieci, punktów początkowego i końcowego oraz trzech wariantów kosztu. Wyniki prezentowane są w aplikacji Streamlit i mogą być dodatkowo analizowane w eksperymentach wsadowych.

### Przygotowanie pgRouting

Skrypt `sql/11_m4_pgrouting.sql` tworzy rozszerzenie `pgrouting` i widok `v_m4_pgr_edges`. Widok przekształca odcinki z `v_m3_segments` i `v_m3_segments_test` do formatu wymaganego przez `pgr_dijkstra`, nadając odcinkom deterministyczne ID i udostępniając trzy kolumny kosztu. `pgRouting` i `Memgraph` otrzymują te same węzły, odcinki oraz wagi. W obu silnikach ruch jest traktowany jako dwukierunkowy (`directed = false` w pgRouting oraz
niedirectionalny wzorzec relacji w zapytaniu Memgraph).

Zawiera:
- `id` – identyfikator krawędzi;
- `source`, `target` – identyfikatory węzłów OSM;
- `length_m`, `routing_cost`, `routing_cost_test` – warianty kosztu;
- `edge_key`, `lit_status` – identyfikator odcinka i status informacji o oświetleniu.

Identyfikator `id` jest wyznaczany przez `ROW_NUMBER()` uporządkowany po `edge_key`. Widok należy odtworzyć po zmianie danych wejściowych.

```powershell
Get-Content .\sql\10_m3_routing_cost_test.sql -Raw |
    docker exec -i smartcity_postgis psql -v ON_ERROR_STOP=1 -U postgres -d osm

Get-Content .\sql\11_m4_pgrouting.sql -Raw |
    docker exec -i smartcity_postgis psql -v ON_ERROR_STOP=1 -U postgres -d osm
```

### Porównanie Memgraph i pgRouting

Oba silniki otrzymują te same identyfikatory węzłów OSM oraz korzystają z tych samych trzech wag:

| Wariant | Waga |
|---|---|
| Najkrótsza | `length_m` |
| Podstawowe wagi | `routing_cost` |
| Wzmocnione wagi | `routing_cost_test` |

Memgraph wykorzystuje `WSHORTEST`, a pgRouting – `pgr_dijkstra` z parametrem `directed := false`. Oba zapytania traktują połączenia jako dwukierunkowe.

Koszty są wagami eksperymentalnymi, a nie czasem przejścia.

### Aplikacja Streamlit

Aplikacja znajduje się w katalogu `app/`:

- `Mapa_tras_pieszych.py` – strona główna z mapą i wyznaczaniem tras;
- `pages/1_Porownanie_silnikow.py` – porównanie Memgraph i pgRouting.

Punkty A i B wybiera się kliknięciem na mapie. Aplikacja dopasowuje wskazane lokalizacje do najbliższych węzłów grafu (snapowanie); domyślny maksymalny dystans dopasowania wynosi 50 m. Trasa rozpoczyna się i kończy w tym węźle, a nie dokładnie w miejscu kliknięcia.

Podstrona porównawcza pobiera te same punkty z sesji Streamlit, dlatego nie wymaga ręcznego wpisywania identyfikatorów OSM.

Uruchomienie aplikacji:

```bash
docker compose up -d --build
```

Aplikacja jest dostępna pod adresem [http://localhost:8501](http://localhost:8501).

Porównanie silników wymaga poprawnie zaimportowanego grafu Memgraph, widoku `v_m4_pgr_edges` i działającego rozszerzenia pgRouting.

Podstrona prezentuje długość trasy, koszt, liczbę odcinków, czas wykonania, zgodność zestawów krawędzi oraz rozkład statusów oświetlenia. Wyniki można pobrać do pliku CSV.

### Eksperymenty 

Plik `data/routing_pairs.csv` zawiera pary identyfikatorów węzłów OSM.

Skrypt `python/run_routing_experiments.py` wykonuje porównanie dla każdej pary, trzech wariantów kosztu i obu silników. Wyniki zapisuje do `data/processed/routing_results.csv`.

```bash
python python/run_routing_experiments.py
```

Pomiar czasu obejmuje wykonanie zapytania i komunikację z bazą. Dla rzetelnej oceny wydajności należy wykonać wiele powtórzeń, uwzględnić rozgrzanie systemu i porównać mediany. Pojedynczy pomiar z aplikacji ma charakter orientacyjny.

## **Milestone 5 - wizualizacja QGIS i podsumowanie**

Wizualizacja w QGIS umożliwi przedstawienie:
- danych tras do wizualizacji w QGIS.
- sieci pieszej,
- przejść bez zmapowanych latarni w promieniu 50 metrów,
- informacji o oświetleniu odcinków,
- trasy najkrótszej,
- trasy uwzględniającej kryterium oświetlenia.
