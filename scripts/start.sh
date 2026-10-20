#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
python3 scripts/init_env.py
docker compose config --quiet
# Sequential builds limit temporary disk usage; all services start together afterward.
docker compose build api
docker compose build airflow
docker compose create --no-recreate
network_status="$(./scripts/repair_network.sh)"
printf '%s\n' "$network_status"
docker compose up -d --no-build
# Auto-started containers may have failed database connections before the
# Codespace bridge was repaired. Restart them after the network is usable.
if [[ "$network_status" == *"forwarding restored"* ]]; then
  docker compose restart api airflow opensearch-dashboards langfuse-web langfuse-worker gradio telegram
fi
printf '\nService status:\n'
docker compose ps
printf '\nAvailable storage:\n'
df -h .
