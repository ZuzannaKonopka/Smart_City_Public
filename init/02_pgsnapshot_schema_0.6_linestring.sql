-- Dodanie geometrii liniowej dróg oraz indeksu przestrzennego.
SELECT AddGeometryColumn('ways', 'linestring', 4326, 'GEOMETRY', 2);
CREATE INDEX idx_ways_linestring ON ways USING gist (linestring);
CLUSTER ways USING idx_ways_linestring;
