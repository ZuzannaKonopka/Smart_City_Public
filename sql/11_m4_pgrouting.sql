-- M4: konfiguracja pgRouting i widok krawędzi.
-- Wymaga dostępnego rozszerzenia pgRouting w serwerze PostgreSQL.
CREATE EXTENSION IF NOT EXISTS pgrouting;

-- Stabilne ID krawędzi wyznaczane deterministycznie na podstawie edge_key.
-- Koszty są wagami eksperymentalnymi, nie czasem przejścia.
CREATE OR REPLACE VIEW v_m4_pgr_edges AS
SELECT
    ROW_NUMBER() OVER (ORDER BY s.edge_key)::bigint AS id,
    s.source_id::bigint AS source,
    s.target_id::bigint AS target,
    s.edge_key,
    s.way_id,
    s.sequence_id,
    s.length_m,
    s.routing_cost,
    t.routing_cost_test,
    s.lit_status,
    s.source_lon,
    s.source_lat,
    s.target_lon,
    s.target_lat
FROM v_m3_segments s
JOIN v_m3_segments_test t USING (edge_key)
WHERE s.source_id IS NOT NULL
  AND s.target_id IS NOT NULL
  AND s.source_id <> s.target_id
  AND s.length_m > 0
  AND s.routing_cost > 0
  AND t.routing_cost_test > 0;

-- Kontrola rozszerzenia i danych wejściowych.
SELECT pgr_version() AS pgrouting_version;
SELECT
    COUNT(*) AS edge_count,
    COUNT(DISTINCT id) AS unique_edge_ids,
    COUNT(*) FILTER (WHERE source IS NULL OR target IS NULL) AS null_endpoints,
    COUNT(*) FILTER (
        WHERE length_m <= 0 OR routing_cost <= 0 OR routing_cost_test <= 0
    ) AS invalid_costs
FROM v_m4_pgr_edges;
