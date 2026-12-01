#!/usr/bin/env bash

set -Eeuo pipefail

READY_FILE=/tmp/postgres-provisioned

# Remove the marker on every container start. Healthcheck stays failing
# until PostgreSQL and all service databases/roles are ready.
rm -f "$READY_FILE"

# Run the official PostgreSQL entrypoint in the background. It performs
# the standard PostgreSQL initialization and starts the server.
/usr/local/bin/docker-entrypoint.sh "$@" &

postgres_pid=$!

# Stop PostgreSQL when this wrapper exits.
stop_postgres() {
    if [[ -n "${postgres_pid:-}" ]]; then
        kill -TERM "$postgres_pid" 2>/dev/null || true
        wait "$postgres_pid" 2>/dev/null || true
    fi
}

trap stop_postgres EXIT
trap 'exit 143' TERM
trap 'exit 130' INT

# Wait until PostgreSQL accepts local TCP connections.
startup_timeout="${POSTGRES_STARTUP_TIMEOUT:-120}"
ready=0

for ((attempt = 0; attempt < startup_timeout; attempt++)); do
    if pg_isready \
        --host=127.0.0.1 \
        --port="${PGPORT:-5432}" \
        --username="${POSTGRES_USER:-postgres}" \
        --dbname=postgres \
        >/dev/null 2>&1
    then
        ready=1
        break
    fi

    sleep 1
done

if [[ "$ready" -ne 1 ]]; then
    echo "PostgreSQL не стал доступен за ${startup_timeout} секунд" >&2
    exit 1
fi

# PostgreSQL bootstrap creates only service databases and login roles.
# Schemas, tables, indexes and application data belong to the services.
echo "Начинаем подготовку баз данных и пользователей..."
bash /scripts/provision.sh

# Mark PostgreSQL healthy only after database-level provisioning succeeds.
touch "$READY_FILE"
echo "Базы данных и пользователи успешно подготовлены"

# Keep the wrapper alive while PostgreSQL is running.
if wait "$postgres_pid"; then
    status=0
else
    status=$?
fi

postgres_pid=""

exit "$status"
