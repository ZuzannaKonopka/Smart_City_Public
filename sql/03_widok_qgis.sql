-- Widok do dodania w QGIS jako warstwa punktowa.
-- Nazwa statusu jest celowo ostrożna: OSM może nie zawierać wszystkich latarni.
CREATE OR REPLACE VIEW public.v_crossings_lighting_50m AS
SELECT
    c.id,
    c.geom,
    CASE
      WHEN EXISTS (
        SELECT 1
        FROM nodes l
        WHERE l.tags->'highway' = 'street_lamp'
          AND ST_DWithin(c.geom::geography, l.geom::geography, 50)
      )
      THEN 'latarnia_zmapowana_w_50m'
      ELSE 'brak_zmapowanej_latarni_w_50m'
    END AS status_oswietlenia
FROM nodes c
WHERE c.tags->'highway' = 'crossing'
  AND c.geom && ST_MakeEnvelope(19.897, 50.062, 19.927, 50.073, 4326);
