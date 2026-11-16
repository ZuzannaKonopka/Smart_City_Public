CREATE OR REPLACE VIEW v_m3_segments AS
WITH eligible_ways AS (
    SELECT id, tags
    FROM ways
    WHERE tags ? 'highway'
      AND tags->'highway' IN (
          'footway', 'path', 'pedestrian', 'steps',
          'living_street', 'residential', 'service',
          'unclassified', 'tertiary', 'secondary',
          'primary', 'track', 'cycleway', 'bridleway'
      )
      AND COALESCE(tags->'foot', tags->'access', '')
          NOT IN ('no', 'private')
),
ordered_nodes AS (
    SELECT
        wn.way_id,
        wn.sequence_id,
        wn.node_id AS source_id,
        LEAD(wn.node_id) OVER (
            PARTITION BY wn.way_id
            ORDER BY wn.sequence_id
        ) AS target_id,
        ew.tags
    FROM way_nodes wn
    JOIN eligible_ways ew ON ew.id = wn.way_id
),
segments AS (
    SELECT
        p.way_id,
        p.sequence_id,
        p.source_id,
        p.target_id,
        p.tags,
        a.geom AS source_geom,
        b.geom AS target_geom,
        ST_Transform(
            ST_MakeLine(a.geom, b.geom),
            2180
        ) AS geom_2180
    FROM ordered_nodes p
    JOIN nodes a ON a.id = p.source_id
    JOIN nodes b ON b.id = p.target_id
    WHERE p.target_id IS NOT NULL
),
classified AS (
    SELECT
        s.*,
        ST_Length(s.geom_2180) AS length_m,
        s.tags->'lit' AS lit_osm,
        EXISTS (
            SELECT 1
            FROM gesut_latarnie g
            WHERE ST_DWithin(s.geom_2180, g.geom, 15.0)
        ) AS gesut_nearby
    FROM segments s
)
SELECT
    way_id,
    sequence_id,
    way_id::text || ':' || sequence_id::text AS edge_key,
    source_id,
    target_id,
    ST_X(source_geom) AS source_lon,
    ST_Y(source_geom) AS source_lat,
    ST_X(target_geom) AS target_lon,
    ST_Y(target_geom) AS target_lat,
    length_m,
    CASE
        WHEN lit_osm = 'yes'
            THEN 'lit_yes_osm'
        WHEN lit_osm = 'no' AND gesut_nearby
            THEN 'conflict_osm_no_gesut'
        WHEN lit_osm = 'no'
            THEN 'lit_no_osm'
        WHEN gesut_nearby
            THEN 'gesut_nearby'
        ELSE 'unknown'
    END AS lit_status,
    CASE
        WHEN lit_osm = 'yes' OR
             (lit_osm IS NULL AND gesut_nearby)
            THEN length_m
        WHEN lit_osm = 'no' AND NOT gesut_nearby
            THEN length_m * 3.0
        ELSE length_m * 1.5
    END AS routing_cost
FROM classified
WHERE length_m > 0;