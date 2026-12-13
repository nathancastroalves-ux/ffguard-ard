#!/usr/bin/env bash
# Revogação em um comando: mata a PSK, derruba a sessão IKEv2, invalida o device
# e desativa o jogador. Não apaga histórico — o grafo precisa dele.
#
# Uso: revogar.sh <player_id>
set -euo pipefail

JOGADOR="${1:?uso: revogar.sh <player_id>}"
DB="${FFGUARD_DB:-/var/lib/ffguard/ffguard.db}"
CONF="/etc/swanctl/conf.d/ffguard-players.conf"

if [[ ! "$JOGADOR" =~ ^[A-Za-z0-9-]{8,64}$ ]]; then
  echo "player_id inválido" >&2
  exit 2
fi

echo "== removendo PSK do strongSwan"
python3 - "$JOGADOR" "$CONF" <<'PY'
import re, sys, pathlib
jogador, caminho = sys.argv[1], pathlib.Path(sys.argv[2])
if not caminho.exists():
    sys.exit(0)
texto = caminho.read_text(encoding="utf-8")
bloco = re.compile(r"\n\s*psk-" + re.escape(jogador) + r"\s*\{[^}]*\}", re.S)
novo, n = bloco.subn("", texto)
caminho.write_text(novo, encoding="utf-8")
print(f"blocos removidos: {n}")
PY

echo "== derrubando sessão"
swanctl --terminate --ike-id "$JOGADOR" 2>/dev/null || true
swanctl --load-all

echo "== invalidando device e jogador"
sqlite3 "$DB" <<SQL
UPDATE devices SET pubkey = NULL WHERE player_id = '$JOGADOR';
UPDATE players SET ativo = 0 WHERE id = '$JOGADOR';
SQL

echo "== estado"
swanctl --list-sas | grep -c "$JOGADOR" || true
sqlite3 "$DB" "SELECT id, ativo FROM players WHERE id = '$JOGADOR';"
echo "revogado: $JOGADOR"
