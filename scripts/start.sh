#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
if [[ $# -gt 1 || ( $# -eq 1 && "$1" != "--build" ) ]]; then
  printf 'Usage: %s [--build]\n' "$0" >&2
  exit 2
fi
python3 scripts/init_env.py
docker compose config --quiet
# Reuse existing images on restarts; rebuilding both images can exhaust a small
# Codespace disk. Pass --build after changing Dockerfiles or dependencies.
if [[ ${1:-} == "--build" ]] || ! docker image inspect arxiv-app:local >/dev/null 2>&1; then
  docker compose build api
fi
if [[ ${1:-} == "--build" ]] || ! docker image inspect arxiv-ingestion:local >/dev/null 2>&1; then
  docker compose build airflow
fi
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
