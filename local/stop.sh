#!/bin/bash
# Closes the tunnel and stops the containers. Data is kept.
cd "$(dirname "$0")"
pkill -f "ngrok http 8080"
docker compose --env-file .env -f compose.yaml stop
