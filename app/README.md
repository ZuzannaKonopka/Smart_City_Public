# Smart City AGH – aplikacja interaktywna

Aplikacja Streamlit do wizualizacji sieci pieszej i porównywania tras wyznaczanych w Memgraph.

## Co zmieniono w wersji 2

- nowy, uporządkowany interfejs z panelem sterowania i kartami wyników;
- domyślny podkład OpenStreetMap;
- przełączane podkłady: CartoDB jasny i Esri World Imagery;
- automatyczne wyznaczanie zasięgu mapy na podstawie `v_m3_segments` – bez sztywnego bbox w kodzie;
- obrys rzeczywistego zasięgu sieci zapisanej w PostGIS;
- oddzielne warstwy statusów oświetlenia, z liczbą odcinków;
- podgląd współrzędnych kursora, pełny ekran i skala mapy;
- wizualne rozróżnienie punktu kliknięcia i węzła grafu po snapowaniu;
- niezależne obliczanie trzech wariantów tras i porównanie ich długości oraz statusów.

## Uruchomienie

Aplikacja korzysta z istniejącego `docker-compose.yml` i `requirements.txt` w katalogu głównym repozytorium. 

```powershell
docker compose up -d --build app
```

Jeżeli aplikacja nie uruchomi się, sprawdź logi:

```powershell
docker compose logs --tail=100 app
```

**Otwórz `http://localhost:8501`.**


## Wymagania danych

- PostGIS: widok `v_m3_segments` musi istnieć i zawierać `source_id`, `target_id`, `source_lon`, `source_lat`, `target_lon`, `target_lat`, `length_m`, `lit_status`, `edge_key`, `way_id`, `sequence_id`.
- Memgraph: graf M3 musi być zaimportowany.
- Relacje `SEGMENT` muszą zawierać `length_m`, `routing_cost`, `routing_cost_test`, `lit_status`.

## Podkłady mapowe

Domyślnie aplikacja otwiera OpenStreetMap. W prawym górnym rogu mapy jest kontrolka warstw – pozwala przełączyć się na jasny CartoDB lub zdjęcia satelitarne Esri. W każdym wariancie warstwy sieci i tras pochodzą z lokalnej bazy projektu.

## Ważne

- Aplikacja nie importuje ani nie usuwa grafu.
- Kliknięcia są dopasowywane do najbliższego istniejącego węzła grafu.
- Podkłady mapowe wymagają dostępu do Internetu w przeglądarce.
- Zasięg mapy jest obliczany z danych sieciowych, a nie z ręcznie wpisanych współrzędnych.
- Bliskość punktu GESUT nie jest dowodem, że dany odcinek jest oświetlony.
