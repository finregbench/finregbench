#!/usr/bin/env bash
# Run FinRegBench on local open-weight models via Ollama and build a report.
# usage: scripts/run_local.sh [tag] [model ...]
#   scripts/run_local.sh v02 qwen3:8b llama3.1:8b
set -euo pipefail
cd "$(dirname "$0")/.."
TAG="${1:-run_$(date +%Y%m%d_%H%M)}"; shift || true
MODELS=("$@"); [ ${#MODELS[@]} -eq 0 ] && MODELS=(qwen3:8b llama3.1:8b mistral-nemo granite3.3:8b)
JUDGE="${JUDGE:-ollama:qwen3:8b}"
curl -sf http://localhost:11434/api/version >/dev/null || { echo "Start Ollama first: ollama serve"; exit 1; }
for m in "${MODELS[@]}"; do
  ollama list | grep -q "^${m%%:latest}" || ollama pull "$m"
  safe=$(echo "$m" | tr ':./' '___')
  echo ">> $m"
  .venv/bin/finregbench run --agent "ollama:$m" --judge "$JUDGE" --seeds "${SEEDS:-1}" \
    --out "results/${TAG}_${safe}.jsonl" > "results/${TAG}_${safe}.summary.json"
done
.venv/bin/python scripts/report.py results/${TAG}_*.jsonl --out "results/${TAG}_report.md" --json "results/${TAG}_summary.json"
echo "Report: results/${TAG}_report.md"
