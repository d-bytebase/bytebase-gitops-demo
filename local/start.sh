#!/bin/bash
# Starts the databases, Bytebase and the tunnel, then points Bytebase and GitHub at the tunnel's URL.
set -euo pipefail
cd "$(dirname "$0")"
mkdir -p state
docker compose --env-file .env -f compose.yaml up -d --wait
if ! curl -sf localhost:4040/api/tunnels >/dev/null; then
  # ngrok's free plan refuses to run through an HTTP proxy.
  env -u HTTP_PROXY -u HTTPS_PROXY -u http_proxy -u https_proxy -u ALL_PROXY -u all_proxy nohup ngrok http 8080 --log=stdout >state/ngrok.log 2>&1 </dev/null &
fi
url=""
for _ in $(seq 1 20); do
  url=$(curl -s localhost:4040/api/tunnels | python3 -c 'import json,sys; print(next((t["public_url"] for t in json.load(sys.stdin)["tunnels"] if t["config"]["addr"].endswith(":8080")), ""))' 2>/dev/null || true)
  [ -n "$url" ] && break
  sleep 1
done
[ -n "$url" ] || { echo "ngrok did not start; see local/state/ngrok.log"; exit 1; }
sed -i '' "s|^BYTEBASE_URL=.*|BYTEBASE_URL=$url|" .env
python3 setup.py
gh variable set BYTEBASE_URL --repo d-bytebase/bytebase-gitops-demo --body "$url"
echo "Bytebase: $url"
