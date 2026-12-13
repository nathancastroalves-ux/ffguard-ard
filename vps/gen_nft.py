#!/usr/bin/env python3
"""Gera os contadores nftables por VIP (uma linha por jogador).

O contador `vip_<uuid>` soma pacotes/bytes daquele jogador dentro do túnel —
é o que permite dizer "este VIP falou com 192.168.0.10" sem adivinhar.

Uso: python3 gen_nft.py [--saida /etc/nftables.d/counters.nft]
"""
from __future__ import annotations

import argparse
import os
import sqlite3
from pathlib import Path

DB = Path(os.environ.get("FFGUARD_DB", "/var/lib/ffguard/ffguard.db"))
SAIDA = Path("/etc/nftables.d/counters.nft")


def nome_contador(vip: str, player_id: str) -> str:
    limpo = "".join(c for c in player_id if c.isalnum())[:24]
    return f"vip_{limpo or vip.replace('.', '_')}"


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--saida", default=str(SAIDA))
    args = ap.parse_args()

    if not DB.exists():
        raise SystemExit(f"banco inexistente em {DB}")

    con = sqlite3.connect(str(DB), timeout=15)
    con.row_factory = sqlite3.Row
    linhas = con.execute(
        "SELECT id, nome, vip FROM players WHERE ativo = 1 AND vip IS NOT NULL ORDER BY vip"
    ).fetchall()
    con.close()

    if not linhas:
        raise SystemExit("nenhum jogador com VIP: rode gen_players.py")

    corpo = ["#!/usr/sbin/nft -f", "# Gerado por gen_nft.py — NÃO EDITE À MÃO.",
             "table inet ffguard_counters {"]
    for linha in linhas:
        corpo.append(f"  counter {nome_contador(linha['vip'], linha['id'])} {{ }}")
    corpo.append("  chain forward {")
    corpo.append("    type filter hook forward priority 10; policy accept;")
    for linha in linhas:
        corpo.append(
            f'    ip saddr {linha["vip"]} counter name "{nome_contador(linha["vip"], linha["id"])}"'
            f"  # {linha['nome']}"
        )
    corpo.append("  }")
    corpo.append("}")

    destino = Path(args.saida)
    destino.parent.mkdir(parents=True, exist_ok=True)
    destino.write_text("\n".join(corpo) + "\n", encoding="utf-8")
    print(f"ok: {len(linhas)} contadores em {destino}")
    print("aplicar: nft -f /etc/nftables.conf && nft list counters inet ffguard_counters")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
