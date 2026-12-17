#!/bin/bash
# Starts the local Llama (Ollama) if needed, then the prototype website.
cd "$(dirname "$0")"
if ! curl -s -m 1 http://127.0.0.1:11434/api/version >/dev/null; then
  echo "Starting local Ollama…"
  ./tools/ollama/ollama serve > tools/ollama-serve.log 2>&1 &
  for i in 1 2 3 4 5 6 7 8 9 10; do curl -s -m 1 http://127.0.0.1:11434/api/version >/dev/null && break; sleep 1; done
fi
if ! ./tools/ollama/ollama list 2>/dev/null | grep -q "llama3.2:3b"; then
  echo "Pulling llama3.2:3b (about 2 GB, first time only)…"
  ./tools/ollama/ollama pull llama3.2:3b
fi
# Use the fine-tuned twin model for twin chats when it has been imported (train/export.sh)
if ./tools/ollama/ollama list 2>/dev/null | grep -q "^llama3.2-twin"; then
  export TWIN_MODEL=${TWIN_MODEL:-llama3.2-twin}
  echo "Twin chats use the fine-tuned model: $TWIN_MODEL"
fi
# Echo (the CSC318 React app) is the interface once it has been built (tools/build_echo.sh).
# twin-dating's own UI stays at /classic/.
ECHO_REPO=${ECHO_REPO:-$HOME/Code/echo-csc318}
if [ -z "$ECHO_DIST" ] && [ -f "$ECHO_REPO/dist/index.html" ]; then
  export ECHO_DIST="$ECHO_REPO/dist"
  echo "Interface: Echo ($ECHO_DIST). twin-dating's own UI: /classic/"
fi
python3 app/server.py
