#!/bin/sh
set -eu

cd "$(dirname "$0")"
umask 077
state="$(pwd)/.certbot-state"
mkdir -p "$state"
exec 9>"$state/lock"
flock 9

# The hook runs only after Certbot successfully renews a certificate.
renew_status=0
docker compose run --rm -T --volume "$state:/run/colmaps-renewal" certbot \
  renew --quiet --non-interactive \
  --deploy-hook 'touch /run/colmaps-renewal/reload-pending' || renew_status=$?

# Keep the marker if Nginx fails so the next run can retry the pending reload.
if [ -f "$state/reload-pending" ]; then
  docker compose exec -T proxy nginx -t
  docker compose exec -T proxy nginx -s reload
  rm -f "$state/reload-pending"
fi

exit "$renew_status"
