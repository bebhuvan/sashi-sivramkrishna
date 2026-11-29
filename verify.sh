#!/usr/bin/env bash
# One command before anything is called done: format, lint, tests, dependency audit, a full build, every
# page checked at phone width, and a secret scan of what git tracks.
#
#     ./verify.sh
#
# Needs: uv sync (Python packages), mise (pandoc), gitleaks, Chromium or Google Chrome, and a network
# connection for the dependency audit (it asks the PyPI/OSV vulnerability database).
set -euo pipefail
cd "$(dirname "$0")"
PY=.venv/bin/python

echo "== format and lint"
.venv/bin/ruff format --check .
.venv/bin/ruff check .

echo "== tests"
$PY -m pytest -q tests

echo "== dependency audit"
reqs=$(mktemp)
trap 'rm -f "$reqs"' EXIT
uv export --frozen --format requirements-txt --no-emit-project --all-groups -q >"$reqs"
.venv/bin/pip-audit -r "$reqs" --disable-pip --require-hashes --progress-spinner off

echo "== build"
$PY site/build.py

echo "== site check (every page at phone width)"
# A port nobody else holds, so the check cannot end up testing some other server
port=$($PY -c "import socket; s = socket.socket(); s.bind(('127.0.0.1', 0)); print(s.getsockname()[1])")
$PY -c "import runpy; m = runpy.run_path('site/build.py', run_name='verify'); m['serve']($port)" &
server=$!
trap 'kill $server 2>/dev/null || true; rm -f "$reqs"' EXIT
for _ in $(seq 50); do curl -sf -o /dev/null "http://127.0.0.1:$port/" && break; sleep 0.2; done
kill -0 $server || { echo "verify: the site server did not start"; exit 1; }
result=$($PY pipeline/check_site.py --port "$port")
echo "$result"
grep -q " 0 with problems" <<<"$result"

echo "== secrets"
gitleaks detect --redact --no-banner

echo "verify: all passed"
