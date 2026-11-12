-- MILESTONE 2: porównanie identyfikatorów przejść zwracanych przez geography
-- i EPSG:2180. Wynik 0 w obu kolumnach oznacza zgodność zbiorów identyfikatorów.
WITH geo AS (
  SELECT c.id
  FROM nodes c
  WHERE c.tags->'highway' = 'crossing'
    AND c.geom && ST_MakeEnvelope(19.897, 50.062, 19.927, 50.073, 4326)
    AND NOT EXISTS (
      SELECT 1 FROM nodes l
      WHERE l.tags->'highway' = 'street_lamp'
        AND ST_DWithin(c.geom::geography, l.geom::geography, 50)
    )
),
proj AS (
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
    )
)
SELECT
  (SELECT COUNT(*) FROM geo) AS geography_count,
  (SELECT COUNT(*) FROM proj) AS epsg2180_count,
  (SELECT COUNT(*) FROM (SELECT id FROM geo EXCEPT SELECT id FROM proj) d) AS tylko_geography,
  (SELECT COUNT(*) FROM (SELECT id FROM proj EXCEPT SELECT id FROM geo) d) AS tylko_epsg2180;
