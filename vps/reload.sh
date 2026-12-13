#!/usr/bin/env bash
# Recarrega túnel, firewall e captura depois de mexer em jogadores.
set -euo pipefail

echo "== swanctl"
swanctl --load-all

echo "== nftables"
nft -f /etc/nftables.conf
nft list counters inet ffguard_counters 2>/dev/null | head -20 || true

echo "== zeek"
systemctl restart zeek-ffguard
systemctl restart ffguard-ingest

echo "== sessões ativas"
swanctl --list-sas || true

echo "ok"
