#!/bin/sh
set -eu

if [ "${DEMO_MODE:-false}" = "true" ]; then
    if [ "${POSTGRES_DB:-}" != "legal_client_tracker_demo" ] || \
       [ "${APP_POSTGRES_USER:-}" != "legal_client_tracker_demo" ] || \
       [ "${POSTGRES_USER:-}" = "$APP_POSTGRES_USER" ] || \
       [ "${POSTGRES_PASSWORD:-}" = "$APP_POSTGRES_PASSWORD" ]; then
        echo 'Dedicated demo database, app role and distinct bootstrap credentials are required' >&2
        exit 1
    fi
    psql --username "$POSTGRES_USER" --dbname "$POSTGRES_DB" --set ON_ERROR_STOP=1 \
        --set app_password="$APP_POSTGRES_PASSWORD" <<'SQL'
CREATE ROLE legal_client_tracker_demo LOGIN PASSWORD :'app_password' NOSUPERUSER NOCREATEDB NOCREATEROLE;
ALTER DATABASE legal_client_tracker_demo OWNER TO legal_client_tracker_demo;
SQL
fi
