#!/usr/bin/env python3
"""Ponte Zeek → Guard FF.

Lê `ssl.log` e `conn.log` em JSON, casa por `uid`, e manda para `/api/net/event`
apenas conexões cuja origem é um VIP do pool. O servidor decide; isto só entrega
fato de rede.
"""
from __future__ import annotations

import json
import os
import time
import urllib.request
from pathlib import Path

DIR = Path(os.environ.get("ZEEK_DIR", "/var/log/zeek/current"))
URL = os.environ.get("FFGUARD_URL", "http://127.0.0.1:8088/api/net/event")
URL_SAUDE = os.environ.get("FFGUARD_URL_SAUDE", URL.replace("/net/event", "/net/saude"))
TOKEN = os.environ.get("FFGUARD_TOKEN", "")
INTERVALO_SAUDE = 30.0
ESTADO = Path(os.environ.get("ZEEK_ESTADO", "/var/lib/ffguard/zeek_offsets.json"))
PREFIXO_VIP = os.environ.get("FFGUARD_VIP_PREFIXO", "10.66.")
INTERVALO = float(os.environ.get("ZEEK_INTERVALO", "2"))
RETENCAO_SSL = 180.0


def postar(evento: dict) -> bool:
    corpo = json.dumps(evento).encode("utf-8")
    requisicao = urllib.request.Request(
        URL, data=corpo, method="POST",
        headers={"content-type": "application/json", "x-token": TOKEN},
    )
    try:
        with urllib.request.urlopen(requisicao, timeout=5) as resposta:
            return 200 <= resposta.status < 300
    except Exception:
        return False


def pingar_saude() -> bool:
    """Gate do Zeek: sem este ping por 60 s, o servidor fecha o matchmaking."""
    requisicao = urllib.request.Request(
        URL_SAUDE, data=b"{}", method="POST",
        headers={"content-type": "application/json", "x-token": TOKEN},
    )
    try:
        with urllib.request.urlopen(requisicao, timeout=5) as resposta:
            return 200 <= resposta.status < 300
    except Exception:
        return False


def carregar_offsets() -> dict:
    try:
        return json.loads(ESTADO.read_text(encoding="utf-8"))
    except Exception:
        return {}


def gravar_offsets(offsets: dict) -> None:
    ESTADO.parent.mkdir(parents=True, exist_ok=True)
    temporario = ESTADO.with_suffix(".tmp")
    temporario.write_text(json.dumps(offsets), encoding="utf-8")
    temporario.replace(ESTADO)


def linhas_novas(caminho: Path, offset: int) -> tuple[list[bytes], int]:
    if not caminho.exists():
        return [], offset
    tamanho = caminho.stat().st_size
    if tamanho < offset:
        offset = 0
    with caminho.open("rb") as arquivo:
        arquivo.seek(offset)
        bloco = arquivo.read()
        novo_offset = arquivo.tell()
    if not bloco:
        return [], novo_offset
    partes = bloco.split(b"\n")
    completo = partes[:-1]
    consumido = len(bloco) - len(partes[-1])
    return completo, offset + consumido


def valor(registro: dict, chave: str):
    return registro.get(chave)


def principal() -> None:
    offsets = carregar_offsets()
    pendentes_ssl: dict[str, dict] = {}
    pendentes_ts: dict[str, float] = {}
    ultimo_ping = 0.0

    while True:
        agora = time.time()
        if agora - ultimo_ping >= INTERVALO_SAUDE:
            pingar_saude()
            ultimo_ping = agora

        for uid, quando in list(pendentes_ts.items()):
            if agora - quando > RETENCAO_SSL:
                pendentes_ts.pop(uid, None)
                pendentes_ssl.pop(uid, None)

        for nome in ("ssl.log", "conn.log"):
            caminho = DIR / nome
            chave = str(caminho)
            linhas, novo = linhas_novas(caminho, int(offsets.get(chave, 0)))
            offsets[chave] = novo
            for linha in linhas:
                linha = linha.strip()
                if not linha or not linha.startswith(b"{"):
                    continue
                try:
                    registro = json.loads(linha)
                except json.JSONDecodeError:
                    continue
                uid = valor(registro, "uid") or ""
                if nome == "ssl.log":
                    if not uid:
                        continue
                    pendentes_ssl[uid] = {
                        "sni": valor(registro, "server_name"),
                        "alpn": valor(registro, "next_protocol"),
                        "ja4": valor(registro, "ja4") or valor(registro, "ja3"),
                    }
                    pendentes_ts[uid] = float(registro.get("ts") or time.time())
                    continue

                origem = str(valor(registro, "id.orig_h") or "")
                if not origem.startswith(PREFIXO_VIP):
                    continue
                extra = pendentes_ssl.pop(uid, {})
                pendentes_ts.pop(uid, None)
                evento = {
                    "vip": origem,
                    "proto": valor(registro, "proto"),
                    "dst": valor(registro, "id.resp_h"),
                    "dport": valor(registro, "id.resp_p"),
                    "sni": extra.get("sni"),
                    "alpn": extra.get("alpn"),
                    "ja4": extra.get("ja4"),
                    "bytes": int(valor(registro, "orig_bytes") or 0)
                    + int(valor(registro, "resp_bytes") or 0),
                }
                postar(evento)

        gravar_offsets(offsets)
        time.sleep(INTERVALO)


if __name__ == "__main__":
    principal()
