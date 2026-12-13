"""Regras da Camada D — tudo o que o servidor vê e o aparelho não alcança.

Entrada: evento normalizado pelo `zeek_ingest.py`:
    {"player_id": ..., "vip": ..., "proto": "tcp"|"udp", "dst": "1.2.3.4",
     "dport": 443, "sni": "x.com", "alpn": "h2", "ja4": "t13d...", "bytes": 1234}
"""
from __future__ import annotations

import ipaddress
import json
from pathlib import Path

REDE = Path(__file__).with_name("data") / "rede.json"

PRIVADAS = [
    ipaddress.ip_network("10.0.0.0/8"),
    ipaddress.ip_network("172.16.0.0/12"),
    ipaddress.ip_network("192.168.0.0/16"),
    ipaddress.ip_network("169.254.0.0/16"),
    ipaddress.ip_network("100.64.0.0/10"),
    ipaddress.ip_network("0.0.0.0/8"),
    ipaddress.ip_network("127.0.0.0/8"),
]

_CFG: dict | None = None


def config() -> dict:
    global _CFG
    if _CFG is None:
        _CFG = json.loads(REDE.read_text(encoding="utf-8"))
    return _CFG


def _probe(pid: str, family: str, detalhe: str) -> dict:
    return {"id": pid, "family": family, "state": "suspeito", "detail": detalhe}


def avaliar(evento: dict, baseline_ja4: set[str] | None = None) -> list[dict]:
    cfg = config()
    probes: list[dict] = []
    dst = (evento.get("dst") or "").strip()
    sni = (evento.get("sni") or "").strip().lower()
    proto = (evento.get("proto") or "").lower()
    dport = int(evento.get("dport") or 0)
    alpn = (evento.get("alpn") or "").strip().lower()
    ja4 = (evento.get("ja4") or "").strip()

    if dst:
        try:
            endereco = ipaddress.ip_address(dst)
        except ValueError:
            endereco = None
        if endereco is not None and any(endereco in rede for rede in PRIVADAS):
            probes.append(_probe(
                "destino_privado", "D",
                f"{proto} {dst}:{dport} — destino em faixa privada, típico de proxy local",
            ))

    if sni:
        sufixos = cfg.get("sni_sufixos", [])
        if not any(sni == s or sni.endswith("." + s) for s in sufixos):
            probes.append(_probe(
                "sni_fora_allowlist", "D", f"SNI {sni} fora da allowlist",
            ))

    faixas = cfg.get("portas", {})
    if proto == "udp":
        menor = faixas.get("udp_min", 10000)
        maior = faixas.get("udp_max", 13010)
        if not (menor <= dport <= maior):
            probes.append(_probe(
                "porta_fora_padrao", "D", f"UDP {dport} fora de {menor}-{maior}",
            ))
    elif proto == "tcp" and dport not in faixas.get("tcp_ok", [443, 80, 5222]):
        probes.append(_probe("porta_fora_padrao", "D", f"TCP {dport} incomum"))

    if alpn and alpn not in cfg.get("alpn_ok", ["h2", "http/1.1"]):
        probes.append(_probe("alpn_divergente", "D", f"ALPN {alpn}"))

    # Destino público sem SNI e fora das portas conhecidas: allowlist envelhece,
    # então isso é sinal fraco — revisão semanal, nunca ban isolado.
    tcp_ok = cfg.get("portas", {}).get("tcp_ok", [])
    if proto == "tcp" and not sni and dst and dport not in tcp_ok:
        probes.append(_probe(
            "destino_desconhecido", "D",
            f"TCP {dst}:{dport} sem SNI — revise a allowlist",
        ))

    # QUIC/UDP 443 e ECH apagam o SNI: sem visibilidade, nunca "limpo".
    if proto == "udp" and dport == 443:
        probes.append(_probe(
            "quic_sem_classificacao", "D",
            f"UDP 443 para {dst} — QUIC/ECH, SNI não visível",
        ))

    if ja4 and baseline_ja4 and ja4 not in baseline_ja4:
        probes.append(_probe("ja4_divergente", "D", f"JA4 {ja4} fora do baseline"))

    # UDP:53 fora do resolver da org = resolução escondida. É o sinal que pesa.
    doh_ips = set(cfg.get("doh_ips", []))
    doh_dominios = cfg.get("doh_dominios", [])
    if proto == "udp" and dport == 53:
        probes.append(_probe(
            "dns_bypass", "D",
            f"UDP 53 para {dst} — resolução fora do resolver da org",
        ))
    elif dst in doh_ips or (sni and any(sni == h or sni.endswith("." + h) for h in doh_dominios)):
        # DoH público é ruído neste jogo: sinal fraco, nunca isolado.
        probes.append(_probe(
            "doh_publico", "D",
            f"{sni or dst} — DoH de navegador, não do jogo",
        ))

    jitter = evento.get("rtt_ms")
    if isinstance(jitter, (int, float)) and jitter > cfg.get("rtt_max_ms", 400):
        probes.append(_probe("rtt_fora_perfil", "D", f"RTT {jitter} ms"))

    return probes
