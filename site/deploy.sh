#!/bin/sh
# Build and publish the site to Cloudflare Workers (static assets, wrangler.jsonc).
#   site/deploy.sh                 preview on workers.dev, kept out of search engines
#   SITE_NOINDEX=0 site/deploy.sh  indexable (only once it is on its own domain; set SITE_URL too)
set -e
cd "$(dirname "$0")/.."
export SITE_URL="${SITE_URL:-https://sashi-sivramkrishna.r-bhuvanesh2007.workers.dev}"
export SITE_NOINDEX="${SITE_NOINDEX:-1}"
.venv/bin/python site/build.py
npx -y wrangler@4.166.0 deploy  # exact version, at least 7 days old when pinned
