-- Przejścia bez zmapowanej latarni w promieniu 50 m.
-- geography zapewnia odległość w metrach dla danych wejściowych w EPSG:4326.
-- Przejścia są ograniczone do bbox. Latarni nie ograniczamy bboxem, bo obiekt
-- po drugiej stronie granicy może leżeć w odległości do 50 m od przejścia.
SELECT c.id, c.geom
FROM nodes c
WHERE c.tags->'highway' = 'crossing'
  AND c.geom && ST_MakeEnvelope(19.897, 50.062, 19.927, 50.073, 4326)
  AND NOT EXISTS (
    SELECT 1
    FROM nodes l
    WHERE l.tags->'highway' = 'street_lamp'
      AND ST_DWithin(c.geom::geography, l.geom::geography, 50)
  )
ORDER BY c.id;
