#!/bin/bash
# One-time setup of the TrackMap fuel Worker on your Cloudflare account.
# Run `npx wrangler login` first (it opens Cloudflare in your browser to allow access).
# Reads FUELCHECK_KEY, FUELCHECK_SECRET and APP_KEY from .dev.vars (never committed).
set -euo pipefail
cd "$(dirname "$0")"
W="npx wrangler"

if grep -q REPLACE_WITH_KV_ID wrangler.toml; then
  kv=$($W kv namespace create FUEL 2>&1 | grep -oE '[0-9a-f]{32}' | head -1)
  sed -i '' "s/REPLACE_WITH_KV_ID/$kv/" wrangler.toml
fi
if grep -q REPLACE_WITH_D1_ID wrangler.toml; then
  d1=$($W d1 create trackmap-usage 2>&1 | grep -oE '[0-9a-f]{8}-[0-9a-f-]{27}' | head -1)
  sed -i '' "s/REPLACE_WITH_D1_ID/$d1/" wrangler.toml
fi
$W d1 execute trackmap-usage --remote --file schema.sql
for name in FUELCHECK_KEY FUELCHECK_SECRET APP_KEY; do
  sed -n "s/^$name=//p" .dev.vars | $W secret put "$name"
done
$W deploy
