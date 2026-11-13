-- MILESTONE 2: kontrola kompletności i rozkładu tagu lit.
SELECT
    COUNT(*) AS wszystkie_ways,
    COUNT(*) FILTER (WHERE tags ? 'lit') AS ways_z_lit,
    COUNT(*) FILTER (WHERE NOT COALESCE(tags ? 'lit', false)) AS ways_bez_lit,
    COUNT(*) FILTER (WHERE tags->'lit' = 'yes') AS lit_yes,
    COUNT(*) FILTER (WHERE tags->'lit' = 'no') AS lit_no,
    COUNT(*) FILTER (
      WHERE tags ? 'lit' AND tags->'lit' NOT IN ('yes', 'no')
    ) AS lit_inne
FROM ways;

SELECT COALESCE(tags->'lit', '[brak tagu]') AS wartosc_lit,
       COUNT(*) AS liczba
FROM ways
GROUP BY 1
ORDER BY liczba DESC, wartosc_lit;

-- Przykładowe wartości inne niż yes/no, jeśli występują.
SELECT id, tags->'highway' AS highway, tags->'lit' AS lit
FROM ways
WHERE tags ? 'lit'
  AND tags->'lit' NOT IN ('yes', 'no')
ORDER BY id
LIMIT 50;


-- Tylko drogi (highway=*) w obszarze projektu.
-- Rozkład tagu lit dla dróg w bboxie.
SELECT COALESCE(tags->'lit', '[brak tagu]') AS wartosc_lit,
       COUNT(*) AS liczba,
       ROUND(100.0 * COUNT(*) / SUM(COUNT(*)) OVER (), 1) AS procent
FROM ways
WHERE tags ? 'highway'
  AND linestring && ST_MakeEnvelope(19.897, 50.062, 19.927, 50.073, 4326)
GROUP BY 1
ORDER BY liczba DESC, wartosc_lit;

-- Kompletność tagu lit: ścieżki piesze a jezdnie i pozostałe drogi.
SELECT CASE
         WHEN tags->'highway' IN ('footway', 'path', 'pedestrian', 'steps',
                                  'living_street', 'crossing')
         THEN 'piesze'
         ELSE 'jezdnie_i_inne'
       END AS rodzaj_drogi,
       COUNT(*) AS wszystkie,
       COUNT(*) FILTER (WHERE tags ? 'lit') AS z_lit,
       ROUND(100.0 * COUNT(*) FILTER (WHERE tags ? 'lit') / COUNT(*), 1) AS procent_z_lit
FROM ways
WHERE tags ? 'highway'
  AND linestring && ST_MakeEnvelope(19.897, 50.062, 19.927, 50.073, 4326)
GROUP BY 1
ORDER BY 1;
