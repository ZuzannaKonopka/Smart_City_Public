# Aplikacja Smart City – routing pieszy

Aplikacja Streamlit wykorzystuje istniejący widok PostGIS `v_m3_segments` i graf Memgraph przygotowany w M3.

## Funkcjonalności

1. Użytkownik wybiera tryb ustawiania punktu A albo B i klika lokalizację na mapie.
2. PostGIS dopasowuje kliknięcie do najbliższego węzła występującego w `v_m3_segments`.
3. Punkty oddalone o więcej niż 50 m od sieci są odrzucane (limit można zmienić zmienną `MAX_SNAP_DISTANCE_M`).
4. Memgraph wyznacza niezależnie trzy ścieżki: według `length_m`, `routing_cost` i `routing_cost_test`.
5. Aplikacja pokazuje trasy, długości, liczbę odcinków i rozkład statusów oświetlenia. Wyniki można pobrać jako CSV.

## Uruchomienie

Aplikacja skłąda się z:
- `app/streamlit_app.py` – aplikacja Streamlit,
- `app/Dockerfile` – obraz aplikacji,

Z katalogu głównego repozytorium:

```powershell
docker compose up -d --build app
```

Aplikacja będzie dostępna pod adresem `http://localhost:8501`.

PostgreSQL/PostGIS i Memgraph muszą działać, a widok `v_m3_segments` oraz graf M3 muszą być wcześniej przygotowane. W relacjach musi istnieć `routing_cost_test` (uruchomiono wcześniej `python python/update_routing_cost.py`).

Aplikacja nie importuje (nie uruchamia `import_graph.py`) ani nie modyfikuje grafu.

## Uruchomienie lokalne

```powershell
python -m pip install -r requirements.txt
streamlit run app/streamlit_app.py
```

Domyślnie połączenia są kierowane do PostgreSQL `localhost:5433` i Memgraph `bolt://localhost:7687`.

## Zmienne środowiskowe

| Zmienna | Domyślna wartość | Opis |
|---|---|---|
| `PG_HOST` | `localhost` | Host PostgreSQL |
| `PG_PORT` | `5433` | Port PostgreSQL |
| `PG_DATABASE` | `osm` | Nazwa bazy |
| `PG_USER` | `postgres` | Użytkownik PostgreSQL |
| `PG_PASSWORD` | `postgres` | Hasło PostgreSQL |
| `MEMGRAPH_URI` | `bolt://localhost:7687` | Adres Memgraph |
| `MEMGRAPH_USER` | pusty | Użytkownik Memgraph |
| `MEMGRAPH_PASSWORD` | pusty | Hasło Memgraph |
| `MAX_SNAP_DISTANCE_M` | `50` | Maksymalna odległość kliknięcia od węzła grafu |

## Ograniczenia

- Kliknięcie jest dopasowywane do najbliższego istniejącego węzła OSM, a nie do najbliższego punktu na geometrii krawędzi. Aplikacja pokazuje odległość dopasowania.
- Graf odzwierciedla kryteria kwalifikacji dróg z M3. Nie jest kompletną, urzędową siecią chodników ani pełnym modelem wszystkich ograniczeń dostępu i kierunkowości ruchu pieszego.
- Status GESUT oznacza bliskość zdigitalizowanego punktu GESUT do odcinka, a nie potwierdzenie, że odcinek jest oświetlony.
- Każdy wariant trasy jest optymalizowany niezależnie. Koszt wagowy nie jest długością fizyczną trasy.
- Aplikacja nie usuwa, nie importuje i nie aktualizuje danych w bazach.
