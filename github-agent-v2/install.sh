#!/usr/bin/env bash
set -euo pipefail
# Run as denis, not root. Existing v1 is left untouched.
command -v gh
command -v bwrap
gh auth status
here="$(cd "$(dirname "$0")" && pwd)"
mkdir -p "$HOME/.local/lib/github-agent-v2" "$HOME/.config/systemd/user"
install -m 700 "$here/worker.py" "$HOME/.local/lib/github-agent-v2/worker.py"
python3 -m py_compile "$HOME/.local/lib/github-agent-v2/worker.py"
cat > "$HOME/.config/systemd/user/github-agent-v2.service" <<'EOF'
[Unit]
Description=GitHub research sandbox worker v2
[Service]
ExecStart=/usr/bin/python3 -u %h/.local/lib/github-agent-v2/worker.py
Restart=on-failure
MemoryMax=8G
CPUQuota=400%
TasksMax=128
LimitFSIZE=67108864
[Install]
WantedBy=default.target
EOF
systemctl --user daemon-reload
systemctl --user enable --now github-agent-v2
systemctl --user status github-agent-v2 --no-pager
