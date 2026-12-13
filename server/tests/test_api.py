"""Teste ponta a ponta da API com device sintético.

Rode: python3 server/tests/test_api.py
Não toca rede: webhook vazio, banco em diretório temporário.
"""
from __future__ import annotations

import base64
import hashlib
import json
import os
import sys
import tempfile
import time
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ))

TEMPORARIO = tempfile.mkdtemp(prefix="ffguard-teste-")
os.environ["FFGUARD_DB"] = str(Path(TEMPORARIO) / "teste.db")
os.environ["FFGUARD_PRINTS"] = str(Path(TEMPORARIO) / "prints")
os.environ["FFGUARD_CONCORRENCIA"] = "0"
os.environ["FFGUARD_EVIDENCIAS"] = str(Path(TEMPORARIO) / "evidencias")
os.environ["FFGUARD_TOKEN"] = "token-de-teste"
os.environ["FFGUARD_WEBHOOK"] = ""
os.environ["FFGUARD_ADMIN_PASS"] = "senha"
os.environ["FFGUARD_ZEEK_OBRIGATORIO"] = "0"

from datetime import datetime, timedelta, timezone

from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import ec
from cryptography.hazmat.primitives.asymmetric import ec  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402

import app as api  # noqa: E402
import db  # noqa: E402

JOGADOR = "jogador-teste-0001"
DEVICE = "device-teste-0001"
VIP = "10.66.0.10"
CABECALHOS = {"x-forwarded-for": VIP}

DADOS = bytes((i * 31 + 7) & 0xFF for i in range(220_000))


def chaves():
    privada = ec.generate_private_key(ec.SECP256R1())
    publica = privada.public_key().public_bytes(
        serialization.Encoding.X962, serialization.PublicFormat.UncompressedPoint
    )
    return privada, publica


def assinar(privada, dados: bytes) -> str:
    return base64.b64encode(privada.sign(dados, ec.ECDSA(hashes.SHA256()))).decode()


def manifesto(versao: str = "OB55") -> dict:
    ranges = []
    for i in range(50):
        deslocamento = 1024 + i * 3000
        ranges.append({
            "idx": i,
            "offset": deslocamento,
            "length": 4096,
            "sha256": hashlib.sha256(DADOS[deslocamento:deslocamento + 4096]).hexdigest(),
            "eof_guard": False,
        })
    guardas = []
    for j in range(4):
        deslocamento = 180_000 + j * 4000
        guardas.append({
            "idx": 50 + j,
            "offset": deslocamento,
            "length": 8192,
            "sha256": hashlib.sha256(DADOS[deslocamento:deslocamento + 8192]).hexdigest(),
            "eof_guard": True,
        })
    return {
        "versao": versao,
        "app_version": "1.110.1",
        "bundle": "com.dts.freefireth",
        "team": "98573T3W6L",
        "cdhash_sha1": "d9cf9ae60f2433bf47fe33a29d7122bb1bcc5965",
        "cdhash_sha256_20": "1208f25f6e25499a3a03ccaec74967f97cb89149",
        "sha256": hashlib.sha256(DADOS).hexdigest(),
        "tamanho": len(DADOS),
        "text_fileoff": 0,
        "text_sha256": hashlib.sha256(DADOS).hexdigest(),
        "ranges": ranges,
        "eof_ranges": guardas,
        "origem": "teste",
        "atualizado_em": "2026-12-12T00:00:00Z",
    }


