-- MILESTONE 2: porównanie geography i EPSG:2180 oraz indeksów GiST.
-- Uruchom cały plik w jednej sesji psql. Zapisz czasy Execution Time i plany.
-- Nie wymuszamy enable_seqscan=off: interesuje nas naturalna decyzja planera.
-- Usunięcie indeksów eksperymentalnych, aby każdy pomiar rozpoczynał się od tego samego stanu bazowego.
DROP INDEX IF EXISTS idx_nodes_geom_geography_gist;
DROP INDEX IF EXISTS idx_nodes_geom_2180_gist;

ANALYZE nodes;

\echo 'A. GEOGRAPHY - pomiar przed indeksem funkcyjnym'
EXPLAIN (ANALYZE, BUFFERS)
SELECT c.id
FROM nodes c
WHERE c.tags->'highway' = 'crossing'
  AND c.geom && ST_MakeEnvelope(19.897, 50.062, 19.927, 50.073, 4326)
  AND NOT EXISTS (
    SELECT 1 FROM nodes l
    WHERE l.tags->'highway' = 'street_lamp'
      AND ST_DWithin(c.geom::geography, l.geom::geography, 50)
  );

\echo 'B. Indeks GiST dla wyrazenia geography'
CREATE INDEX IF NOT EXISTS idx_nodes_geom_geography_gist
ON nodes USING gist ((geom::geography));
ANALYZE nodes;

EXPLAIN (ANALYZE, BUFFERS)
SELECT c.id
FROM nodes c
WHERE c.tags->'highway' = 'crossing'
  AND c.geom && ST_MakeEnvelope(19.897, 50.062, 19.927, 50.073, 4326)
  AND NOT EXISTS (
    SELECT 1 FROM nodes l
    WHERE l.tags->'highway' = 'street_lamp'
      AND ST_DWithin(c.geom::geography, l.geom::geography, 50)
  );

\echo 'C. EPSG:2180 - pomiar przed indeksem funkcyjnym'
EXPLAIN (ANALYZE, BUFFERS)
SELECT c.id
FROM nodes c
WHERE c.tags->'highway' = 'crossing'
  AND c.geom && ST_MakeEnvelope(19.897, 50.062, 19.927, 50.073, 4326)
  AND NOT EXISTS (
    SELECT 1 FROM nodes l
    WHERE l.tags->'highway' = 'street_lamp'
      AND ST_DWithin(
        ST_Transform(c.geom, 2180),
        ST_Transform(l.geom, 2180),
        50
      )
  );

\echo 'D. Indeks GiST dla geometrii przetransformowanej do EPSG:2180'
CREATE INDEX IF NOT EXISTS idx_nodes_geom_2180_gist
ON nodes USING gist (ST_Transform(geom, 2180));
ANALYZE nodes;

EXPLAIN (ANALYZE, BUFFERS)
SELECT c.id
FROM nodes c
WHERE c.tags->'highway' = 'crossing'
  AND c.geom && ST_MakeEnvelope(19.897, 50.062, 19.927, 50.073, 4326)
  AND NOT EXISTS (
    SELECT 1 FROM nodes l
    WHERE l.tags->'highway' = 'street_lamp'
      AND ST_DWithin(
        ST_Transform(c.geom, 2180),
        ST_Transform(l.geom, 2180),
        50
      )
  );
