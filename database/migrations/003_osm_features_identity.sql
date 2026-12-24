-- Run with psql in autocommit mode. The POI detail join uses both keys.
CREATE INDEX CONCURRENTLY IF NOT EXISTS osm_features_identity_idx
    ON public.osm_features USING btree (osm_type, osm_id);

-- IF NOT EXISTS also skips invalid indexes left by interrupted builds.
DO $$
BEGIN
    IF NOT EXISTS (
        SELECT 1 FROM pg_index
        JOIN pg_class c ON c.oid = indexrelid
        JOIN pg_am am ON am.oid = c.relam
        WHERE indexrelid = 'public.osm_features_identity_idx'::regclass
          AND indrelid = 'public.osm_features'::regclass
          AND indisvalid
          AND am.amname = 'btree'
          AND indnkeyatts = 2
          AND pg_get_indexdef(indexrelid, 1, false) = 'osm_type'
          AND pg_get_indexdef(indexrelid, 2, false) = 'osm_id'
          AND indpred IS NULL
    ) THEN
        RAISE EXCEPTION 'Check public.osm_features_identity_idx before retrying the migration';
    END IF;
END $$;
