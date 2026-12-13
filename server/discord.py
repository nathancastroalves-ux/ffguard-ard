"""Webhook do Discord. Sem SDK, sem dependência: urllib e um embed."""
from __future__ import annotations

import json
import urllib.request
from datetime import datetime, timezone

VERMELHO = 0xE85C5C
AMARELO = 0xE8B13C
VERDE = 0x35D07F


def _postar(url: str, payload: dict, timeout: float = 6.0) -> bool:
    if not url:
        return False
    dados = json.dumps(payload).encode("utf-8")
    req = urllib.request.Request(
        url,
        data=dados,
        headers={
            "content-type": "application/json",
            "user-agent": "GuardFF/1.0 (+discord-webhook)",
        },
        method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resposta:
            return 200 <= resposta.status < 300
    except Exception:
        return False


def _campo(nome: str, valor: str, inline: bool = True) -> dict:
    return {"name": nome, "value": valor or "—", "inline": inline}


def _embed(titulo: str, cor: int, campos: list[dict], rodape: str) -> dict:
    return {
        "username": "Guard FF",
        "embeds": [{
            "title": titulo,
            "color": cor,
            "fields": campos,
            "footer": {"text": rodape},
            "timestamp": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        }],
        "allowed_mentions": {"parse": []},
    }


def banimento(url: str, jogador: dict, partida: dict, probes: list[dict],
              hash_relatorio: str, link_replay: str | None,
              caso_id: str | None = None, top3: list[dict] | None = None,
              link_caso: str | None = None) -> bool:
    disparados = ", ".join(sorted({p["probe_id"] for p in probes})) or "—"
    principais = ", ".join(
        f"{item['probe']} ({item['peso']:.2f})" for item in (top3 or [])
    ) or "—"
    campos = [
        _campo("Jogador", jogador.get("nome", "—")),
        _campo("UID", jogador.get("id", "—")),
        _campo("Partida", partida.get("id", "—")),
        _campo("Valor", f"R$ {partida.get('valor_centavos', 0) / 100:.2f}"),
        _campo("Confiança", f"{partida.get('confidence', 0):.3f}"),
        _campo("Top-3 probes", principais, inline=False),
        _campo("Probes", disparados, inline=False),
        _campo("Motivo", partida.get("motivo", "—"), inline=False),
        _campo("Hash do relatório", f"`{hash_relatorio}`", inline=False),
        _campo("Caso", caso_id or "sem caso", inline=False),
        _campo("Replay", link_replay or "sem gravação", inline=False),
        _campo("Caso de prova", link_caso or "—", inline=False),
        _campo("W.O.", "automático para o oponente" if partida.get("wo") else "não"),
    ]
    return _postar(url, _embed("BANIDO — W.O. automático", VERMELHO, campos,
                               "Guard FF · decisão server-side"))


def fila_manual(url: str, jogador: dict, partida: dict, probes: list[dict]) -> bool:
    disparados = ", ".join(sorted({p["probe_id"] for p in probes})) or "—"
    campos = [
        _campo("Jogador", jogador.get("nome", "—")),
        _campo("Partida", partida.get("id", "—")),
        _campo("Confiança", f"{partida.get('confidence', 0):.3f}"),
        _campo("Probes", disparados, inline=False),
        _campo("Motivo", partida.get("motivo", "—"), inline=False),
    ]
    return _postar(url, _embed("EM CHECAGEM — árbitro decide", AMARELO, campos,
                               "Guard FF · fila manual"))


def rede(url: str, jogador: dict, evento: dict, probes: list[dict]) -> bool:
    campos = [
        _campo("Jogador", jogador.get("nome", "—")),
        _campo("VIP", evento.get("vip", "—")),
        _campo("Destino", f"{evento.get('dst', '—')}:{evento.get('dport', '—')}"),
        _campo("Probes", ", ".join(p["id"] for p in probes) or "—", inline=False),
    ]
    return _postar(url, _embed("Camada D — rede suspeita", AMARELO, campos,
                               "Guard FF · evento de rede"))
