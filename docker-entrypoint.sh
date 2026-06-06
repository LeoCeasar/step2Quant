#!/usr/bin/env sh
# Apply DB migrations (retry while Postgres warms up), then start the web console.
set -e

echo "[entrypoint] applying database migrations (alembic upgrade head)..."
n=0
until alembic upgrade head; do
  n=$((n + 1))
  if [ "$n" -ge 10 ]; then
    echo "[entrypoint] migrations failed after $n attempts, giving up" >&2
    exit 1
  fi
  echo "[entrypoint] database not ready, retrying in 3s ($n/10)..."
  sleep 3
done

echo "[entrypoint] starting web console on ${STEP2QUANT_WEB_HOST:-0.0.0.0}:${STEP2QUANT_WEB_PORT:-8000}"
exec python -m step2quant.web
