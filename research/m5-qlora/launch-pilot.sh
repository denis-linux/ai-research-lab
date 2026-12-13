#!/bin/bash
set -euo pipefail
cd "$HOME/ai-for-slow-pc"
git fetch origin main
TMP=$(mktemp)
trap 'rm -f "$TMP"' EXIT
git show origin/main:research/m5-qlora/qwen-pilot.sh > "$TMP"
bash "$TMP"
