#!/bin/bash
set -euo pipefail
# PostgreSQL metadata + LocalExecutor: scheduler and task processes stay visible.
airflow db migrate
airflow users create --username admin --firstname Admin --lastname User --role Admin \
    --email admin@example.com --password "${AIRFLOW_ADMIN_PASSWORD:-admin}" || true
airflow webserver --port 8080 &
web_pid=$!
airflow scheduler &
scheduler_pid=$!
trap 'kill "$web_pid" "$scheduler_pid" 2>/dev/null || true; wait || true' TERM INT EXIT
wait -n "$web_pid" "$scheduler_pid"
