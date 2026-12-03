-- MILESTONE 2: Porównanie kompletności oświetlenia dróg (OSM lit + GESUT).

-- 1. Rozkład oświetlenia dla wszystkich dróg (highway=*) w obszarze projektu (bbox)
WITH drogi_bbox AS (
    SELECT
        id,
        tags->'highway' AS highway,
        tags->'lit' AS lit,
        ST_Transform(linestring, 2180) AS geom_2180
    FROM ways
    WHERE tags ? 'highway'
      AND linestring && ST_MakeEnvelope(19.897, 50.062, 19.927, 50.073, 4326)
),
klasyfikacja AS (
    SELECT
        d.id,
        d.highway,
        d.lit,
        EXISTS (
            SELECT 1
            FROM gesut_latarnie g
            WHERE ST_DWithin(d.geom_2180, g.geom, 15.0)
        ) AS ma_latarnie_gesut
    FROM drogi_bbox d
)
SELECT
    CASE
        WHEN lit = 'yes' THEN '1. lit=yes (OSM)'
        WHEN lit IS NULL AND ma_latarnie_gesut THEN '2. brak lit w OSM - punkt GESUT w poblizu (<=15m)'
        WHEN lit = 'no' AND ma_latarnie_gesut THEN '3. lit=no w OSM, ale jest latarnia GESUT (<=15m)'
        WHEN lit = 'no' THEN '4. lit=no (brak latarni)'
        ELSE '5. brak informacji (ani lit, ani GESUT)'
    END AS status_oswietlenia,
    COUNT(*) AS liczba,
    ROUND(100.0 * COUNT(*) / SUM(COUNT(*)) OVER (), 1) AS procent
FROM klasyfikacja
GROUP BY 1
ORDER BY 1;

-- 2. Porównanie kompletności: ścieżki piesze vs jezdnie (tylko OSM vs OSM + GESUT)
WITH drogi_bbox AS (
    SELECT
        id,
        CASE
            WHEN tags->'highway' IN ('footway', 'path', 'pedestrian', 'steps',
                                     'living_street', 'crossing')
            THEN 'piesze'
            ELSE 'jezdnie_i_inne'
        END AS rodzaj_drogi,
        tags ? 'lit' AS ma_tag_lit,
        EXISTS (
            SELECT 1
            FROM gesut_latarnie g
            WHERE ST_DWithin(ST_Transform(linestring, 2180), g.geom, 15.0)
        ) AS ma_latarnie_gesut
    FROM ways
    WHERE tags ? 'highway'
      AND linestring && ST_MakeEnvelope(19.897, 50.062, 19.927, 50.073, 4326)
)
SELECT
    rodzaj_drogi,
    COUNT(*) AS wszystkie,
    COUNT(*) FILTER (WHERE ma_tag_lit) AS znane_tylko_osm,
    ROUND(100.0 * COUNT(*) FILTER (WHERE ma_tag_lit) / COUNT(*), 1) AS procent_tylko_osm,
    COUNT(*) FILTER (WHERE ma_tag_lit OR ma_latarnie_gesut) AS znane_osm_plus_gesut,
    ROUND(100.0 * COUNT(*) FILTER (WHERE ma_tag_lit OR ma_latarnie_gesut) / COUNT(*), 1) AS procent_osm_plus_gesut
FROM drogi_bbox
GROUP BY 1
ORDER BY 1;
