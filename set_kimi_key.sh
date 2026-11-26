#!/bin/bash
# Saves your Kimi (Moonshot) API key to .env in this folder.
# What you type is hidden and never printed. The key is only sent to the Kimi API to check it.
cd "$(dirname "$0")"
echo "Paste your Kimi API key (platform.kimi.ai → API Keys), then press Enter."
echo "(Typing is hidden on purpose.)"
read -rs KEY
echo
if [ -z "$KEY" ]; then echo "No key entered. Nothing saved."; exit 1; fi
echo "Which endpoint is your account on?  1) International (api.moonshot.ai)  2) China (api.moonshot.cn)  [1]"
read -r CHOICE
BASE="https://api.moonshot.ai/v1"
[ "$CHOICE" = "2" ] && BASE="https://api.moonshot.cn/v1"
umask 177
printf 'MOONSHOT_API_KEY=%s\nKIMI_BASE_URL=%s\n' "$KEY" "$BASE" > .env
chmod 600 .env
echo "Saved to .env (readable only by you). Checking the key with $BASE/models ..."
TMP=$(mktemp)
CODE=$(printf 'Authorization: Bearer %s\n' "$KEY" | curl -s -m 20 -o "$TMP" -w '%{http_code}' -H @- "$BASE/models")
unset KEY
if [ "$CODE" = "200" ]; then
  echo "Key works. Kimi models on your account:"
  python3 -c "import json,sys; print('  ' + '\n  '.join(sorted(m['id'] for m in json.load(open(sys.argv[1]))['data'] if 'kimi' in m['id'])))" "$TMP"
else
  echo "The key check failed (HTTP $CODE). Check the key or the endpoint, then run this script again."
fi
rm -f "$TMP"
