#!/bin/bash
# Monthly active, new and returning users, for a state scheme's usage request.
# Usage: ./usage-report.sh [region]   e.g. ./usage-report.sh "South Australia"
cd "$(dirname "$0")"
where=""; [ -n "${1:-}" ] && where="WHERE region = '${1//\'/}'"
npx wrangler d1 execute trackmap-usage --remote --command \
 "SELECT month, region, city, SUM(n) AS active, SUM(CASE kind WHEN 'new' THEN n ELSE 0 END) AS \"new\",
         SUM(CASE kind WHEN 'returning' THEN n ELSE 0 END) AS \"returning\"
  FROM usage $where GROUP BY month, region, city ORDER BY month, region, city"