def corpo_veredito(inicio: dict, privada, adulterado: bool = False,
                   extras: list[dict] | None = None) -> tuple[str, str]:
    hashes = []
    for spec in inicio["ranges"]:
        trecho = DADOS[spec["offset"]:spec["offset"] + spec["length"]]
        if adulterado:
            trecho = bytes(len(trecho))
        hashes.append({
            "idx": spec["idx"],
            "sha256": hashlib.sha256(trecho).hexdigest(),
            "bytes": len(trecho),
        })
    corpo = {
        "match_id": inicio["match_id"],
        "nonce": inicio["nonce"],
        "device_id": DEVICE,
        "player_id": JOGADOR,
        "versao": "OB55",
        "ios": "18.3",
        "modelo": "iPhone17,1",
        "maquina": "iPhone17,1",
        "bundle": "com.dts.freefireth",
        "hash_arquivo": "00" * 32 if adulterado else hashlib.sha256(DADOS).hexdigest(),
        "tamanho": len(DADOS),
        "cdhash": "d9cf9ae60f2433bf47fe33a29d7122bb1bcc5965",
        "team": "98573T3W6L",
        "sc_info": True,
        "probes": [
            {"id": "fork_escapou", "family": "B", "state": "ok", "detail": "fork bloqueado"},
        ] + (extras or []),
        "ranges": hashes,
        "apps": ["com.apple.mobilesafari"],
        "ts": 1766000000,
    }
    bruto = json.dumps(corpo, sort_keys=True, separators=(",", ":")).encode()
    b64 = base64.b64encode(bruto).decode()
    return b64, assinar(privada, b64.encode())


def iniciar(cliente: TestClient, privada, publica) -> None:
    db.executar(
        "INSERT OR REPLACE INTO players (id, nome, vip, ativo, criado_em) VALUES (?,?,?,1,?)",
        (JOGADOR, "Jogador Teste", VIP, db.agora()),
    )
    resposta = cliente.post("/api/registrar", json={
        "device_id": DEVICE,
        "player_id": JOGADOR,
        "pubkey": base64.b64encode(publica).decode(),
        "ios": "18.3",
        "modelo": "iPhone17,1",
    })
    assert resposta.status_code == 200, resposta.text

    # Heartbeat assinado: sem assinatura, a fila não abre.
    corpo = {"device_id": DEVICE, "player_id": JOGADOR, "ts": 1766000000}
    b64 = base64.b64encode(
        json.dumps(corpo, sort_keys=True, separators=(",", ":")).encode()
    ).decode()
    resposta = cliente.post("/api/heartbeat", json={
        "device_id": DEVICE, "player_id": JOGADOR, "fp": "abc", "origem": "app",
        "assinatura_horas_restantes": 72,
        "corpo_b64": b64, "sig": assinar(privada, b64.encode()),
    }, headers=CABECALHOS)
    assert resposta.status_code == 200 and resposta.json()["tunel"] is True, resposta.text



def desafiar(cliente: TestClient, privada) -> bool:
    """Pede uma faixa ao servidor e responde com o sha do manifesto local."""
    corpo = {"device_id": DEVICE, "player_id": JOGADOR, "ts": int(time.time())}
    b64 = base64.b64encode(
        json.dumps(corpo, sort_keys=True, separators=(",", ":")).encode()
    ).decode()
    abertura = cliente.post("/api/desafio", json={
        "device_id": DEVICE, "player_id": JOGADOR,
        "corpo_b64": b64, "sig": assinar(privada, b64.encode()),
    }, headers=CABECALHOS)
    if abertura.status_code != 200:
        return False
    dados = abertura.json()
    faixas = manifesto().get("ranges") or []
    faixa = next((f for f in faixas if int(f["idx"]) == int(dados["idx"])), None)
    if not faixa:
        return False
    corpo_r = {"desafio_id": dados["desafio_id"], "device_id": DEVICE,
               "sha256": faixa["sha256"], "ts": int(time.time())}
    b64_r = base64.b64encode(
        json.dumps(corpo_r, sort_keys=True, separators=(",", ":")).encode()
    ).decode()
    resposta = cliente.post("/api/desafio/responder", json={
        "desafio_id": dados["desafio_id"], "device_id": DEVICE,
        "sha256": faixa["sha256"],
        "corpo_b64": b64_r, "sig": assinar(privada, b64_r.encode()),
    }, headers=CABECALHOS)
    return resposta.status_code == 200 and bool(resposta.json().get("ok"))


