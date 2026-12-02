-- M3: definicja trzeciego wariantu kosztu używanego przez Memgraph.
-- Uruchomić po sql/08_m3_siec_piesza.sql.
CREATE OR REPLACE VIEW v_m3_segments_test AS
SELECT
    s.*,
    CASE
        WHEN s.lit_status IN ('lit_yes_osm', 'gesut_nearby')
            THEN s.length_m
        WHEN s.lit_status = 'unknown'
            THEN s.length_m * 5.0
        WHEN s.lit_status = 'conflict_osm_no_gesut'
            THEN s.length_m * 7.0
        WHEN s.lit_status = 'lit_no_osm'
            THEN s.length_m * 10.0
        ELSE s.length_m
    END AS routing_cost_test
FROM v_m3_segments s;

-- Kontrola zgodności: liczba wierszy i brak niepoprawnych kosztów.
SELECT
    (SELECT COUNT(*) FROM v_m3_segments) AS base_segments,
    (SELECT COUNT(*) FROM v_m3_segments_test) AS test_segments,
    (SELECT COUNT(*) FROM v_m3_segments_test
      WHERE routing_cost_test IS NULL OR routing_cost_test <= 0) AS invalid_test_costs;
