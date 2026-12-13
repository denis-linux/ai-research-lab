#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "${BASH_SOURCE[0]}")"
BIN=/mnt/fast/xeon-ai/src/llama.cpp/build-hybrid/bin
MODEL=/mnt/storage/AIMODELS/lmstudio-community/Qwen3-Coder-30B-A3B-Instruct-GGUF/Qwen3-Coder-30B-A3B-Instruct-Q4_K_M.gguf
echo "[1/3] Checking existing runtime and model"
command -v python3 >/dev/null
test -x "$BIN/llama-server" || { echo "Missing CUDA llama-server: $BIN"; exit 1; }
test -r "$MODEL" || { echo "Missing model: $MODEL"; exit 1; }
nvidia-smi
echo "[2/3] Installing archived Qwen agent"
mkdir -p "$HOME/bin" "$HOME/qwen-runtime" "$HOME/qwen-agent"
python3 -c 'import ast,pathlib; ast.parse(pathlib.Path("qwen.py").read_text())'
if [[ -f "$HOME/bin/qwen" ]]; then cp -p "$HOME/bin/qwen" "$HOME/bin/qwen.backup-$(date +%s)"; fi
install -m 755 qwen.py "$HOME/bin/qwen"
echo "[3/3] Ready: $HOME/bin/qwen"
echo "Existing server is reused; verify its profile before benchmarking."
echo "Do not run another GPU model concurrently. No services stopped automatically."
