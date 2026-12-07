#!/usr/bin/env bash
set -euo pipefail

backend_dir="$(cd "$(dirname "$0")" && pwd)"
env_file="$backend_dir/.env.local"

if [[ ! -f "$env_file" ]]; then
  echo "Missing $env_file. Copy .env.example to .env.local and add your API key." >&2
  exit 1
fi

cd "$backend_dir"
export APP_ENV=local
exec "$backend_dir/.venv/bin/uvicorn" app.main:app --reload --env-file "$env_file"
