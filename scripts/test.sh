#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
# Supported app Python; use uv run --no-sync scripts/test.sh after installing test deps.
export PYTEST_DISABLE_PLUGIN_AUTOLOAD=1
python -m pytest -p pytest_asyncio.plugin -p pytest_dotenv.plugin \
  tests/unit tests/api \
  --ignore=tests/unit/services/test_pdf_parser.py \
  --ignore=tests/unit/services/test_metadata_fetcher.py "$@"
# PDF/parser tests run separately in the ingestion image; see evals/README.md.
