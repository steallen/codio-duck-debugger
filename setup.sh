#!/usr/bin/env bash
# One-time setup in a Codio box: installs the Python packages the app needs.
set -euo pipefail
cd "$(dirname "$0")"

if ! python3 -m pip --version >/dev/null 2>&1; then
  echo "pip not found; installing python3-pip..."
  sudo apt-get update -qq && sudo apt-get install -y -qq python3-pip
fi

python3 -m pip install --user --quiet --upgrade -r requirements.txt
echo "Setup complete. Start the app with: bash run.sh"
