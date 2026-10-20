#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
docker compose run --rm --no-deps -T api python -c 'import socket; print(socket.gethostbyname("generativelanguage.googleapis.com"))'
