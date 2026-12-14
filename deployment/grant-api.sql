-- Reapply after setup jobs that may create or replace these tables.
DO $grant_api$
DECLARE
  relation text;
BEGIN
  FOREACH relation IN ARRAY ARRAY['pois', 'osm_features', 'quality_runs', 'quality_results']
  LOOP
    IF to_regclass(format('public.%I', relation)) IS NOT NULL THEN
      EXECUTE format('GRANT SELECT ON TABLE public.%I TO colmaps_app', relation);
    END IF;
  END LOOP;
END
$grant_api$;
