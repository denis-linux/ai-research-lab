#!/usr/bin/env bash
set -euo pipefail
ROOT="$HOME/intelligence-lab"
echo '=== Processes ==='
ps -eo pid,etime,pcpu,pmem,comm | grep -E 'llama|cmake|ninja|nvcc|cc1plus' || true
echo '=== GPU ==='
nvidia-smi
echo '=== RAM ==='
free -h
echo '=== Build ==='
if [ -f "$ROOT/build.log" ]; then tail -n 25 "$ROOT/build.log"; fi
if [ -x "$ROOT/llama-tq/build-cuda/bin/llama-finetune" ]; then echo FINETUNE_READY; else echo FINETUNE_NOT_FOUND; fi
echo '=== Training artifacts ==='
if [ -d "$ROOT" ]; then find "$ROOT" -maxdepth 4 -type f \( -name '*.lora.gguf*' -o -name 'train.log' \) -printf '%TY-%Tm-%Td %TH:%TM %s %p\n'; fi
if [ -f "$ROOT/cnp/train.log" ]; then tail -n 25 "$ROOT/cnp/train.log"; fi
