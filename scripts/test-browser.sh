#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
tool_dir="${BROWSER_TOOL_DIR:-/tmp/arxiv-browser}"
fixture_name="rag-browser-validation-$RANDOM"
fixture_port="${BROWSER_PORT:-7862}"
if [[ ! -f "$tool_dir/node_modules/playwright/package.json" ]]; then
  npm install --prefix "$tool_dir" playwright@1.65.0 --no-audit --no-fund
fi
export PLAYWRIGHT_BROWSERS_PATH="$tool_dir/browsers"
"$tool_dir/node_modules/.bin/playwright" install chromium --only-shell
cleanup() { docker rm -f "$fixture_name" >/dev/null 2>&1 || true; }
trap cleanup EXIT
docker run --rm -d --name "$fixture_name" --memory 512m \
  -p "127.0.0.1:$fixture_port:7862" -e GRADIO_ANALYTICS_ENABLED=False \
  -v "$PWD/src:/app/src:ro" \
  -v "$PWD/tests/browser/gradio_fixture.py:/app/browser_fixture.py:ro" \
  arxiv-app:local python /app/browser_fixture.py >/dev/null
ready=false
for attempt in $(seq 1 100); do
  if curl -fs "http://127.0.0.1:$fixture_port/" >/dev/null; then ready=true; break; fi
  sleep 0.5
done
if [[ "$ready" != true ]]; then docker logs "$fixture_name"; exit 1; fi
NODE_PATH="$tool_dir/node_modules" BROWSER_BASE="http://127.0.0.1:$fixture_port" \
  BROWSER_REPORT="${BROWSER_REPORT:-$tool_dir/result.json}" node tests/browser/gradio.cjs
