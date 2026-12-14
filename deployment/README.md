# ColMaps deployment

Nginx routes `/api` and `/api/*` to NestJS with paths and query strings intact, and sends other application requests to Angular SSR. Only Nginx publishes ports. PostGIS keeps data in the deployment project's own named
volume and is reachable by the API and setup jobs on an internal Docker network.

## Start a fresh installation

From this directory, copy `.env.example` to `.env` and set independent random
passwords for PostgreSQL, the API, and the maintenance role. Keep this file private
(`chmod 600 .env` on Linux). Use filesystem and Docker access controls on the
host.

`colmaps_app` can connect to the ColMaps database and read `pois`,
`osm_features`, and the two tables used by the public quality endpoints.
`colmaps_maintenance` owns the database and application tables. The migration
and import jobs use this role and reapply the explicit API read grants when
they finish. For a new API table, review and update `grant-api.sql` with the
migration that introduces it. PostgreSQL initializes the roles on a fresh volume.

Point `FILTERED_PBF` at an existing filtered PBF. The default uses
`../data-pipeline/processed/colombia-colmaps.osm.pbf`. The import job reuses the
repository's Lua configuration, validation rules, POI migrations, and builder.
It does not fetch or filter the raw dataset.

```sh
docker compose build api frontend import-pois
docker compose up -d --wait db
docker compose run --rm migrate
docker compose run --rm import-pois
docker compose up -d --wait
```

The two explicit setup jobs must succeed before serving the application. For
local HTTP, open `http://localhost:8080`. For an update, rebuild `api frontend`,
back up PostGIS, run `migrate` with the new API image, then run `up -d --wait`.
On a stack previously running Caddy, apply the proxy and network change with
`docker compose up -d --wait --force-recreate api frontend proxy` after the build.
Run `import-pois` again only when deliberately rebuilding POIs from a prepared
dataset. The existing importer skips a populated source table and the builder
refreshes the POI table from it. Dataset replacement should use a fresh,
separately validated deployment volume.

```sh
docker compose ps
docker compose logs --tail 100 proxy frontend api
docker compose stop
```

Stopping preserves the volumes. Nginx access logs record request status codes;
application and database logs go to Docker with rotation.

## Upgrade an existing deployment volume

Back up the deployment database. Add a randomly generated
`COLMAPS_MAINTENANCE_PASSWORD` to the private `.env` and retain the existing
passwords. Plan for the short database restart when Compose picks up the new
environment and bind mount.

```sh
docker compose up -d --wait db
docker compose exec -T db sh /docker-entrypoint-initdb.d/20-colmaps-role.sh
docker compose up -d --wait
```

The provisioning command runs in one transaction and is safe to rerun. It
transfers ownership in place and restricts public database access in this
dedicated deployment cluster. The volume and its POI data stay in place.

## VPS and HTTPS

Use a Linux VPS with Docker Engine and Compose. Point the domain's DNS at the
VPS (an A record for the IPv4 bindings below), allow inbound TCP 80 and 443, and set these values in the private `.env`:

```dotenv
DOMAIN=colmaps.example.org
PROXY_MODE=http
SSR_ALLOWED_HOSTS=colmaps.example.org,localhost
HTTP_BIND=0.0.0.0:80
HTTPS_BIND=0.0.0.0:443
```

Start Nginx in HTTP mode. Run Certbot with the same domain as `DOMAIN` and a
valid contact email. Switch `PROXY_MODE` to `tls` after issuance and recreate the
proxy. Port 80 then redirects to HTTPS and still serves ACME challenges.

```sh
docker compose up -d --wait
docker compose run --rm certbot certonly --webroot -w /var/www/acme --cert-name colmaps.example.org -d colmaps.example.org --email admin@example.org --agree-tos
# Set PROXY_MODE=tls in .env before continuing.
docker compose up -d --wait proxy
docker compose run --rm certbot renew --dry-run
```

Replace the old renewal entry with this one in the deployment operator's
crontab, adjusting the path. The Linux host needs Docker Compose access and
`flock` from util-linux. You can also run `sh ./renew-certificates.sh` manually.
Certbot's deploy hook records a successful renewal in `.certbot-state/`.
The host script validates the Nginx configuration and reloads Nginx only when
that marker exists. A failed reload leaves the marker for the next run.
Certbot receives only the state directory, certificate and ACME mounts.
[Certbot renewal documentation](https://eff-certbot.readthedocs.io/en/stable/using.html#renewing-certificates)

```cron
15 3,15 * * * /bin/sh /opt/ColMaps/deployment/renew-certificates.sh
```

Verify the public certificate, HTTP redirect, POI endpoint, and client IPs from
outside the VPS. Nginx uses the network peer address and overwrites forwarding
headers. It permits five API requests per second per IP with a burst of 20 and
returns HTTP 429 above that threshold. Clients sharing a public IP share the
limit. The map keeps the last loaded POIs, warns that they may be out of date,
and offers a manual retry when a viewport request receives HTTP 429. NestJS
retains its existing per-handler limit. This configuration
assumes clients connect directly to Nginx. An upstream CDN or load balancer
would require explicit configuration of trusted proxy addresses.
[Nginx rate limiting](https://nginx.org/en/docs/http/ngx_http_limit_req_module.html)

For future CI, use a unique Compose project, loopback ports and a known
filtered PBF fixture.

## Local verification

- Chrome exercised rapid map pans, zooms and category changes without
  HTTP 429 responses. A separate shared-IP burst triggered the limit.
  The map displayed the warning, and manual retry refreshed the viewport
  and cleared the warning.
- The renewal script was tested locally for skipped and successful
  renewals, and for retrying a failed reload. Public issuance and a real
  renewal-triggered reload still need a domain and VPS.

- Nginx 1.30.1 served SSR HTML for `/`, `/map` and `/about` with
  `Cache-Control: private, no-store`.
- NestJS received `/api` and returned its JSON 404. Health and the Bogotá
  viewport returned HTTP 200. That viewport returned 200 POIs, and an invalid
  bounding box returned HTTP 400.
- The existing database retained 209,195 OSM features and 187,787 POIs in
  PostGIS 3.6.4.
- Nginx logged the peer IP and accepted 21 of 40 concurrent health requests.
  It returned HTTP 429 for the other 19, despite the varying client-supplied
  forwarding headers.
- Certbot 5.5.0 ran locally and the TLS template passed `nginx -t` with a
  disposable self-signed certificate. Public DNS, issuance and renewal still
  require verification on the VPS.
