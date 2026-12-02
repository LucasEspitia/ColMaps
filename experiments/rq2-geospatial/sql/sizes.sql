SELECT jsonb_agg(to_jsonb(s) ORDER BY s.table_name)
FROM (
    SELECT 'osm_features' AS table_name, count(*) AS row_count,
           count(*) FILTER (WHERE geom IS NULL) AS null_geometry_rows FROM public.osm_features
    UNION ALL
    SELECT 'pois', count(*), count(*) FILTER (WHERE marker_geom IS NULL) FROM public.pois
) AS counts
CROSS JOIN LATERAL (
    SELECT counts.*,
           pg_table_size(rel) AS table_bytes,
           pg_indexes_size(rel) AS index_bytes,
           pg_total_relation_size(rel) AS total_bytes,
           (SELECT jsonb_object_agg(indexrelid::regclass::text, pg_relation_size(indexrelid))
            FROM pg_index WHERE indrelid = rel) AS indexes
    FROM (SELECT ('public.' || table_name)::regclass AS rel) AS relation
) AS s;

