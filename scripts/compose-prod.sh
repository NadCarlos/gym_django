#!/bin/sh
set -eu

# Let Compose parse .env.prod; never source it as shell code or print its secrets.
enabled=$(docker compose --env-file .env.prod -f docker-compose-prod.yaml config --format json |
    python3 -c 'import json,sys; print(json.load(sys.stdin)["services"]["nginx"].get("environment", {}).get("CERMED_VERANO_ENABLED", "false"))')
if [ "$enabled" = "true" ]; then
    exec docker compose --env-file .env.prod -f docker-compose-prod.yaml -f docker-compose-verano.yaml "$@"
fi
exec docker compose --env-file .env.prod -f docker-compose-prod.yaml "$@"
