#!/usr/bin/env python3
"""Cadastra jogadores no Guard FF.

Para cada jogador: linha no SQLite, VIP fixo no pool 10.66.0.0/16 e PSK de 32
caracteres no strongSwan. A PSK é o que o perfil iOS instala — precisa ser a mesma
string dos dois lados, por isso é ASCII hexadecimal e não bytes crus.

Uso:
  python3 gen_players.py --jogadores entrada.csv
  # entrada.csv: nome,id,discord_webhook   (id = uuid4)
"""
from __future__ import annotations

import argparse
import base64
import csv
import os
import secrets
import sqlite3
from pathlib import Path

DB = Path(os.environ.get("FFGUARD_DB", "/var/lib/ffguard/ffguard.db"))
MESTRE = Path(os.environ.get("FFGUARD_JOGADORES", "/opt/ffguard/vps/jogadores.csv"))
SWAN = Path("/etc/swanctl/conf.d/ffguard-players.conf")
CABECALHO = ["nome", "id", "discord_webhook", "psk", "vip"]


def vip_para(indice: int) -> str:
    return f"10.66.{indice // 240}.{10 + (indice % 240)}"


def ler_mestre() -> dict[str, dict]:
    if not MESTRE.exists():
        return {}
    with MESTRE.open(newline="", encoding="utf-8-sig") as arquivo:
        return {linha["id"]: linha for linha in csv.DictReader(arquivo) if linha.get("id")}


def conectar() -> sqlite3.Connection:
    if not DB.exists():
        raise SystemExit(f"banco inexistente em {DB}: suba o serviço ffguard antes")
    con = sqlite3.connect(str(DB), timeout=15)
    con.row_factory = sqlite3.Row
    con.execute("PRAGMA busy_timeout=15000")
    return con


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--jogadores", required=True, help="CSV nome,id,discord_webhook")
    ap.add_argument("--saida", default=str(MESTRE))
    args = ap.parse_args()

    master = ler_mestre()
    con = conectar()
    from datetime import datetime, timezone
    agora = datetime.now(timezone.utc).isoformat(timespec="seconds")

    criados = 0
    with open(args.jogadores, newline="", encoding="utf-8-sig") as arquivo:
        for linha in csv.DictReader(arquivo):
            nome = linha["nome"].strip()
            pid = linha["id"].strip()
            webhook = (linha.get("discord_webhook") or "").strip()

            anterior = master.get(pid)
            psk = (anterior or {}).get("psk") or secrets.token_hex(16)
            vip = (anterior or {}).get("vip") or vip_para(len(master) + criados)

            con.execute(
                """INSERT INTO players (id, nome, discord_webhook, vip, ativo, criado_em)
                   VALUES (?,?,?,?,1,?)
                   ON CONFLICT(id) DO UPDATE SET
                     nome = excluded.nome,
                     discord_webhook = COALESCE(NULLIF(excluded.discord_webhook,''), players.discord_webhook),
                     vip = excluded.vip""",
                (pid, nome, webhook, vip, agora),
            )
            master[pid] = {
                "nome": nome,
                "id": pid,
                "discord_webhook": webhook,
                "psk": psk,
                "vip": vip,
            }
            criados += 1
    con.commit()
    con.close()

    saida = Path(args.saida)
    saida.parent.mkdir(parents=True, exist_ok=True)
    with saida.open("w", newline="", encoding="utf-8") as arquivo:
        escritor = csv.DictWriter(arquivo, fieldnames=CABECALHO)
        escritor.writeheader()
        for chave in sorted(master):
            escritor.writerow(master[chave])

    linhas = [
        f"# Gerado por gen_players.py em {agora} — NÃO EDITE À MÃO.",
        "secrets {",
    ]
    for chave in sorted(master):
        dados = master[chave]
        linhas += [
            f"  psk-{dados['id']} {{",
            f"    id = {dados['id']}",
            f'    secret = "{dados["psk"]}"',
            "  }",
        ]
    linhas.append("}")
    SWAN.parent.mkdir(parents=True, exist_ok=True)
    SWAN.write_text("\n".join(linhas) + "\n", encoding="utf-8")
    SWAN.chmod(0o600)

    print(f"ok: {criados} jogadores em {saida} e {SWAN}")
    print("próximo: swanctl --load-all && systemctl reload strongswan")
    print("depois: python3 gen_nft.py && nft -f /etc/nftables.conf")
    print("perfis: gen_profile.py --jogadores", saida)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
