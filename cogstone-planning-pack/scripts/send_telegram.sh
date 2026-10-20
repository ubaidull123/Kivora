#!/usr/bin/env bash
# send_telegram.sh — send a message to a Telegram chat via the Bot API.
#
# Usage:
#   TELEGRAM_BOT_TOKEN=123456:abc... \
#   TELEGRAM_CHAT_ID=123456789 \
#   ./send_telegram.sh "Cogstone planning pack is ready."
#
# Or set the env vars in .env (which is gitignored) and `source .env` first.
#
# The message is sent in plain text by default. Markdown is supported by
# setting TELEGRAM_PARSE_MODE=MarkdownV2 (and escaping the body accordingly).
#
# Exit codes:
#   0  success
#   1  missing env
#   2  curl non-zero
#   3  Telegram API returned ok:false

set -euo pipefail

if [[ -z "${TELEGRAM_BOT_TOKEN:-}" || -z "${TELEGRAM_CHAT_ID:-}" ]]; then
  echo "ERROR: TELEGRAM_BOT_TOKEN and TELEGRAM_CHAT_ID must be set." >&2
  exit 1
fi

MESSAGE="${1:-Cogstone planning pack is ready.}"
PARSE_MODE="${TELEGRAM_PARSE_MODE:-}"

PAYLOAD=$(jq -n \
  --arg chat_id "$TELEGRAM_CHAT_ID" \
  --arg text "$MESSAGE" \
  --arg parse_mode "$PARSE_MODE" \
  '{chat_id: $chat_id, text: $text, disable_web_page_preview: true}
   + (if $parse_mode == "" then {} else {parse_mode: $parse_mode} end)')

HTTP_RESPONSE=$(curl -sS -X POST \
  "https://api.telegram.org/bot${TELEGRAM_BOT_TOKEN}/sendMessage" \
  -H "Content-Type: application/json" \
  -d "$PAYLOAD")

if ! echo "$HTTP_RESPONSE" | jq -e '.ok == true' >/dev/null 2>&1; then
  echo "ERROR: Telegram API returned an error:" >&2
  echo "$HTTP_RESPONSE" | jq . >&2
  exit 3
fi

echo "Sent: $MESSAGE"
