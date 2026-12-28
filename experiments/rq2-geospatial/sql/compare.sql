BEGIN;
CREATE EXTENSION IF NOT EXISTS dblink;
WITH raw AS (
    SELECT p.osm_type, p.osm_id, p.name, p.primary_category, p.categories,
           p.subcategory, ST_AsEWKB(p.marker_geom) AS marker,
           f.tags, ST_AsEWKB(f.geom) AS source_geom,
           (p.marker_geom IS NULL OR ST_IsEmpty(p.marker_geom)
            OR f.geom IS NULL OR ST_IsEmpty(f.geom)) AS invalid_geometry
    FROM public.pois p
    LEFT JOIN public.osm_features f USING (osm_type, osm_id)
), filtered AS (
    SELECT * FROM dblink('dbname=colmaps_rq2_filtered user=rq2', $remote$
        SELECT p.osm_type, p.osm_id, p.name, p.primary_category, p.categories,
               p.subcategory, ST_AsEWKB(p.marker_geom), f.tags, ST_AsEWKB(f.geom),
               (p.marker_geom IS NULL OR ST_IsEmpty(p.marker_geom)
                OR f.geom IS NULL OR ST_IsEmpty(f.geom))
        FROM public.pois p
        LEFT JOIN public.osm_features f USING (osm_type, osm_id)
    $remote$) AS f(osm_type char(1), osm_id bigint, name text,
                   primary_category text, categories text[], subcategory text,
                   marker bytea, tags jsonb, source_geom bytea, invalid_geometry boolean)
), differences AS (
    SELECT coalesce(r.osm_type, f.osm_type) AS osm_type,
           coalesce(r.osm_id, f.osm_id) AS osm_id,
           f.osm_id IS NULL AS raw_only,
           r.osm_id IS NULL AS filtered_only,
           r.invalid_geometry AS raw_invalid,
           f.invalid_geometry AS filtered_invalid,
           r.name IS DISTINCT FROM f.name AS name_changed,
           (r.primary_category, r.categories, r.subcategory)
               IS DISTINCT FROM (f.primary_category, f.categories, f.subcategory) AS categories_changed,
           r.tags IS DISTINCT FROM f.tags AS tags_changed,
           r.marker IS DISTINCT FROM f.marker AS marker_changed,
           r.source_geom IS DISTINCT FROM f.source_geom AS source_geometry_changed
    FROM raw r FULL JOIN filtered f USING (osm_type, osm_id)
)
SELECT jsonb_build_object(
    'raw_invalid', count(*) FILTER (WHERE raw_invalid),
    'filtered_invalid', count(*) FILTER (WHERE filtered_invalid),
    'matched_ids', count(*) FILTER (WHERE NOT raw_only AND NOT filtered_only),
    'raw_only', count(*) FILTER (WHERE raw_only),
    'filtered_only', count(*) FILTER (WHERE filtered_only),
    'name_changed', count(*) FILTER (WHERE NOT raw_only AND NOT filtered_only AND name_changed),
    'categories_changed', count(*) FILTER (WHERE NOT raw_only AND NOT filtered_only AND categories_changed),
    'tags_changed', count(*) FILTER (WHERE NOT raw_only AND NOT filtered_only AND tags_changed),
    'marker_changed', count(*) FILTER (WHERE NOT raw_only AND NOT filtered_only AND marker_changed),
    'source_geometry_changed', count(*) FILTER (WHERE NOT raw_only AND NOT filtered_only AND source_geometry_changed),
    'difference_examples', coalesce((
        SELECT jsonb_agg(to_jsonb(sample) ORDER BY sample.osm_type, sample.osm_id)
        FROM (
            SELECT * FROM differences
            WHERE raw_only OR filtered_only OR raw_invalid OR filtered_invalid OR name_changed OR categories_changed
                OR tags_changed OR marker_changed OR source_geometry_changed
            ORDER BY osm_type, osm_id
            LIMIT 25
        ) AS sample
    ), '[]'::jsonb)
)
FROM differences;
ROLLBACK;
