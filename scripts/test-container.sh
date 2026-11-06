#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
service=api
source_dir=/app
suite=(tests/unit tests/api --ignore=tests/unit/services/test_pdf_parser.py --ignore=tests/unit/services/test_metadata_fetcher.py)
if [[ ${1:-} == --ingestion ]]; then
  shift
  service=airflow
  source_dir=/opt/airflow
  suite=(tests/unit/services/test_pdf_parser.py tests/unit/services/test_metadata_fetcher.py)
fi
container="$(docker compose ps -q "$service")"
[[ -n "$container" ]] || { echo "Start $service first." >&2; exit 1; }
workdir=/tmp/arxiv-validation
docker exec "$container" mkdir -p "$workdir/evals"
docker cp tests "$container:$workdir/"
docker cp pyproject.toml "$container:$workdir/"
docker cp .env.test "$container:$workdir/"
while IFS= read -r file; do docker cp "$file" "$container:$workdir/evals/"; done < <(find evals -maxdepth 1 -type f)
# A small temporary test toolset; leaves the application's installed dependencies unchanged.
if ! docker exec "$container" test -f /tmp/arxiv-test-tools/pytest/__init__.py; then
  docker exec "$container" uv pip install --target /tmp/arxiv-test-tools pytest pytest-asyncio pytest-dotenv asgi-lifespan
fi
docker exec -w "$workdir" -e PYTHONPATH="/tmp/arxiv-test-tools:$workdir:$source_dir" \
  -e PYTEST_DISABLE_PLUGIN_AUTOLOAD=1 "$container" python -m pytest \
  -p pytest_asyncio.plugin -p pytest_dotenv.plugin "${suite[@]}" "$@"
