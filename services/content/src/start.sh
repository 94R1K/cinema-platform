#!/bin/sh

set -eu

echo "Applying database migrations..."
# alembic upgrade head

echo "Starting Content API..."
exec "$@"