def admitir(cliente: TestClient, privada, exigir: bool = True):
    """Heartbeat assinado + preflight assinado; devolve o preflight_id."""
    corpo = {"device_id": DEVICE, "player_id": JOGADOR, "ts": int(time.time())}
    b64 = base64.b64encode(
        json.dumps(corpo, sort_keys=True, separators=(",", ":")).encode()
    ).decode()
    cliente.post("/api/heartbeat", json={
        "device_id": DEVICE, "player_id": JOGADOR, "fp": "abc", "origem": "app",
        "assinatura_horas_restantes": 72,
        "corpo_b64": b64, "sig": assinar(privada, b64.encode()),
    }, headers=CABECALHOS)
    desafiar(cliente, privada)
    resposta = cliente.post("/match/preflight", json={
        "player_id": JOGADOR, "device_id": DEVICE, "versao": "OB55",
        "corpo_b64": b64, "sig": assinar(privada, b64.encode()),
    }, headers=CABECALHOS)
    if not exigir:
        return resposta
    assert resposta.status_code == 200, resposta.text
    return resposta.json()["preflight_id"]

def principal() -> int:
    # Política v6.2: risco por chip E por versão; desconhecido erra para o seguro.
    assert api.risco_alto("iPhone12,1", "18.7.1") is True     # A13, faixa JB
    assert api.risco_alto("iPhone11,8", "17.3.1") is True     # A12
    assert api.risco_alto("iPhone12,1", "26.0.1") is True     # A13, iOS 26 estreito
    assert api.risco_alto("iPhone12,1", "18.7.2") is False    # acima da faixa
    assert api.risco_alto("iPhone14,2", "18.3") is False      # A15, risco baixo
    assert api.risco_alto("iPhone13,2", "26.1") is False      # A14, fora da faixa
    assert api.risco_alto("iPhone15,4", "18.0") is False      # A16 atual
    assert api.risco_alto("iPhone14,6", "16.5") is True       # SE3 A15 em 16.5
    assert api.risco_alto("iPad11,2", "17.0") is True         # iPad A13
    assert api.risco_alto("iPad14,3", "16.5") is True         # iPad A16
    assert api.risco_alto("iPhone99,1", "18.0") is True       # desconhecido = seguro
    assert api.familia_chip("iPad11,1") == "A12"
    assert api.familia_chip("iPad14,6") == "A16"
    assert api.familia_chip("iPhone18,1") == "A19"

    privada, publica = chaves()
    with TestClient(api.app) as cliente:
        # 1. saúde e manifesto bootstrap (incompleto de propósito)
        saude = cliente.get("/api/saude").json()
        assert saude["versao_manifesto"] == "OB55", saude
        assert saude["manifesto_completo"] is False

        iniciar(cliente, privada, publica)

        # 3. manifesto sem hash: a admissão recusa
        recusa = admitir(cliente, privada, exigir=False)
        assert recusa.status_code == 409 and "manifesto_incompleto" in recusa.text, recusa.text

        # 4. publica manifesto medido (com token)
        assert cliente.post("/api/manifest", json=manifesto(),
                            headers={"x-token": "token-de-teste"}).status_code == 200
        assert cliente.get("/api/saude").json()["manifesto_completo"] is True

        # 4. sem túnel, o matchmaking é barrado
        resposta = cliente.post("/api/match/start", json={
            "player_id": JOGADOR, "device_id": DEVICE, "versao": "OB55", "amostra_ts": int(time.time()), "preflight_id": admitir(cliente, privada),
        }, headers={"x-forwarded-for": "203.0.113.5"})
        assert resposta.status_code == 409, resposta.text



        # 5. aparelho limpo com manifesto completo: liberada
        inicio = cliente.post("/api/match/start", json={
            "player_id": JOGADOR, "device_id": DEVICE, "versao": "OB55", "amostra_ts": int(time.time()), "preflight_id": admitir(cliente, privada),
        }, headers=CABECALHOS).json()
        assert len(inicio["ranges"]) == 16, inicio
        b64, sig = corpo_veredito(inicio, privada)
        laudo = cliente.post("/api/verdict", json={
            "match_id": inicio["match_id"], "device_id": DEVICE, "body_b64": b64, "sig": sig,
        }).json()
        assert laudo["estado"] == "liberada", laudo
        assert laudo["confidence"] == 0.0, laudo
        # P8: relatório ecoa a tabela inteira
        assert laudo["tabela_pesos"] and len(laudo["tabela_pesos"]) >= 80, laudo.get("pesos_total")
        assert laudo["limiares"]["ban"] > laudo["limiares"]["fila"]

        # 6. replay idempotente: mesmo corpo devolve o mesmo veredito
        repetido = cliente.post("/api/verdict", json={
            "match_id": inicio["match_id"], "device_id": DEVICE, "body_b64": b64, "sig": sig,
        })
        assert repetido.status_code == 200, repetido.text
        assert repetido.json()["estado"] == "liberada", repetido.json()

        # corpo diferente com o mesmo nonce: replay barrado
        adulterado_b64 = b64[:-4] + ("AAAA" if not b64.endswith("AAAA") else "BBBB")
        outro = cliente.post("/api/verdict", json={
            "match_id": inicio["match_id"], "device_id": DEVICE,
            "body_b64": adulterado_b64, "sig": sig,
        })
        assert outro.status_code == 409, outro.text

        # 7. binário modado: ban e W.O.
        inicio = cliente.post("/api/match/start", json={
            "player_id": JOGADOR, "device_id": DEVICE, "versao": "OB55", "amostra_ts": int(time.time()), "preflight_id": admitir(cliente, privada),
        }, headers=CABECALHOS).json()
        b64, sig = corpo_veredito(inicio, privada, adulterado=True)
        laudo = cliente.post("/api/verdict", json={
            "match_id": inicio["match_id"], "device_id": DEVICE, "body_b64": b64, "sig": sig,
        }).json()
        assert laudo["estado"] == "banido", laudo
        assert laudo["confidence"] >= 0.85, laudo
        linha = db.um("SELECT estado, wo FROM matches WHERE id = ?", (inicio["match_id"],))
        assert linha["estado"] == "encerrada" and linha["wo"] == 1, dict(linha)
        assert db.um("SELECT carteira_travada FROM players WHERE id = ?", (JOGADOR,))[0] == 1

        # 8. assinatura de outra chave: banido por assinatura_invalida
        inicio = cliente.post("/api/match/start", json={
            "player_id": JOGADOR, "device_id": DEVICE, "versao": "OB55", "amostra_ts": int(time.time()), "preflight_id": admitir(cliente, privada),
        }, headers=CABECALHOS).json()
        intrusa, _ = chaves()
        b64, sig = corpo_veredito(inicio, intrusa)
        laudo = cliente.post("/api/verdict", json={
            "match_id": inicio["match_id"], "device_id": DEVICE, "body_b64": b64, "sig": sig,
        }).json()
        assert laudo["motivo"] == "assinatura_invalida", laudo

        # 9. contestação trava a carteira
        resposta = cliente.post("/api/appeal", json={
            "match_id": inicio["match_id"], "texto": "quero revisão",
        })
        assert resposta.status_code == 200, resposta.text

        # 10. evento de rede privada escala a partida em checagem
        inicio = cliente.post("/api/match/start", json={
            "player_id": JOGADOR, "device_id": DEVICE, "versao": "OB55", "amostra_ts": int(time.time()), "preflight_id": admitir(cliente, privada),
        }, headers=CABECALHOS).json()
        evento = cliente.post("/api/net/event", json={
            "vip": VIP, "proto": "tcp", "dst": "192.168.0.10", "dport": 8888,
        }, headers={"x-token": "token-de-teste"})
        assert evento.status_code == 200, evento.text
        assert "destino_privado" in evento.json()["probes"], evento.json()

        # 11. tier mobile + mouse externo + AssistiveTouch → W.O. declarado
        inicio = cliente.post("/api/match/start", json={
            "player_id": JOGADOR, "device_id": DEVICE, "versao": "OB55", "amostra_ts": int(time.time()), "preflight_id": admitir(cliente, privada), "tier": "mobile",
        }, headers=CABECALHOS).json()
        b64, sig = corpo_veredito(inicio, privada, extras=[
            {"id": "mouse_externo", "family": "periferico_externo",
             "state": "suspeito", "detail": "GCMouse"},
            {"id": "assistivetouch_ativo", "family": "periferico_externo",
             "state": "suspeito", "detail": "AssistiveTouch"},
        ])
        laudo = cliente.post("/api/verdict", json={
            "match_id": inicio["match_id"], "device_id": DEVICE, "body_b64": b64, "sig": sig,
        }).json()
        assert laudo["estado"] == "w_o_externo", laudo
        linha = db.um("SELECT wo, decisao FROM matches WHERE id = ?", (inicio["match_id"],))
        assert linha["wo"] == 1 and linha["decisao"] == "w_o_externo", dict(linha)

        # 12. P2: amostra até 300 s é aceita; acima disso é 409 skew
        aceita = cliente.post("/api/match/start", json={
            "player_id": JOGADOR, "device_id": DEVICE, "versao": "OB55",
            "amostra_ts": int(time.time()) - 120, "preflight_id": admitir(cliente, privada),
        }, headers=CABECALHOS)
        assert aceita.status_code == 200, aceita.text

        desvio = cliente.post("/api/match/start", json={
            "player_id": JOGADOR, "device_id": DEVICE, "versao": "OB55",
            "amostra_ts": int(time.time()) - 400, "preflight_id": admitir(cliente, privada),
        }, headers=CABECALHOS)
        assert desvio.status_code == 409 and "skew" in desvio.text, desvio.text

        # 12b. fallback: partida sem heartbeat por 3 min fecha como sem_amostra_final
        velho = (datetime.now(timezone.utc) - timedelta(minutes=30)).isoformat(timespec="seconds")
        db.executar(
            "INSERT INTO matches (id, player_id, device_id, estado, nonce, criado_em, atualizado_em)"
            " VALUES ('velha', ?, ?, 'em_checagem', 'n', ?, ?)",
            (JOGADOR, DEVICE, velho, velho),
        )
        cliente.post("/api/heartbeat", json={
            "device_id": DEVICE, "player_id": JOGADOR, "fp": "abc", "origem": "app",
            "corpo_b64": b64, "sig": assinar(privada, b64.encode()),
        }, headers=CABECALHOS)
        linha = db.um("SELECT decisao, wo FROM matches WHERE id = 'velha'")
        assert linha["decisao"] == "sem_amostra_final" and linha["wo"] == 0, dict(linha)

        # 13. reamostragem final é a autoridade: aparelho limpo continua liberada
        inicio = cliente.post("/api/match/start", json={
            "player_id": JOGADOR, "device_id": DEVICE, "versao": "OB55",
            "amostra_ts": int(time.time()), "preflight_id": admitir(cliente, privada),
        }, headers=CABECALHOS).json()
        b64, sig = corpo_veredito(inicio, privada)
        cliente.post("/api/verdict", json={
            "match_id": inicio["match_id"], "device_id": DEVICE, "body_b64": b64, "sig": sig,
        })
        fim = cliente.post("/api/match/end", json={
            "match_id": inicio["match_id"], "device_id": DEVICE,
            "amostra_ts": int(time.time()), "preflight_id": admitir(cliente, privada), "probes": [], "eventos_tela": [],
        })
        assert fim.status_code == 200, fim.text
        assert fim.json()["estado"] in ("liberada", "em_checagem"), fim.json()
        assert db.um("SELECT 1 AS x FROM probes WHERE match_id = ? AND probe_id = 'replay_ausente'",
                     (inicio["match_id"],)), "sem replay_id deve marcar replay_ausente"

        # 12. painel lista as partidas
        assert cliente.get("/admin/api/partidas", auth=("admin", "senha")).status_code == 200
        assert cliente.get("/admin/api/partidas").status_code == 401

    print("ok 13 cenários de API (registro, túnel, manifesto, veredito, replay, W.O., "
          "classe externa, rede, painel)")
    return 0


if __name__ == "__main__":
    raise SystemExit(principal())
