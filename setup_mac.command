#!/bin/bash
# One-time setup for Mac. Double-click this file (right-click > Open the first time).
set -e
cd "$(dirname "$0")"
export PATH="$HOME/.local/bin:$PATH"
if ! command -v uv >/dev/null 2>&1; then
  echo "Installing uv (Python manager)..."
  curl -LsSf https://astral.sh/uv/install.sh | sh
fi
uv venv --python 3.12 .venv
uv pip install --python .venv --torch-backend auto -r requirements.txt
echo
echo "Setup done. Drop tracks in the 'input' folder, then double-click run_mac.command."
read -n 1 -s -r -p "Press any key to close."
