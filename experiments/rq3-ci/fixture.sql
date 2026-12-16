-- Synthetic OSM identities and metadata for a fresh RQ3 database.
BEGIN;

-- The detail query joins on OSM identity and reads only the original tags.
CREATE TABLE public.osm_features (
    osm_type char(1) NOT NULL,
    osm_id bigint NOT NULL,
    tags jsonb NOT NULL,
    PRIMARY KEY (osm_type, osm_id)
);

INSERT INTO public.osm_features (osm_type, osm_id, tags) VALUES
    ('N', 900001, '{"tourism":"museum","description":"Synthetic RQ3 museum","addr:full":"Fixture Avenue 1, Bogota","wheelchair":"yes"}'),
    ('N', 900002, '{"amenity":"cafe","opening_hours":"09:00-17:00"}'),
    ('N', 900003, '{"tourism":"museum","description":"Synthetic museum outside the test viewport"}');

INSERT INTO public.pois
    (osm_type, osm_id, name, primary_category, categories, subcategory, marker_geom)
VALUES
    ('N', 900001, 'RQ3 Museum', 'museums_culture', ARRAY['museums_culture'], 'museum',
        ST_SetSRID(ST_MakePoint(-74.08, 4.65), 4326)),
    ('N', 900002, 'RQ3 Cafe', 'food_drink', ARRAY['food_drink'], 'cafe',
        ST_SetSRID(ST_MakePoint(-74.09, 4.66), 4326)),
    ('N', 900003, 'RQ3 Outside Museum', 'museums_culture', ARRAY['museums_culture'], 'museum',
        ST_SetSRID(ST_MakePoint(-75.57, 6.25), 4326));

COMMIT;
