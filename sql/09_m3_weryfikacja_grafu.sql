-- 09_m3_weryfikacja_grafu.sql
-- Kontrola danych i widoku v_m3_segments przed importem do Memgraph.
-- Uruchom po wykonaniu 08_m3_siec_piesza.sql.
-- Skrypt nie modyfikuje danych.

-- 1. Liczebność danych źródłowych
SELECT 'nodes' AS object_name, COUNT(*) AS row_count FROM nodes
UNION ALL
SELECT 'ways with highway', COUNT(*) FROM ways WHERE tags ? 'highway'
UNION ALL
SELECT 'way_nodes', COUNT(*) FROM way_nodes
UNION ALL
SELECT 'gesut_latarnie', COUNT(*) FROM gesut_latarnie;

-- 2. Liczba odcinków i statystyki długości
SELECT
    COUNT(*) AS segment_count,
    COUNT(DISTINCT way_id) AS distinct_way_count,
    ROUND(MIN(length_m)::numeric, 3) AS min_length_m,
    ROUND(AVG(length_m)::numeric, 3) AS avg_length_m,
    ROUND(MAX(length_m)::numeric, 3) AS max_length_m
FROM v_m3_segments;

-- 3. Rozkład statusów oświetlenia
SELECT
    lit_status,
    COUNT(*) AS segment_count,
    ROUND(100.0 * COUNT(*) / SUM(COUNT(*)) OVER (), 2) AS percentage
FROM v_m3_segments
GROUP BY lit_status
ORDER BY segment_count DESC;

-- 4. Kontrola brakujących i niepoprawnych wartości
SELECT
    COUNT(*) FILTER (WHERE source_id IS NULL) AS null_source_id,
    COUNT(*) FILTER (WHERE target_id IS NULL) AS null_target_id,
    COUNT(*) FILTER (
        WHERE source_lon IS NULL OR source_lat IS NULL
    ) AS null_source_coordinates,
    COUNT(*) FILTER (
        WHERE target_lon IS NULL OR target_lat IS NULL
    ) AS null_target_coordinates,
    COUNT(*) FILTER (
        WHERE length_m IS NULL OR length_m <= 0
    ) AS invalid_length,
    COUNT(*) FILTER (
        WHERE routing_cost IS NULL OR routing_cost <= 0
    ) AS invalid_routing_cost
FROM v_m3_segments;

-- 5. Kontrola powtórzonych identyfikatorów odcinków
SELECT edge_key, COUNT(*) AS occurrences
FROM v_m3_segments
GROUP BY edge_key
HAVING COUNT(*) > 1
ORDER BY occurrences DESC, edge_key;

-- 6. Kontrola istnienia węzłów końcowych w tabeli nodes
SELECT
    COUNT(*) FILTER (WHERE source_node.id IS NULL) AS missing_source_nodes,
    COUNT(*) FILTER (WHERE target_node.id IS NULL) AS missing_target_nodes
FROM v_m3_segments s
LEFT JOIN nodes source_node ON source_node.id = s.source_id
LEFT JOIN nodes target_node ON target_node.id = s.target_id;

-- 7. Podgląd przykładowych odcinków
SELECT
    edge_key,
    way_id,
    source_id,
    target_id,
    ROUND(length_m::numeric, 2) AS length_m,
    lit_status,
    ROUND(routing_cost::numeric, 2) AS routing_cost
FROM v_m3_segments
ORDER BY edge_key
LIMIT 10;