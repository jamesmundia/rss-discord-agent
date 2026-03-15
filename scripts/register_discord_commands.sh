#!/usr/bin/env bash
set -euo pipefail

APP_ID="${1:-${DISCORD_APPLICATION_ID:-}}"
BOT_TOKEN="${2:-${DISCORD_BOT_TOKEN:-}}"
GUILD_ID="${3:-${DISCORD_GUILD_ID:-global}}"
COMMANDS_JSON="${4:-config/discord_commands.json}"

if [[ -z "${APP_ID}" || -z "${BOT_TOKEN}" ]]; then
  echo "Usage:"
  echo "  $0 <application_id> <bot_token> [guild_id] [commands_json]"
  echo ""
  echo "Or set env vars:"
  echo "  DISCORD_APPLICATION_ID, DISCORD_BOT_TOKEN, DISCORD_GUILD_ID"
  echo ""
  echo "Examples:"
  echo "  $0 1234567890 abc.def.ghi 0987654321"
  echo "  $0 1234567890 abc.def.ghi global"
  exit 1
fi

if [[ ! -f "${COMMANDS_JSON}" ]]; then
  echo "Commands file not found: ${COMMANDS_JSON}"
  exit 1
fi

BASE_URL="https://discord.com/api/v10/applications/${APP_ID}"
if [[ "${GUILD_ID}" == "global" ]]; then
  URL="${BASE_URL}/commands"
else
  URL="${BASE_URL}/guilds/${GUILD_ID}/commands"
fi

echo "Registering commands via: ${URL}"
response="$(curl -sS -X PUT "${URL}" \
  -H "Authorization: Bot ${BOT_TOKEN}" \
  -H "Content-Type: application/json" \
  --data @"${COMMANDS_JSON}")"

echo "${response}" | python3 -m json.tool
