-- Kontrola środowiska, rozszerzeń, schematu, geometrii i indeksów.
SELECT version();
SELECT extname, extversion
FROM pg_extension
WHERE extname IN ('postgis', 'hstore')
ORDER BY extname;

SELECT version AS osmosis_schema_version FROM schema_info;

SELECT f_table_name, f_geometry_column, type, srid
FROM geometry_columns
WHERE f_table_name IN ('nodes', 'ways')
ORDER BY f_table_name, f_geometry_column;

SELECT tablename, indexname, indexdef
FROM pg_indexes
WHERE tablename IN ('nodes', 'ways')
  AND indexdef ILIKE '%gist%'
ORDER BY tablename, indexname;
