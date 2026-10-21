#!/usr/bin/env bash
# Shortcuts for this project (make isn't installed on the machine it was built on).
set -euo pipefail
cd "$(dirname "$0")"

case "${1:-help}" in
  test)      uv run pytest -q && uv run ruff check src scripts tests ;;
  ollama)    ollama serve ;;
  humaneval) uv run --group bench scripts/humaneval.py --model "${2:-qwen3:4b-instruct}" ;;
  plans)     uv run scripts/plan_benchmark.py --model "${2:-qwen3:4b-instruct}" ;;
  interface) uv run scripts/interface_benchmark.py --model "${2:-qwen3:4b-instruct}" ;;
  gate)      uv run scripts/quality_gate.py ;;
  k3d)       scripts/deploy_k3d.sh ;;
  api)       uv run uvicorn port_agents.entrypoints.api:app --port 8001 ;;
  web)       cd web && PATH=$HOME/.local/opt/node/bin:$PATH npm run dev ;;
  *)         echo "usage: ./run.sh test|ollama|humaneval|plans|interface|gate|k3d|api|web [model]" ;;
esac
