#!/usr/bin/env bash
set -euo pipefail
ROOT="$HOME/intelligence-lab"
BIN="$ROOT/llama-tq/build-cuda/bin/llama-finetune"
MODEL="$HOME/.cache/huggingface/hub/models--ggml-org--gpt-oss-20b-GGUF/blobs/27cd6c432c7672cb812a92f611cf3ba7bbc35928262bb1e1253ff4ee6ae35901"
[[ -x "$BIN" && -r "$MODEL" ]] || { echo 'Missing trainer or model; run check.sh'; exit 1; }
if pgrep -x llama-finetune >/dev/null; then echo 'Training already running'; exit 1; fi
if pgrep -x llama-server >/dev/null; then echo 'Stop inference server manually after checking active jobs; no automatic kill'; exit 1; fi
cd "$ROOT"
mkdir -p cnp
cd cnp
exec 9>train.lock
flock -n 9 || exit 1
[[ ! -e train.log ]] || { echo 'Existing run; archive cnp directory before retry'; exit 1; }
python3 - <<'PY'
import json, random
r=random.Random(42)
with open('train.jsonl','w') as f:
 for i in range(64):
  a,b,c=r.sample(['pump','relay','valve','sensor','motor','switch','lever','gate'],3)
  p=f'In a fictional system, {a} activates {b}. {b} activates {c}. A lamp lights independently. No alternative activation paths exist. Extract the mechanism and predict what happens if {b} is disabled.'
  ans={'edges':[[a,b],[b,c]],'mechanism':f'{a} activates {c} through {b}', 'intervention':f'{c} is not activated through {b}', 'irrelevant':['lamp']}
  f.write(json.dumps({'messages':[{'role':'user','content':p},{'role':'assistant','content':json.dumps(ans)}]})+'\n')
PY
"$BIN" -m "$MODEL" -f train.jsonl -o cnp.gguf \
 --lora-train-target '^blk\.[0-9]+\.attn_(q|k|v|output)\.weight$' \
 --lora-train-rank 4 --lora-train-alpha 8 -opt adamw -lr 2e-4 \
 --epochs 1 -ngl 99 --n-cpu-moe 24 -c 256 -b 256 -ub 256 -t 12 \
 2>&1 | tee train.log
