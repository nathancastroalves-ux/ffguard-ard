#!/usr/bin/env bash
# Copia o certificado emitido pelo Caddy para o unbound (DoT na 853).
# Roda por timer; só recarrega o unbound se o material mudou.
set -euo pipefail

BASE="/var/lib/caddy/.local/share/caddy/certificates"
DESTINO="/etc/unbound/tls"
DOMINIO="${DNS_DOMINIO:-}"

if [[ ! -d "$BASE" ]]; then
  echo "caddy ainda não emitiu certificado em $BASE" >&2
  exit 0
fi

if [[ -n "$DOMINIO" ]]; then
  CRT=$(find "$BASE" -type f -name "$DOMINIO.crt" | head -1)
  KEY=$(find "$BASE" -type f -name "$DOMINIO.key" | head -1)
else
  CRT=$(find "$BASE" -type f -name '*.crt' -printf '%T@ %p\n' | sort -nr | head -1 | cut -d' ' -f2-)
  KEY=$(find "$BASE" -type f -name '*.key' -printf '%T@ %p\n' | sort -nr | head -1 | cut -d' ' -f2-)
fi

if [[ -z "${CRT:-}" || -z "${KEY:-}" ]]; then
  echo "nenhum certificado encontrado" >&2
  exit 0
fi

install -d -m 0750 -o unbound -g unbound "$DESTINO"

mudou=0
if ! cmp -s "$CRT" "$DESTINO/fullchain.pem"; then
  install -m 0640 -o unbound -g unbound "$CRT" "$DESTINO/fullchain.pem"
  mudou=1
fi
if ! cmp -s "$KEY" "$DESTINO/key.pem"; then
  install -m 0640 -o unbound -g unbound "$KEY" "$DESTINO/key.pem"
  mudou=1
fi

if [[ $mudou -eq 1 ]]; then
  openssl x509 -in "$DESTINO/fullchain.pem" -noout -subject -enddate || true
  systemctl reload unbound
  echo "unbound recarregado"
else
  echo "certificado sem mudança"
fi
