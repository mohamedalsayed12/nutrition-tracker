#!/usr/bin/env bash
# Vercel build step: compile the React app into frontend/dist (served by
# routers/spa.py) and, on production deploys only, apply database migrations.
set -euo pipefail

npm ci --prefix frontend
VITE_API_URL='' npm run build --prefix frontend
# Keep node_modules out of the Python function bundle.
rm -rf frontend/node_modules

if [ "${VERCEL_ENV:-}" = "production" ]; then
  python -m flask --app main db upgrade
else
  echo "Skipping migrations on a ${VERCEL_ENV:-local} build."
  # Still check that the migration tooling loads, so a broken setup fails in preview.
  python -m flask --app main db --help > /dev/null
fi
