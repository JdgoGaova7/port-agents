#!/usr/bin/env bash
# Build the images, load them into a local k3d cluster and install the chart. The board ends up on
# http://localhost:8088. Ollama stays on the host (GPU): start it with OLLAMA_HOST=0.0.0.0 ollama serve so the
# cluster can reach it.
set -euo pipefail
cd "$(dirname "$0")/.."
CLUSTER=${CLUSTER:-port-agents}

k3d cluster list "$CLUSTER" >/dev/null 2>&1 || k3d cluster create "$CLUSTER" -p "8088:80@loadbalancer" --wait
docker build -q -t port-agents-api:local .
docker build -q -t port-agents-web:local web
k3d image import port-agents-api:local port-agents-web:local -c "$CLUSTER"
helm upgrade --install pa chart/port-agents --wait --timeout 180s
kubectl rollout restart deploy/pa-api deploy/pa-web
kubectl rollout status deploy/pa-api --timeout=120s
kubectl rollout status deploy/pa-web --timeout=120s
curl -sf localhost:8088/api/health && echo " deployed: http://localhost:8088"
