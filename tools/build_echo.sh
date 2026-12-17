#!/bin/bash
# Builds Echo (the CSC318 front end) so start.sh serves it at http://127.0.0.1:8765.
# Needs Node.js: on PATH, or unpacked at ~/.local/node.
set -e
ECHO_REPO=${ECHO_REPO:-$HOME/Code/echo-csc318}
[ -d "$HOME/.local/node/bin" ] && export PATH="$HOME/.local/node/bin:$PATH"
cd "$ECHO_REPO"
[ -d node_modules ] || npm ci --no-audit --no-fund
npm run build
echo "Built $ECHO_REPO/dist. Restart ./start.sh to serve it."
