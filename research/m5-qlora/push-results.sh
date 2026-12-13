#!/bin/bash
set -euo pipefail
cd "$HOME/ai-for-slow-pc"
mkdir -p results/m5
cp "$HOME/m5-research-causal-1797159206/baseline-v2-summary.json" "$HOME/m5-research-causal-1797159206/trained-v2-summary.json" results/m5/
git add -- results/m5/baseline-v2-summary.json results/m5/trained-v2-summary.json
git commit -m "M5 causal experiment results" -- results/m5/baseline-v2-summary.json results/m5/trained-v2-summary.json
git -c credential.helper= push https://denis-linux@github.com/denis-linux/ai-for-slow-pc.git HEAD:main
