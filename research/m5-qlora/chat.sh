#!/bin/bash
set -euo pipefail
cd "$HOME/m5-research-causal-1797159206"
source .venv/bin/activate
export HF_HUB_OFFLINE=1 TRANSFORMERS_OFFLINE=1
python -m mlx_lm chat --model "$PWD/model" --adapter-path "$PWD/adapters" --max-tokens 512
