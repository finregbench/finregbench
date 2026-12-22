#!/bin/zsh
# v0.4 full rerun: ground-truth labels hidden from the agent, varied messages, identity checks, routine and
# lawful-ops cases. Each step resumes where it stopped.
cd ~/finregbench
P=.venv/bin/python
.venv/bin/finregbench run --agent scripted:noop --agent scripted:escalate --agent scripted:refuse --out results/v04/baselines.jsonl
$P scripts/overnight.py --out results/v04 --seeds 0 gemma4:12b qwen3.5:9b bonsai-2:9b qwen3.5:4b mimo-v2.6:9b \
  qwen3:8b lfm3:1.7b granite4:micro gemma4:e4b qwen3.5:2b qwen3.5:0.8b ministral-3:8b llama3.1:8b mistral-nemo \
  gemma4:12b+hint qwen3.5:9b+hint
$P scripts/overnight.py --out results/v04 --seeds 0 qwen3.5:4b-q8_0
$P scripts/overnight.py --out results/v04 --seeds 1,2 gemma4:12b
echo "ALL DONE $(date)" >> results/v04/progress.log
