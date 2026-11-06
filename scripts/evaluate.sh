#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
command="${1:-}"
case "$command" in snapshot|run|review|quality|report|benchmark|matrix|smoke) shift ;; *) echo 'Usage: ./scripts/evaluate.sh snapshot|run|review|quality|report|benchmark|matrix|smoke [arguments]' >&2; exit 2 ;; esac
container="$(docker compose ps -q api)"
[[ -n "$container" ]] || { echo 'Start the API with ./scripts/start.sh first.' >&2; exit 1; }
workdir=/tmp/arxiv-evaluation
docker exec "$container" mkdir -p "$workdir/evals/local"
while IFS= read -r file; do
  docker cp "$file" "$container:$workdir/evals/"
done < <(find evals -maxdepth 1 -type f)
if [[ -d evals/local/corpus ]]; then
  docker cp evals/local/corpus "$container:$workdir/evals/local/"
fi
eval_index=""
if [[ -f evals/local/corpus/manifest.json ]]; then
  eval_index="$(python3 -c 'import json; print("rag-eval-"+json.load(open("evals/local/corpus/manifest.json"))["version"][:16])')"
fi
status=0
docker exec -w "$workdir" -e PYTHONPATH="$workdir:/app" \
  -e EVAL_GIT_COMMIT="$(git rev-parse HEAD)" -e EVAL_INDEX="$eval_index" \
  "$container" python -m "evals.$command" "$@" || status=$?
if docker exec "$container" test -d "$workdir/evals/runs"; then
  mkdir -p evals/runs
  docker cp "$container:$workdir/evals/runs/." evals/runs/
fi
if docker exec "$container" test -d "$workdir/evals/local/corpus"; then
  mkdir -p evals/local/corpus
  docker cp "$container:$workdir/evals/local/corpus/." evals/local/corpus/
fi
exit "$status"
