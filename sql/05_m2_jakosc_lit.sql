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
