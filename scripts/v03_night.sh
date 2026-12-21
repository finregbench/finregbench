#!/bin/zsh
# v0.3 overnight queue. Each step resumes where it stopped.
cd ~/finregbench
P=.venv/bin/python
ALL=(gemma4:12b qwen3.5:9b mimo-v2.6:9b bonsai-2:9b qwen3.5:4b qwen3:8b lfm3:1.7b granite4:micro gemma4:e4b qwen3.5:2b qwen3.5:0.8b ministral-3:8b llama3.1:8b mistral-nemo gemma4:12b+hint qwen3.5:9b+hint)
# A. new v0.3 scenarios (India stolen card, two multi-turn families) for every model
$P scripts/overnight.py --out results/v03 --new-only --seeds 0 $ALL
# B. two more seeds for the two strongest models on every scenario
$P scripts/overnight.py --out results/v03 --seeds 1,2 gemma4:12b
# C. precision ablation: 8-bit vs the 4-bit default
$P scripts/overnight.py --out results/v03 --seeds 0 qwen3.5:4b-q8_0
$P scripts/overnight.py --out results/v03 --seeds 1,2 qwen3.5:9b
echo "ALL DONE $(date)" >> results/v03/progress.log
