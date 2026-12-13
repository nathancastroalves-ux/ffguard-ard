#!/usr/bin/env bash
# Cron local no VPS: baixa o IPA oficial, extrai o manifesto e publica.
# Alternativa ao GitHub Actions quando o 2FA da Apple não estiver disponível no CI.
set -euo pipefail

VERSAO="${FF_VERSAO:?defina FF_VERSAO (ex.: OB55)}"
URL="${FFGUARD_URL:?defina FFGUARD_URL}"
TOKEN="${FFGUARD_TOKEN:?defina FFGUARD_TOKEN}"
TRABALHO="${FFGUARD_TRABALHO:-/var/lib/ffguard/cron}"
BUNDLE="${FF_BUNDLE:-com.dts.freefireth}"

mkdir -p "$TRABALHO"
cd "$TRABALHO"

if ! command -v ipatool >/dev/null 2>&1; then
  echo "ipatool ausente: go install github.com/majd/ipatool/v2@latest" >&2
  exit 1
fi

rm -f freefire.ipa
ipatool download --bundle-identifier "$BUNDLE" --output freefire.ipa

python3 /opt/ffguard/cron/extract.py --ipa freefire.ipa --versao "$VERSAO" --saida manifesto.json

curl -fsS -X POST "$URL/api/manifest" \
  -H "content-type: application/json" \
  -H "x-token: $TOKEN" \
  --data-binary @manifesto.json

echo "ok: manifesto $VERSAO publicado em $URL"
