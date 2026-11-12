-- Kontrola liczby obiektów i tagów w obszarze projektu.
SELECT 'nodes' AS tabela, COUNT(*) AS liczba FROM nodes
UNION ALL SELECT 'ways', COUNT(*) FROM ways
UNION ALL SELECT 'relations', COUNT(*) FROM relations;

SELECT tags->'highway' AS typ, COUNT(*) AS liczba
FROM nodes
WHERE tags->'highway' IN ('crossing', 'street_lamp')
  AND geom && ST_MakeEnvelope(19.897, 50.062, 19.927, 50.073, 4326)
GROUP BY 1
ORDER BY 1;

SELECT tags->'lit' AS lit, COUNT(*) AS liczba
FROM ways
WHERE tags ? 'lit'
GROUP BY 1
ORDER BY 1;
