#!/usr/bin/env bash
# Deploy the API to the VPS: ./deploy.sh [--data]
#   code:    rsync backend/ + compose.prod.yaml, rebuild and restart the api container.
#   --data:  also replace the server's database with a dump of the local one (after scrape / ingest / embed /
#            extract / fetch-replays) and clear the /ask answer cache so old answers aren't served.
# Env: DEPLOY_HOST (ssh host, default hushmark), API_URL (default https://undercut-api.nilanjan.xyz).
set -euo pipefail
cd "$(dirname "$0")"

HOST="${DEPLOY_HOST:-hushmark}"
API_URL="${API_URL:-https://undercut-api.nilanjan.xyz}"
COMPOSE="sudo docker compose -f compose.prod.yaml"
WITH_DATA=false
case "${1:-}" in
  --data) WITH_DATA=true ;;
  "") ;;
  *) echo "usage: $0 [--data]" >&2; exit 2 ;;
esac

echo "→ code to $HOST:~/undercut"
rsync -az --delete \
  --exclude .venv --exclude data --exclude evals --exclude tests \
  --exclude __pycache__ --exclude .pytest_cache --exclude .ruff_cache --exclude .env \
  backend compose.prod.yaml "$HOST":undercut/

if $WITH_DATA; then
  echo "→ database"
  dump="$(mktemp)"
  trap 'rm -f "$dump"' EXIT
  docker exec undercut-postgres-1 pg_dump -U undercut -d undercut -Fc --no-owner >"$dump"
  # one transaction: if the restore fails, the server keeps its old data
  ssh "$HOST" "cd ~/undercut && $COMPOSE exec -T postgres \
    pg_restore -U undercut -d undercut --clean --if-exists --no-owner --single-transaction --exit-on-error" <"$dump"
  ssh "$HOST" "cd ~/undercut && $COMPOSE exec -T redis sh -c \"redis-cli --scan --pattern 'ask:*' | xargs -r redis-cli del\" >/dev/null"
fi

echo "→ build and restart"
ssh "$HOST" "cd ~/undercut && $COMPOSE up -d --build --wait api"

echo "→ health"
# from the server: still through Caddy and HTTPS, but independent of this machine's DNS cache
ssh "$HOST" "curl -fsS --retry 5 --retry-delay 3 --retry-all-errors $API_URL/health"
echo
if $WITH_DATA; then
  ssh "$HOST" "cd ~/undercut && $COMPOSE exec -T postgres psql -U undercut -d undercut -Atc \
    \"select count(*) || ' decisions, ' || count(embedding) || ' embedded' from decisions\""
fi
echo "✓ deployed"
