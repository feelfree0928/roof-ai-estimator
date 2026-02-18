#!/usr/bin/env bash
# Run RoofScope API without Docker.
# Execute from project root: ./run.sh

set -e
cd "$(dirname "$0")"
export PYTHONPATH="$PWD"

if [ -f .env ]; then
  set -a
  source .env
  set +a
fi

echo "Starting RoofScope at http://localhost:8000"
exec uvicorn backend.main:app --host 0.0.0.0 --port 8000
