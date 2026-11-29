#!/bin/sh
# Build and publish the site to Cloudflare Workers (static assets, wrangler.jsonc).
#   site/deploy.sh    https://sashisivramkrishna.com, indexable (the site's only address since 2026-11-29)
# SITE_URL and SITE_NOINDEX=1 still override, e.g. for a test Worker kept out of search engines.
set -e
cd "$(dirname "$0")/.."
export SITE_URL="${SITE_URL:-https://sashisivramkrishna.com}"
export SITE_NOINDEX="${SITE_NOINDEX:-0}"
./verify.sh
.venv/bin/python site/build.py
npx -y wrangler@4.166.0 deploy  # exact version, at least 7 days old when pinned
