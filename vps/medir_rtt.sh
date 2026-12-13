#!/usr/bin/env bash
# Mede o RTT do túnel NO SERVIDOR (ping pelo VIP do jogador) e publica na API.
# O app não serve para isso: o iOS suspende o app em background.
#
# Uso: medir_rtt.sh            (percorre todos os jogadores ativos com VIP)
set -euo pipefail

DB="${FFGUARD_DB:-/var/lib/ffguard/ffguard.db}"
URL="${FFGUARD_URL:?defina FFGUARD_URL}"
TOKEN="${FFGUARD_TOKEN:?defina FFGUARD_TOKEN}"

jogadores=$(sqlite3 "$DB" "SELECT id || '|' || vip FROM players WHERE ativo = 1 AND vip IS NOT NULL;")

while IFS='|' read -r pid vip; do
  [[ -z "${vip:-}" ]] && continue
  rtt=$(ping -n -q -c 3 -W 1 "$vip" 2>/dev/null | awk -F'/' '/rtt|round-trip/ {print $5}')
  [[ -z "${rtt:-}" ]] && continue
  curl -fsS -X POST "$URL/api/rtt" \
    -H "content-type: application/json" \
    -H "x-token: $TOKEN" \
    -d "{\"player_id\":\"$pid\",\"rtt_ms\":$rtt}" >/dev/null
  echo "rtt $pid $vip ${rtt} ms"
done <<< "$jogadores"
