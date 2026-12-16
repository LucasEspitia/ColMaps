-- Applied only after smoke checks and Playwright. Keep fixture.sql's three
-- interaction POIs intact and add 96 synthetic points across eight city clusters.
BEGIN;

WITH centers (id, longitude, latitude) AS (
    VALUES (1, -74.08, 4.71), (2, -75.57, 6.25), (3, -76.53, 3.45),
           (4, -74.80, 10.98), (5, -75.48, 10.40), (6, -73.12, 7.12),
           (7, -75.70, 4.81), (8, -77.28, 1.21)
), points AS (
    SELECT 910000 + id * 100 + n AS osm_id,
           (ARRAY['museums_culture', 'food_drink', 'parks_recreation', 'accommodation'])[1 + n % 4] AS category,
           (ARRAY['museum', 'cafe', 'park', 'hotel'])[1 + n % 4] AS subcategory,
           ST_SetSRID(ST_MakePoint(longitude + (n % 4 - 1.5) * 0.025,
                                  latitude + (n / 4 - 1) * 0.025), 4326) AS geometry
    FROM centers CROSS JOIN generate_series(0, 11) AS offsets(n)
), tags AS (
    INSERT INTO public.osm_features (osm_type, osm_id, tags)
    SELECT 'N', osm_id, jsonb_build_object('name', 'RQ3 audit POI ' || osm_id,
                                          'description', 'Synthetic ' || subcategory)
    FROM points
    ON CONFLICT (osm_type, osm_id) DO NOTHING
)
INSERT INTO public.pois
    (osm_type, osm_id, name, primary_category, categories, subcategory, marker_geom)
SELECT 'N', osm_id, 'RQ3 audit POI ' || osm_id, category, ARRAY[category], subcategory, geometry
FROM points
ON CONFLICT (osm_type, osm_id) DO NOTHING;

COMMIT;
