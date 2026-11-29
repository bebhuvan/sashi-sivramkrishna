#!/usr/bin/env bash
# One command before anything is called done: tests, a full build, every page checked at phone width,
# and a secret scan of what git tracks.
#
#     ./verify.sh
#
# Needs: uv sync (Python packages), mise (pandoc), gitleaks, and Chromium or Google Chrome.
set -euo pipefail
cd "$(dirname "$0")"
PY=.venv/bin/python

echo "== tests"
$PY -m pytest -q tests

echo "== build"
$PY site/build.py

echo "== site check (every page at phone width)"
$PY -c "import runpy, sys; sys.argv = ['build']; m = runpy.run_path('site/build.py', run_name='verify'); m['serve']()" >/dev/null 2>&1 &
server=$!
trap 'kill $server 2>/dev/null || true' EXIT
for _ in $(seq 50); do curl -sf -o /dev/null http://127.0.0.1:8770/ && break; sleep 0.2; done
result=$($PY pipeline/check_site.py)
echo "$result"
grep -q " 0 with problems" <<<"$result"

echo "== secrets"
gitleaks detect --redact --no-banner

echo "verify: all passed"
