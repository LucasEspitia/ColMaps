#!/bin/sh
set -eu
: "${COLMAPS_DB_PASSWORD:?Set COLMAPS_DB_PASSWORD}"
: "${COLMAPS_MAINTENANCE_PASSWORD:?Set COLMAPS_MAINTENANCE_PASSWORD}"

psql -X -v ON_ERROR_STOP=1 --username "$POSTGRES_USER" --dbname "$POSTGRES_DB" <<'SQL'
\getenv app_password COLMAPS_DB_PASSWORD
\getenv maintenance_password COLMAPS_MAINTENANCE_PASSWORD
\getenv database POSTGRES_DB

BEGIN;

SELECT 'CREATE ROLE colmaps_app'
WHERE NOT EXISTS (SELECT FROM pg_roles WHERE rolname = 'colmaps_app')
\gexec
SELECT 'CREATE ROLE colmaps_maintenance'
WHERE NOT EXISTS (SELECT FROM pg_roles WHERE rolname = 'colmaps_maintenance')
\gexec

ALTER ROLE colmaps_app LOGIN NOSUPERUSER NOCREATEDB NOCREATEROLE
  NOINHERIT NOREPLICATION NOBYPASSRLS PASSWORD :'app_password';
ALTER ROLE colmaps_maintenance LOGIN NOSUPERUSER NOCREATEDB NOCREATEROLE
  NOINHERIT NOREPLICATION NOBYPASSRLS PASSWORD :'maintenance_password';

-- REASSIGN OWNED also changes shared (cluster-wide) objects.
DO $$
BEGIN
  IF EXISTS (SELECT FROM pg_database
             WHERE datdba = 'colmaps_app'::regrole AND datname <> current_database())
     OR EXISTS (SELECT FROM pg_tablespace WHERE spcowner = 'colmaps_app'::regrole)
     OR EXISTS (SELECT FROM pg_auth_members WHERE member = 'colmaps_app'::regrole) THEN
    RAISE EXCEPTION 'Unexpected ownership or role memberships for colmaps_app';
  END IF;
END
$$;

REASSIGN OWNED BY colmaps_app TO colmaps_maintenance;
ALTER DATABASE :"database" OWNER TO colmaps_maintenance;
REVOKE ALL ON DATABASE :"database" FROM PUBLIC, colmaps_app;
GRANT CONNECT ON DATABASE :"database" TO colmaps_app;

-- The deployment uses a dedicated cluster. PUBLIC grants apply to every login.
SELECT format('REVOKE CONNECT ON DATABASE %I FROM PUBLIC, colmaps_app', datname)
FROM pg_database
WHERE datallowconn AND datname <> current_database()
\gexec

REVOKE CREATE ON SCHEMA public FROM PUBLIC;
REVOKE ALL ON SCHEMA public FROM colmaps_app;
GRANT USAGE ON SCHEMA public TO colmaps_app;
SELECT format('REVOKE ALL ON SCHEMA %I FROM PUBLIC, colmaps_app', nspname)
FROM pg_namespace
WHERE nspname IN ('tiger', 'tiger_data', 'topology')
\gexec

REVOKE ALL ON ALL TABLES IN SCHEMA public FROM colmaps_app;
REVOKE ALL ON ALL SEQUENCES IN SCHEMA public FROM colmaps_app;
\i /etc/colmaps/grant-api.sql

COMMIT;
SQL
