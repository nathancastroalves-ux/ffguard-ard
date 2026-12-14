"""Moon Guard — API, motor de veredito, webhook e painel.

Toda decisão nasce aqui. O cliente só manda medição assinada; o servidor recalcula
hash de arquivo, ranges, versão, IP, JA4 e identidade.
"""
from __future__ import annotations

import base64
import gzip
import html
import hashlib
import random
import hmac
import ipaddress
import json
import os
import re
import secrets
import time
import uuid
import zipfile
from contextlib import asynccontextmanager
from datetime import datetime, timedelta, timezone
from pathlib import Path

from fastapi import BackgroundTasks, Depends, FastAPI, Form, HTTPException, Request, UploadFile
from fastapi.responses import FileResponse, HTMLResponse
from fastapi.security import HTTPBasic, HTTPBasicCredentials
from pydantic import BaseModel, ConfigDict

import appattest
import db
import discord
import higiene
import netrules
import perifericos
import scoring

RAIZ = Path(__file__).parent
POOL = ipaddress.ip_network(os.environ.get("FFGUARD_POOL", "10.66.0.0/16"))
TOKEN = os.environ.get("FFGUARD_TOKEN", "")
WEBHOOK_PADRAO = os.environ.get("FFGUARD_WEBHOOK", "")
ADMIN_USER = os.environ.get("FFGUARD_ADMIN_USER", "admin")
ADMIN_PASS = os.environ.get("FFGUARD_ADMIN_PASS", "")
PRINTS = Path(os.environ.get("FFGUARD_PRINTS", "/var/lib/ffguard/prints"))
EVIDENCIAS = Path(os.environ.get("FFGUARD_EVIDENCIAS", "/var/lib/ffguard/evidencias"))
URL_PUBLICA = os.environ.get("FFGUARD_URL_PUBLICA", "").rstrip("/")
ZEEK_OBRIGATORIO = os.environ.get("FFGUARD_ZEEK_OBRIGATORIO", "1") == "1"
MANUTENCAO = os.environ.get("FFGUARD_MANUTENCAO", "0") == "1"
ZEEK_MAX_IDADE_S = 60
NONCE_TTL_S = 900
RTT_MAX_MS = float(os.environ.get("FFGUARD_RTT_MAX", "250"))
GRACA_VERSAO_H = 72
CARENCIA_H = float(os.environ.get("FFGUARD_CARENCIA_H", "48"))
CARENCIA_ATE = os.environ.get("FFGUARD_CARENCIA_ATE", "")
DIAG_TOKEN = os.environ.get("FFGUARD_DIAG_TOKEN", "")
INICIO_PROCESSO = time.time()


def em_carencia() -> bool:
    """A2: carência é data de corte global, não idade por dispositivo."""
    if not CARENCIA_ATE:
        return False
    try:
        return datetime.now(timezone.utc) < datetime.fromisoformat(CARENCIA_ATE)
    except ValueError:
        return False

JANELA_HEARTBEAT_S = 45
RANGES_POR_PARTIDA = 12
RANGES_EOF = 4
ESTADOS_ATIVOS = ("aguardando", "em_checagem", "liberada")


@asynccontextmanager
async def ciclo(_: FastAPI):
    db.iniciar()
    _migrar_colunas()
    semear_manifesto()
    semear_bundles()
    PRINTS.mkdir(parents=True, exist_ok=True)
    EVIDENCIAS.mkdir(parents=True, exist_ok=True)
    _limpar_prints()
    yield


def _limpar_prints(dias: int = 7) -> None:
    """Descarte: print não é arquivo eterno; 7 dias cobrem a janela de contestação curta."""
    limite = time.time() - dias * 86400
    if not PRINTS.exists():
        return
    for arquivo in PRINTS.glob("*.jpg"):
        try:
            if arquivo.stat().st_mtime < limite:
                arquivo.unlink()
        except OSError:
            continue


app = FastAPI(title="Moon Guard", version="1.0.0", lifespan=ciclo, docs_url=None, redoc_url=None)


# --------------------------------------------------------------------------- util
def ip_cliente(request: Request) -> str:
    encaminhado = request.headers.get("x-forwarded-for", "")
    if encaminhado:
        return encaminhado.split(",")[0].strip()
    return request.client.host if request.client else "0.0.0.0"


def no_tunel(ip: str) -> bool:
    try:
        return ipaddress.ip_address(ip) in POOL
    except ValueError:
        return False


def recente(iso: str | None, segundos: int) -> bool:
    if not iso:
        return False
    try:
        quando = datetime.fromisoformat(iso)
    except ValueError:
        return False
    return (datetime.now(timezone.utc) - quando).total_seconds() <= segundos


def manifesto_atual() -> dict | None:
    linha = db.um("SELECT payload FROM manifests ORDER BY criado_em DESC LIMIT 1")
    return json.loads(linha["payload"]) if linha else None


def manifesto_da(versao: str) -> dict | None:
    linha = db.um("SELECT payload FROM manifests WHERE versao = ?", (versao,))
    return json.loads(linha["payload"]) if linha else None


BUNDLES_PADRAO = [
    ("com.kdt.livecontainer", "LiveContainer: roda app sem instalar e injeta tweaks"),
    ("com.iosgods.igamegod", "iGameGod: editor de memória"),
    ("com.opa334.trollstore", "TrollStore: assinatura CoreTrust"),
    ("com.trollstore", "TrollStore: assinatura CoreTrust"),
    ("com.esign.esign", "ESIGN: reassinatura de IPA"),
    ("com.feather.app", "Feather: reassinatura de IPA"),
    ("com.scarlet.app", "Scarlet: reassinatura de IPA"),
]


def _migrar_colunas() -> None:
    """ALTER TABLE idempotente para bancos criados antes de cada patch."""
    colunas = [
        ("matches", "capacidade_memoria", "TEXT"),
        ("matches", "origem_guard", "TEXT"),
        ("matches", "via_guard", "INTEGER NOT NULL DEFAULT 0"),
        ("matches", "formato", "TEXT DEFAULT '1x1'"),
        ("matches", "grupo", "TEXT"),
        ("matches", "equipe", "TEXT"),
        ("matches", "suspensa_ate", "TEXT"),
        ("matches", "motivo_suspensao", "TEXT"),
        ("devices", "assinatura_horas", "REAL"),
        ("devices", "first_seen_version", "TEXT"),
        ("heartbeats", "traced", "INTEGER NOT NULL DEFAULT 0"),
        ("probe_config", "coorte", "INTEGER NOT NULL DEFAULT 0"),
    ]
    for tabela, coluna, tipo in colunas:
        try:
            db.executar(f"ALTER TABLE {tabela} ADD COLUMN {coluna} {tipo}")
        except Exception:
            pass


def semear_bundles() -> None:
    for bundle_id, motivo in BUNDLES_PADRAO:
        db.executar(
            "INSERT OR IGNORE INTO bundles_proibidos (bundle_id, motivo, criado_em)"
            " VALUES (?,?,?)",
            (bundle_id, motivo, db.agora()),
        )


def semear_manifesto() -> None:
    if db.um("SELECT versao FROM manifests LIMIT 1"):
        return
    bruto = json.loads((RAIZ / "data" / "manifest_bootstrap.json").read_text(encoding="utf-8"))
    db.executar(
        "INSERT OR REPLACE INTO manifests (versao, payload, criado_em) VALUES (?,?,?)",
        (bruto["versao"], json.dumps(bruto), db.agora()),
    )


def probe(pid: str, family: str, state: str, detail: str) -> dict:
    return {"id": pid, "family": family, "state": state, "detail": detail}


def _numeros(versao: str) -> list[int]:
    return [int(parte) for parte in re.findall(r"\d+", versao or "")]


def versao_maior(nova: str, base: str) -> bool:
    """OB nova instalada antes do manifesto: fila manual, nunca ban."""
    a, b = _numeros(nova), _numeros(base)
    return bool(a) and bool(b) and a > b


def versao_menor(nova: str, base: str) -> bool:
    a, b = _numeros(nova), _numeros(base)
    return bool(a) and bool(b) and a < b


FAMILIA_EXATA = {
    "iPad11,1": "A12", "iPad11,3": "A12", "iPad11,6": "A12", "iPad11,7": "A12",
    "iPad11,2": "A13", "iPad11,4": "A13", "iPad11,8": "A13", "iPad12,1": "A13", "iPad12,2": "A13",
    "iPad13,18": "A14", "iPad13,19": "A14",
    "iPad14,1": "A15", "iPad14,2": "A15",
    "iPad14,3": "A16", "iPad14,4": "A16", "iPad14,5": "A16", "iPad14,6": "A16",
}

FAMILIA_PREFIXO = {
    "iPhone11": "A12", "iPhone12": "A13", "iPhone13": "A14", "iPhone14": "A15",
    "iPhone15": "A16", "iPhone16": "A17", "iPhone17": "A18", "iPhone18": "A19",
    "iPad8": "A12",
}


def familia_chip(maquina: str | None) -> str:
    alvo = (maquina or "").strip()
    if alvo in FAMILIA_EXATA:
        return FAMILIA_EXATA[alvo]
    for prefixo, familia in FAMILIA_PREFIXO.items():
        if alvo.startswith(prefixo):
            return familia
    if alvo.startswith("Mac"):
        return "M"
    return "desconhecido"


def _tres(versao: str) -> tuple[int, int, int]:
    partes = _numeros(versao)[:3]
    while len(partes) < 3:
        partes.append(0)
    return (partes[0], partes[1], partes[2])


def risco_alto(maquina: str | None, ios: str | None) -> bool:
    """Política v6.2: por chip E por versão. Desconhecido erra para o lado seguro."""
    chip = familia_chip(maquina)
    if chip == "desconhecido":
        print(f"[risco] chip_desconhecido: {maquina!r} — tratando como risco alto", flush=True)
        return True

    alvo = _tres(ios or "")
    if alvo == (0, 0, 0):
        return False

    # Qualquer A12-A17 ou M1/M2 até 17.3.1 é jailbreakável hoje.
    if chip in ("A12", "A13", "A14", "A15", "A16", "A17", "M") and alvo <= (17, 3, 1):
        return True

    # A12/A13 recebem iOS 18; 26.0.x é só A13 (cfw.guide, 13/12/2026).
    if chip in ("A12", "A13") and alvo <= (18, 7, 1):
        return True
    if chip == "A13" and alvo in ((26, 0, 0), (26, 0, 1)):
        return True

    return False


def idade_manifesto_horas(versao: str) -> float | None:
    linha = db.um("SELECT criado_em FROM manifests WHERE versao = ?", (versao,))
    if not linha or not linha["criado_em"]:
        return None
    try:
        quando = datetime.fromisoformat(linha["criado_em"])
    except ValueError:
        return None
    return (datetime.now(timezone.utc) - quando).total_seconds() / 3600


def zeek_vivo() -> bool:
    linha = db.um("SELECT visto_em FROM servico_saude WHERE nome = 'zeek'")
    return bool(linha and recente(linha["visto_em"], ZEEK_MAX_IDADE_S))


def amostra_valida(ts) -> str | None:
    """P2: 409 só acima de 300 s. O servidor carimba `recebido_em` ele mesmo, então
    o relógio do cliente não decide frescor — só alimenta `relogio_alterado`."""
    recebido = time.time()
    try:
        quando = int(ts)
    except (TypeError, ValueError):
        return "amostra_velha"
    if quando <= 0:
        return "amostra_velha"
    if abs(recebido - quando) > 300:
        return "skew: relógio do aparelho fora por mais de 300 s"
    return None


def flick_liberado() -> bool:
    """Flick só vira gatilho depois de 30 partidas medidas — antes é contexto."""
    linha = db.um("SELECT COUNT(*) AS n FROM probes WHERE probe_id = 'flick_sobrenatural'")
    return bool(linha and linha["n"] >= 30)


def fechar_partidas_vencidas() -> int:
    """Fallback: 25 min de partida ou 3 min sem heartbeat → sem_amostra_final, manual."""
    agora = datetime.now(timezone.utc)
    fechadas = 0
    for partida in db.consultar("SELECT * FROM matches WHERE estado = 'em_checagem'"):
        try:
            criado = datetime.fromisoformat(partida["criado_em"])
        except ValueError:
            continue
        idade = (agora - criado).total_seconds()
        ultimo = db.um(
            "SELECT criado_em FROM heartbeats WHERE device_id = ? ORDER BY id DESC LIMIT 1",
            (partida["device_id"],),
        )
        try:
            sem_hb = (agora - datetime.fromisoformat(ultimo["criado_em"])).total_seconds() if ultimo else 10 ** 9
        except (ValueError, TypeError):
            sem_hb = 10 ** 9
        if idade < 25 * 60 and sem_hb < 90:
            continue
        if partida["via_guard"] and sem_hb >= 90:
            db.executar(
                "UPDATE matches SET estado='encerrada', wo=1, decisao='wo_guard_fechado',"
                " motivo=?, atualizado_em=? WHERE id=?",
                (f"guard fechado por {int(sem_hb)} s durante a partida — W.O.",
                 db.agora(), partida["id"]),
            )
            fechadas += 1
            continue
        # G3: guard morto no início reinicia a partida; depois do minuto 3 é manual.
        if sem_hb >= 90 and idade < 180:
            db.executar(
                "UPDATE matches SET estado='cancelada', decisao='reinicio_obrigatorio', wo=0,"
                " motivo=?, atualizado_em=? WHERE id=?",
                (f"guard sem heartbeat por {int(sem_hb)} s antes do minuto 3 — partida anulada"
                 " e reaberta, sem W.O.", db.agora(), partida["id"]),
            )
            fechadas += 1
            continue
        db.executar(
            "UPDATE matches SET estado='encerrada', decisao='sem_amostra_final', wo=0,"
            " motivo=?, atualizado_em=? WHERE id=?",
            (f"auto-encerrada: {int(idade)} s de partida, {int(min(sem_hb, 99999))} s sem heartbeat"
             " — sem reamostragem final, decide o árbitro",
             db.agora(), partida["id"]),
        )
        db.executar("UPDATE players SET carteira_travada = 1 WHERE id = ?",
                    (partida["player_id"],))
        fechadas += 1
    return fechadas


def verificar_assinatura(pub_b64: str, dados: bytes, sig_b64: str) -> bool:
    try:
        from cryptography.exceptions import InvalidSignature
        from cryptography.hazmat.primitives import hashes
        from cryptography.hazmat.primitives.asymmetric import ec

        ponto = base64.b64decode(pub_b64, validate=True)
        chave = ec.EllipticCurvePublicKey.from_encoded_point(ec.SECP256R1(), ponto)
        assinatura = base64.b64decode(sig_b64, validate=True)
        chave.verify(assinatura, dados, ec.ECDSA(hashes.SHA256()))
        return True
    except InvalidSignature:
        return False
    except Exception:
        return False


def webhook_de(player_id: str) -> str:
    linha = db.um("SELECT discord_webhook FROM players WHERE id = ?", (player_id,))
    if linha and linha["discord_webhook"]:
        return linha["discord_webhook"]
    return WEBHOOK_PADRAO


def exigir_token(request: Request) -> None:
    enviado = request.headers.get("x-token", "")
    if not TOKEN or not hmac.compare_digest(enviado, TOKEN):
        raise HTTPException(401, "token inválido")


security = HTTPBasic()

# Rate limit simples por IP: janela deslizante de 60 s.
JANELA_S = 60
LIMITE_REQ = 120
_acessos: dict[str, list[float]] = {}

# A5: cobertura de bancada por teste. Probe fora daqui aparece como "sem_teste".
COBERTURA_BANCADA = {
    "T1": ["cdhash_divergente", "hash_arquivo_divergente", "range_divergente",
           "range_curto", "sc_info_ausente", "bundle_ausente",
           "codedirectory_ausente", "uuid_divergente", "cryptid_divergente",
           "cryptid_unity_divergente", "macho_ilegivel"],
    "T3": ["hash_arquivo_divergente", "range_divergente", "codedirectory_ausente"],
    "T4": ["fork_escapou", "hide_jailbreak_suspeito", "var_jb_presente",
           "scheme_jb_2mais", "dylib_injetada"],
    "T5": ["frida_export", "frida_thread", "porta_27042"],
    "T6": ["destino_privado"],
    "T7": ["tunel_caido_em_partida", "saida_fora_do_tunel"],
    "T8": ["saida_fora_do_tunel"],
    "T10": ["mouse_externo", "teclado_externo", "controle_externo", "segunda_tela",
            "tela_capturada", "assistivetouch_ativo", "switch_control", "mobilador",
            "mobilador_print", "aimbot_por_cabo", "segunda_tela_cabo",
            "segunda_tela_airplay", "externo_provavel", "declaracao_falsa",
            "tela_mudou_na_partida", "controle_e_mouse"],
    "T11": ["boot_recente", "boot_recente_contexto", "relogio_alterado",
            "usb_host_ncm", "usb_host_confiavel", "usb_pc_conectado",
            "ff_reinstalado", "ff_instalado_ha_min", "ac_recem_instalado"],
}
_TESTADOS = {probe for lista in COBERTURA_BANCADA.values() for probe in lista}


def limitar(request: Request, limite: int = LIMITE_REQ) -> None:
    ip = ip_cliente(request)
    agora = time.monotonic()
    marcas = [m for m in _acessos.get(ip, []) if agora - m < JANELA_S]
    if len(marcas) >= limite:
        raise HTTPException(429, "rate limit: muitas requisições por minuto")
    marcas.append(agora)
    _acessos[ip] = marcas


def exigir_admin(credenciais: HTTPBasicCredentials = Depends(security)) -> str:
    if not ADMIN_PASS:
        raise HTTPException(503, "admin desativado: defina FFGUARD_ADMIN_PASS")
    ok_usuario = hmac.compare_digest(credenciais.username, ADMIN_USER)
    ok_senha = hmac.compare_digest(credenciais.password, ADMIN_PASS)
    if not (ok_usuario and ok_senha):
        raise HTTPException(401, "credenciais inválidas", headers={"WWW-Authenticate": "Basic"})
    return credenciais.username


# --------------------------------------------------------------------------- modelos
class RegistroIn(BaseModel):
    device_id: str
    player_id: str | None = None
    pubkey: str
    ios: str | None = None
    modelo: str | None = None
    fp: str | None = None
    first_seen_bundle: int | None = None
    first_seen_version: str | None = None
    model_config = ConfigDict(extra="ignore")


class HeartbeatIn(BaseModel):
    device_id: str
    player_id: str | None = None
    fp: str | None = None
    modelo: str | None = None
    origem: str = "pwa"
    rtt_ms: float | None = None
    relogio_ms: int | None = None
    assinatura_horas_restantes: float | None = None
    guard_cdhash: str | None = None
    traced: bool = False
    corpo_b64: str | None = None
    sig: str | None = None
    model_config = ConfigDict(extra="ignore")


class DesafioIn(BaseModel):
    device_id: str
    player_id: str | None = None
    corpo_b64: str | None = None
    sig: str | None = None


class RespostaDesafioIn(BaseModel):
    desafio_id: str
    device_id: str
    sha256: str
    corpo_b64: str | None = None
    sig: str | None = None


class FilaIn(BaseModel):
    device_id: str
    player_id: str | None = None


class PreflightIn(BaseModel):
    player_id: str
    device_id: str
    versao: str
    corpo_b64: str | None = None
    sig: str | None = None


def _admissao(corpo: PreflightIn) -> dict:
    """G1: checagens da pré-partida. Devolve diagnóstico; nunca cria partida."""
    motivos: list[str] = []
    if not corpo.sig or not corpo.corpo_b64:
        raise HTTPException(401, "preflight exige corpo assinado")
    dispositivo = db.um("SELECT * FROM devices WHERE device_id = ?", (corpo.device_id,))
    if not dispositivo or not dispositivo["pubkey"]:
        raise HTTPException(401, "device sem chave registrada")
    if not verificar_assinatura(dispositivo["pubkey"], corpo.corpo_b64.encode(), corpo.sig):
        raise HTTPException(401, "assinatura do preflight inválida")

    ultimo = db.um(
        "SELECT criado_em, tunel, assinado, origem FROM heartbeats"
        " WHERE device_id = ? ORDER BY id DESC LIMIT 1",
        (corpo.device_id,),
    )
    if not ultimo or not recente(ultimo["criado_em"], 10) or not ultimo["tunel"]:
        motivos.append("heartbeat_recente: sem heartbeat de túnel nos últimos 10 s")
    if not ultimo or not ultimo["assinado"] or (ultimo["origem"] or "") != "app":
        motivos.append("guard_vivo: heartbeat precisa ser assinado pelo app")
    if not dispositivo["assinatura_horas"]:
        motivos.append("perfil_desconhecido: app não informou validade da assinatura")
    elif dispositivo["assinatura_horas"] is not None and dispositivo["assinatura_horas"] < 2:
        motivos.append(
            f"perfil_vencendo: {dispositivo['assinatura_horas']:.1f} h de assinatura"
        )

    manifesto = manifesto_atual()
    if not manifesto or not manifesto.get("sha256"):
        motivos.append("manifesto_incompleto: rode o cron de hashes")
    elif corpo.versao != manifesto["versao"]:
        motivos.append(f"versao_invalida: {corpo.versao} != {manifesto['versao']}")

    return {"motivos": motivos, "device": dict(dispositivo)}


def _exigir_assinatura(device_id: str, corpo_b64: str | None, sig: str | None,
                       texto: str) -> None:
    if not corpo_b64 or not sig:
        raise HTTPException(401, f"{texto} exige corpo assinado")
    dispositivo = db.um("SELECT pubkey FROM devices WHERE device_id = ?", (device_id,))
    if not dispositivo or not dispositivo["pubkey"]:
        raise HTTPException(401, "device sem chave registrada")
    if not verificar_assinatura(dispositivo["pubkey"], corpo_b64.encode(), sig):
        raise HTTPException(401, f"assinatura do {texto} invÃ¡lida")


@app.post("/api/desafio")
def abrir_desafio(corpo: DesafioIn, request: Request) -> dict:
    """Servidor escolhe uma faixa do manifesto; o app prova que lÃª o arquivo."""
    limitar(request)
    _exigir_assinatura(corpo.device_id, corpo.corpo_b64, corpo.sig, "desafio")
    manifesto = manifesto_atual()
    faixas = (manifesto or {}).get("ranges") or []
    if not faixas:
        raise HTTPException(409, "manifesto_incompleto: rode o cron de hashes")
    escolhida = random.choice(faixas)
    identificador = uuid.uuid4().hex[:16]
    db.executar(
        "INSERT INTO desafios (id, device_id, idx, offset, length, criado_em)"
        " VALUES (?,?,?,?,?,?)",
        (identificador, corpo.device_id, int(escolhida["idx"]),
         int(escolhida["offset"]), int(escolhida["length"]), db.agora()),
    )
    return {"desafio_id": identificador, "idx": int(escolhida["idx"]),
            "offset": int(escolhida["offset"]), "length": int(escolhida["length"]),
            "expira_s": 120}


@app.post("/api/desafio/responder")
def responder_desafio(corpo: RespostaDesafioIn, request: Request) -> dict:
    limitar(request)
    _exigir_assinatura(corpo.device_id, corpo.corpo_b64, corpo.sig, "desafio")
    linha = db.um("SELECT * FROM desafios WHERE id = ?", (corpo.desafio_id,))
    if not linha:
        raise HTTPException(404, "desafio inexistente")
    if linha["device_id"] != corpo.device_id:
        raise HTTPException(403, "desafio de outro aparelho")
    if linha["respondido_em"]:
        raise HTTPException(409, "desafio jÃ¡ respondido")
    if not recente(linha["criado_em"], 120):
        raise HTTPException(409, "desafio expirado")

    manifesto = manifesto_atual() or {}
    faixa = next((f for f in (manifesto.get("ranges") or [])
                  if int(f["idx"]) == int(linha["idx"])), None)
    if not faixa:
        raise HTTPException(409, "manifesto sem a faixa do desafio")
    ok = hmac.compare_digest(str(corpo.sha256).lower(), str(faixa["sha256"]).lower())
    db.executar("UPDATE desafios SET respondido_em = ?, respondido_ok = ? WHERE id = ?",
                (db.agora(), 1 if ok else 0, corpo.desafio_id))
    return {"ok": ok, "idx": int(linha["idx"])}


@app.post("/match/preflight")
def preflight(corpo: PreflightIn, request: Request) -> dict:
    limitar(request)
    laudo = _admissao(corpo)
    if laudo["motivos"]:
        raise HTTPException(409, "; ".join(laudo["motivos"]))

    permitidos_guard = {x.strip().upper() for x in
                        os.environ.get("FFGUARD_GUARD_CDHASHES", "").split(",") if x.strip()}
    if permitidos_guard:
        registrado = db.um("SELECT cdhash FROM guard_hashes WHERE device_id = ?",
                           (corpo.device_id,))
        if not registrado or registrado["cdhash"].upper() not in permitidos_guard:
            raise HTTPException(409, "guard_alterado: build do guard fora da lista")

    heartbeats = db.consultar(
        "SELECT device_id, criado_em FROM heartbeats WHERE player_id = ?"
        " ORDER BY id DESC LIMIT 20",
        (corpo.player_id,),
    )
    recentes = {h["device_id"] for h in heartbeats if recente(h["criado_em"], 120)}
    if len(recentes) > 1:
        raise HTTPException(
            409,
            "aparelho_concorrente: dois aparelhos com heartbeat nos últimos 120 s",
        )

    desafio = db.um(
        "SELECT * FROM desafios WHERE device_id = ? ORDER BY criado_em DESC LIMIT 1",
        (corpo.device_id,),
    )
    if not desafio or not recente(desafio["criado_em"], 300):
        raise HTTPException(409, "desafio_ausente: peÃ§a o desafio de offset")
    if desafio["respondido_ok"] != 1:
        raise HTTPException(409, "desafio_divergente: refaÃ§a o desafio")

    identificador = uuid.uuid4().hex[:16]
    db.executar(
        "INSERT INTO preflights (id, player_id, device_id, ip, versao, horas_perfil, criado_em)"
        " VALUES (?,?,?,?,?,?,?)",
        (identificador, corpo.player_id, corpo.device_id, ip_cliente(request),
         corpo.versao, laudo["device"].get("assinatura_horas"), db.agora()),
    )
    return {"preflight_id": identificador, "ttl_s": 300}


def _preflight_valido(identificador: str, player_id: str, device_id: str) -> str | None:
    linha = db.um("SELECT * FROM preflights WHERE id = ?", (identificador,))
    if not linha:
        return "preflight_ausente: faça a pré-partida"
    if linha["usado"]:
        return "preflight_usado: refaça a pré-partida"
    if not recente(linha["criado_em"], 300):
        return "preflight_expirado: refaça a pré-partida"
    if linha["player_id"] != player_id:
        return "preflight_de_outro_jogador"
    if linha["device_id"] != device_id:
        return "preflight_de_outro_aparelho"
    return None


class StartIn(BaseModel):
    player_id: str
    device_id: str
    versao: str
    tier: str = "mobile"
    declaracao: str = "mobile"
    amostra_ts: int = 0
    preflight_id: str = ""
    boot_uptime_min: float | None = None
    bundle_idade_min: float | None = None
    ac_idade_min: float | None = None
    first_seen_bundle: int | None = None
    first_seen_version: str | None = None
    permitidos: list[str] = []
    capacidade_memoria: str = "impossivel"
    via_guard: bool = False
    origem_guard: str = "appstore"


class FimIn(BaseModel):
    match_id: str
    device_id: str
    amostra_ts: int = 0
    probes: list[dict] = []
    eventos_tela: list[dict] = []
    devmode_incerto: bool = False
    replay_id: str | None = None
    boot_uptime_min: float | None = None
    perfil_expirado: bool = False
    duracao_ms: int | None = None


class AppealIn(BaseModel):
    match_id: str
    texto: str
    hash_relatorio: str | None = None


# --------------------------------------------------------------------------- saúde
@app.get("/api/bundles")
def bundles_publicos() -> dict:
    linhas = db.consultar("SELECT bundle_id FROM bundles_proibidos ORDER BY bundle_id")
    return {"ids": [l["bundle_id"] for l in linhas]}


@app.get("/api/manifesto")
def manifesto_publico() -> dict:
    """Hash público do build: é contra ele que o T1 compara o cdhash."""
    atual = manifesto_atual()
    if not atual:
        return {"completo": False}
    return {
        "completo": bool(atual.get("sha256")),
        "versao": atual.get("versao"),
        "sha256": atual.get("sha256"),
        "tamanho": atual.get("tamanho"),
        "cdhash_sha1": atual.get("cdhash_sha1"),
        "cdhash_sha256_20": atual.get("cdhash_sha256_20"),
    }


@app.get("/api/saude")
def saude() -> dict:
    manifesto = manifesto_atual()
    idade_horas = None
    if manifesto:
        linha = db.um("SELECT criado_em FROM manifests WHERE versao = ?", (manifesto["versao"],))
        if linha and linha["criado_em"]:
            try:
                quando = datetime.fromisoformat(linha["criado_em"])
                idade_horas = round(
                    (datetime.now(timezone.utc) - quando).total_seconds() / 3600, 1
                )
            except ValueError:
                idade_horas = None
    return {
        "ok": True,
        "versao_manifesto": manifesto["versao"] if manifesto else None,
        "manifesto_completo": bool(manifesto and manifesto.get("sha256")),
        "manifest_idade_horas": idade_horas,
        "manifest_vencido": bool(idade_horas is not None and idade_horas > 36),
        "pool": str(POOL),
        "agora": db.agora(),
    }


# --------------------------------------------------------------------------- registro
@app.post("/api/registrar")
def registrar(corpo: RegistroIn) -> dict:
    try:
        ponto = base64.b64decode(corpo.pubkey, validate=True)
    except Exception:
        raise HTTPException(400, "pubkey não é base64")
    if len(ponto) != 65 or ponto[0] != 0x04:
        raise HTTPException(400, "pubkey precisa ser P-256 não comprimida (65 bytes, 0x04)")

    existente = db.um("SELECT pubkey FROM devices WHERE device_id = ?", (corpo.device_id,))
    if existente and existente["pubkey"] and existente["pubkey"] != corpo.pubkey:
        raise HTTPException(409, "device já registrado com outra chave")

    agora = db.agora()
    db.executar(
        """INSERT INTO devices (device_id, player_id, pubkey, ios, modelo, fp,
                                first_seen_bundle, first_seen_version, criado_em, ultimo_visto)
           VALUES (?,?,?,?,?,?,?,?,?,?)
           ON CONFLICT(device_id) DO UPDATE SET
             pubkey = excluded.pubkey,
             ios = excluded.ios,
             modelo = excluded.modelo,
             fp = COALESCE(excluded.fp, devices.fp),
             first_seen_bundle = COALESCE(devices.first_seen_bundle, excluded.first_seen_bundle),
             first_seen_version = COALESCE(devices.first_seen_version, excluded.first_seen_version),
             ultimo_visto = excluded.ultimo_visto,
             player_id = COALESCE(excluded.player_id, devices.player_id)""",
        (corpo.device_id, corpo.player_id, corpo.pubkey, corpo.ios, corpo.modelo,
         corpo.fp, corpo.first_seen_bundle, corpo.first_seen_version, agora, agora),
    )
    jogador = db.um("SELECT vip FROM players WHERE id = ?", (corpo.player_id,)) if corpo.player_id else None
    if corpo.player_id:
        db.executar(
            """INSERT INTO device_players (device_id, player_id, primeiro, ultimo)
               VALUES (?,?,?,?)
               ON CONFLICT(device_id, player_id) DO UPDATE SET ultimo = excluded.ultimo""",
            (corpo.device_id, corpo.player_id, agora, agora),
        )
    return {"ok": True, "vip": jogador["vip"] if jogador else None}


# --------------------------------------------------------------------------- presença
@app.get("/api/ip")
def meu_ip(request: Request) -> dict:
    """O que o servidor vê de verdade. Se `familia` for v6 e `no_pool` for true,
    o IPv6 está vazando fora do túnel — e todas as regras de rede ficariam cegas."""
    ip = ip_cliente(request)
    return {
        "ip": ip,
        "familia": "v6" if ":" in ip else "v4",
        "no_pool": not no_tunel(ip),
    }


class DiagIn(BaseModel):
    device_id: str
    linhas: str
    sig: str | None = None
    corpo_b64: str | None = None


@app.post("/diag/t1")
def diag_t1(corpo: DiagIn, request: Request) -> dict:
    """Diagnóstico T1. Exige X-Diag-Token; sem token, 401."""
    if not DIAG_TOKEN or request.headers.get("x-diag-token", "") != DIAG_TOKEN:
        raise HTTPException(401, "token de diagnóstico inválido")
    limitar(request, 30)
    if len(corpo.linhas) > 2 * 1024 * 1024:
        raise HTTPException(413, "JSONL acima de 2 MB")
    assinado = 0
    if corpo.sig and corpo.corpo_b64:
        dispositivo = db.um("SELECT pubkey FROM devices WHERE device_id = ?", (corpo.device_id,))
        if dispositivo and dispositivo["pubkey"] and verificar_assinatura(
            dispositivo["pubkey"], corpo.corpo_b64.encode(), corpo.sig
        ):
            assinado = 1
    resumo = hashlib.sha256(corpo.linhas.encode()).hexdigest()
    linhas = len([linha for linha in corpo.linhas.splitlines() if linha.strip()])
    db.executar(
        "INSERT INTO diag_t1 (device_id, recebido_em, assinado, linhas, sha256, conteudo)"
        " VALUES (?,?,?,?,?,?)",
        (corpo.device_id, db.agora(), assinado, linhas, resumo, corpo.linhas),
    )
    return {"ok": True, "linhas": linhas, "sha256": resumo, "assinado": assinado}


@app.post("/api/heartbeat")
def heartbeat(corpo: HeartbeatIn, request: Request, tarefas: BackgroundTasks) -> dict:
    limitar(request)
    ip = ip_cliente(request)
    tunel = no_tunel(ip)
    agora = db.agora()
    anteriores = db.consultar(
        "SELECT ip FROM heartbeats WHERE device_id = ? AND tunel = 1 ORDER BY id DESC LIMIT 1",
        (corpo.device_id,),
    )
    ip_anterior = anteriores[0]["ip"] if anteriores else None

    # Heartbeat assinado: túnel sozinho não prova integridade de app nenhum.
    assinado = 0
    if corpo.corpo_b64 and corpo.sig:
        dispositivo = db.um("SELECT pubkey FROM devices WHERE device_id = ?", (corpo.device_id,))
        if not dispositivo or not dispositivo["pubkey"]:
            raise HTTPException(401, "device sem chave registrada")
        if not verificar_assinatura(dispositivo["pubkey"], corpo.corpo_b64.encode(), corpo.sig):
            raise HTTPException(401, "assinatura do heartbeat inválida")
        assinado = 1

    db.executar(
        """INSERT INTO heartbeats
           (device_id, player_id, ip, tunel, fp, modelo, origem, rtt_ms, assinado, criado_em)
           VALUES (?,?,?,?,?,?,?,?,?,?)""",
        (corpo.device_id, corpo.player_id, ip, int(tunel), corpo.fp, corpo.modelo,
         corpo.origem, corpo.rtt_ms, assinado, agora),
    )
    db.executar("UPDATE devices SET ultimo_visto = ? WHERE device_id = ?", (agora, corpo.device_id))
    if corpo.fp:
        db.executar("UPDATE devices SET fp = ? WHERE device_id = ?", (corpo.fp, corpo.device_id))
    if corpo.relogio_ms:
        desvio = int(time.time() * 1000) - int(corpo.relogio_ms)
        db.executar("UPDATE devices SET relogio_desvio_ms = ? WHERE device_id = ?",
                    (desvio, corpo.device_id))
    if corpo.guard_cdhash:
        db.executar(
            "INSERT INTO guard_hashes (device_id, cdhash, criado_em) VALUES (?,?,?)"
            " ON CONFLICT(device_id) DO UPDATE SET cdhash=excluded.cdhash,"
            " criado_em=excluded.criado_em",
            (corpo.device_id, corpo.guard_cdhash, db.agora()),
        )
    if corpo.assinatura_horas_restantes is not None:
        db.executar("UPDATE devices SET assinatura_horas = ? WHERE device_id = ?",
                    (corpo.assinatura_horas_restantes, corpo.device_id))

    jogador = None
    if corpo.player_id:
        linha = db.um("SELECT nome, vip FROM players WHERE id = ?", (corpo.player_id,))
        if linha:
            jogador = linha["nome"]
            if tunel and linha["vip"] != ip:
                db.executar("UPDATE players SET vip = ? WHERE id = ?", (ip, corpo.player_id))

    partida = db.um(
        """SELECT id, estado, criado_em FROM matches
           WHERE device_id = ? AND estado IN ('aguardando','em_checagem','liberada')
           ORDER BY criado_em DESC LIMIT 1""",
        (corpo.device_id,),
    )

    if corpo.traced:
        db.executar(
            "UPDATE heartbeats SET traced = 1 WHERE id ="
            " (SELECT id FROM heartbeats WHERE device_id = ? ORDER BY id DESC LIMIT 1)",
            (corpo.device_id,),
        )

    desafio_due = False
    if partida:
        total = db.um(
            "SELECT COUNT(*) AS n FROM heartbeats WHERE device_id = ? AND criado_em >= ?",
            (corpo.device_id, partida["criado_em"]),
        )
        desafio_due = bool(total and int(total["n"]) % 5 == 0)

    if tunel and corpo.player_id:
        _checar_fluxo_ff(corpo.player_id, tarefas)
        _checar_identidade(corpo, ip, ip_anterior, tarefas)
    fechar_partidas_vencidas()

    return {
        "tunel": tunel,
        "ip": ip,
        "jogador": jogador,
        "partida": partida["estado"] if partida else None,
        "desafio": desafio_due,
    }


def _partida_em_checagem(player_id: str | None):
    if not player_id:
        return None
    partida = db.um(
        """SELECT * FROM matches WHERE player_id = ? AND estado = 'em_checagem'
           ORDER BY criado_em DESC LIMIT 1""",
        (player_id,),
    )
    if not partida or not recente(partida["criado_em"], 3600):
        return None
    return partida


def _sinalizar(partida, item: dict, tarefas: BackgroundTasks) -> None:
    if db.um("SELECT 1 AS x FROM probes WHERE match_id = ? AND probe_id = ?",
             (partida["id"], item["id"])):
        return
    _gravar_probes(partida["id"], [item], "servidor")
    decisao = scoring.avaliar(_probes_de_rede(partida["id"]),
                              risco_alto=bool(partida["risco_alto"]),
                              pesos=pesos_efetivos(bucket_do_match(partida["id"])))
    _aplicar_decisao(partida, decisao, tarefas)


def _prefixo_v6(ip: str) -> str:
    return ":".join(ip.split(":")[:3])


def _checar_identidade(corpo: HeartbeatIn, ip: str, ip_anterior: str | None,
                       tarefas: BackgroundTasks) -> None:
    """Mesmo perfil em dois aparelhos e troca de prefixo v6 (proxy/relay)."""
    if not corpo.player_id:
        return
    partida = _partida_em_checagem(corpo.player_id)
    if not partida:
        return

    desde = (datetime.now(timezone.utc) - timedelta(minutes=5)).isoformat(timespec="seconds")
    aparelhos = db.consultar(
        "SELECT DISTINCT device_id FROM heartbeats WHERE player_id = ? AND tunel = 1"
        " AND criado_em > ?",
        (corpo.player_id, desde),
    )
    if len(aparelhos) > 1:
        _sinalizar(partida, probe(
            "perfil_compartilhado", "E", "suspeito",
            f"{len(aparelhos)} aparelhos ativos com o mesmo perfil — PSK compartilhada",
        ), tarefas)
        return

    if ip and ip_anterior and no_tunel(ip) and no_tunel(ip_anterior) and ":" in ip:
        # Só conta quando o endereço DA POOL muda; o IP público muda a cada troca de rede.
        if _prefixo_v6(ip) != _prefixo_v6(ip_anterior):
            _sinalizar(partida, probe(
                "ip6_mudou", "D", "suspeito",
                f"prefixo v6 da pool mudou na partida: {_prefixo_v6(ip_anterior)} → {_prefixo_v6(ip)}",
            ), tarefas)


def _e_fluxo_ff(sni: str | None, proto: str | None, dport) -> bool:
    if sni:
        alvo = str(sni).lower()
        for sufixo in netrules.config().get("sni_sufixos", []):
            if alvo == sufixo or alvo.endswith("." + sufixo):
                return True
    if (proto or "").lower() == "udp" and dport:
        try:
            return 10000 <= int(dport) <= 13010
        except (TypeError, ValueError):
            return False
    return False


def _checar_fluxo_ff(player_id: str, tarefas: BackgroundTasks) -> None:
    """Sem fluxo do FF no túnel, o jogo está fora do túnel — anticheat no aparelho A,
    jogo no aparelho B. Sem visibilidade nenhuma, vira indeterminado, nunca ban."""
    partida = _partida_em_checagem(player_id)
    if not partida:
        return
    idade = (datetime.now(timezone.utc) - datetime.fromisoformat(partida["criado_em"])).total_seconds()
    if idade < 90:
        return
    existente = db.um(
        "SELECT 1 AS x FROM probes WHERE match_id = ? AND probe_id = 'fluxo_ff_ausente'",
        (partida["id"],),
    )
    if existente:
        return

    eventos = db.consultar(
        "SELECT sni, proto, dport, criado_em FROM network_events WHERE player_id = ?"
        " ORDER BY id DESC LIMIT 200",
        (player_id,),
    )
    if not eventos:
        # Nenhum tráfego do peer: cegueira de captura, não prova de cheat.
        _sinalizar(partida, probe(
            "fluxo_ff_ausente", "D", "indeterminado",
            "sem visibilidade de rede (Zeek sem eventos) — não é limpo nem ban",
        ), tarefas)
        return

    janela = [e for e in eventos if recente(e["criado_em"], 120)]
    if any(_e_fluxo_ff(e["sni"], e["proto"], e["dport"]) for e in janela):
        return
    if not janela:
        _sinalizar(partida, probe(
            "fluxo_ff_ausente", "D", "indeterminado",
            "peer sem tráfego há 120 s (túnel ou captura parados)",
        ), tarefas)
        return

    _sinalizar(partida, probe(
        "fluxo_ff_ausente", "D", "suspeito",
        "há tráfego do aparelho, mas nenhum fluxo do Free Fire em 120 s",
    ), tarefas)


@app.post("/api/fila")
def entrar_na_fila(corpo: FilaIn, request: Request) -> dict:
    ip = ip_cliente(request)
    if not no_tunel(ip):
        raise HTTPException(409, "sem_tunel: ligue o perfil Moon Guard")
    ultimo = db.um(
        "SELECT criado_em, tunel FROM heartbeats WHERE device_id = ? ORDER BY id DESC LIMIT 1",
        (corpo.device_id,),
    )
    if not ultimo or not ultimo["tunel"] or not recente(ultimo["criado_em"], JANELA_HEARTBEAT_S):
        raise HTTPException(409, "sem_presenca: heartbeat recente pelo túnel é obrigatório")
    return {"estado": "aguardando", "tunel": True}


# --------------------------------------------------------------------------- partida
@app.post("/api/match/start")
def iniciar_partida(corpo: StartIn, request: Request) -> dict:
    limitar(request)
    ip = ip_cliente(request)
    if not no_tunel(ip):
        raise HTTPException(409, "sem_tunel: ligue o perfil Moon Guard")

    jogador = db.um("SELECT id, nome, ativo FROM players WHERE id = ?", (corpo.player_id,))
    if not jogador or not jogador["ativo"]:
        raise HTTPException(403, "jogador inexistente ou inativo")

    # Gate de saúde: captura parada = partida não começa, em vez de julgar cego.
    # `FFGUARD_MANUTENCAO=1` libera durante update do Zeek.
    if ZEEK_OBRIGATORIO and not MANUTENCAO and not zeek_vivo():
        raise HTTPException(503, "zeek_fora: captura de rede parada há mais de 60 s")

    if os.environ.get("FFGUARD_CONCORRENCIA", "1") != "0":
        aberta = db.um(
            "SELECT id FROM matches WHERE player_id = ? AND estado IN ('em_checagem','ativa')"
            " ORDER BY criado_em DESC LIMIT 1",
            (corpo.player_id,),
        )
        if aberta:
            raise HTTPException(409, f"concorrente: jogador já está na partida {aberta['id']}")

    erro_preflight = _preflight_valido(corpo.preflight_id, corpo.player_id, corpo.device_id)
    if erro_preflight:
        raise HTTPException(409, erro_preflight)

    # G1: revalidar no start — preflight seguido de troca de aparelho não passa.
    agora_hb = db.um(
        "SELECT criado_em, tunel, assinado, origem FROM heartbeats"
        " WHERE device_id = ? ORDER BY id DESC LIMIT 1",
        (corpo.device_id,),
    )
    if not agora_hb or not recente(agora_hb["criado_em"], 10) or not agora_hb["tunel"]:
        raise HTTPException(409, "heartbeat_recente: sem túnel nos últimos 10 s")
    if not agora_hb["assinado"] or (agora_hb["origem"] or "") != "app":
        raise HTTPException(409, "guard_vivo: heartbeat não é assinado pelo app")
    vigente = manifesto_atual()
    if not vigente or vigente["versao"] != corpo.versao:
        raise HTTPException(
            409,
            f"versao_invalida: {corpo.versao} != {vigente['versao'] if vigente else 'sem manifesto'}",
        )

    erro_amostra = amostra_valida(corpo.amostra_ts)
    if erro_amostra:
        raise HTTPException(409, erro_amostra)

    fechar_partidas_vencidas()

    ultimo = db.um(
        "SELECT criado_em, tunel, assinado, origem FROM heartbeats WHERE device_id = ?"
        " ORDER BY id DESC LIMIT 1",
        (corpo.device_id,),
    )
    if not ultimo or not ultimo["tunel"] or not recente(ultimo["criado_em"], 30):
        raise HTTPException(409, "heartbeat_recente: app com heartbeat assinado nos últimos 30 s")
    if not ultimo["assinado"] or (ultimo["origem"] or "") != "app":
        raise HTTPException(409, "sem_app: a fila exige o app assinando o heartbeat")

    manifesto = manifesto_atual()
    if not manifesto:
        raise HTTPException(503, "sem manifesto de versão")

    todas = list(manifesto.get("ranges") or [])
    eof = list(manifesto.get("eof_ranges") or [])
    escolhidas: list[dict] = []
    if todas:
        escolhidas += secrets.SystemRandom().sample(todas, min(RANGES_POR_PARTIDA, len(todas)))
    if eof:
        escolhidas += secrets.SystemRandom().sample(eof, min(RANGES_EOF, len(eof)))

    match_id = uuid.uuid4().hex[:16]
    nonce = secrets.token_urlsafe(32)
    agora = db.agora()
    dispositivo = db.um("SELECT ios, modelo FROM devices WHERE device_id = ?", (corpo.device_id,))
    alto = int(risco_alto(
        dispositivo["modelo"] if dispositivo else None,
        dispositivo["ios"] if dispositivo else None,
    ))
    primeiro_hb = db.um(
        "SELECT criado_em FROM heartbeats WHERE device_id = ? ORDER BY id DESC LIMIT 1",
        (corpo.device_id,),
    )
    db.executar(
        """INSERT INTO matches (id, player_id, device_id, estado, nonce, manifest_versao,
                                risco_alto, tier, declaracao, permitidos, amostra_em, recebido_em,
                                boot_start_min, bundle_idade_min, ac_idade_min,
                                primeiro_heartbeat, criado_em, atualizado_em,
                                capacidade_memoria, origem_guard, via_guard)
           VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)""",
        (match_id, corpo.player_id, corpo.device_id, "em_checagem", nonce,
         manifesto["versao"], alto,
         corpo.tier if corpo.tier in perifericos.TIERS else "mobile",
         corpo.declaracao if corpo.declaracao in perifericos.DECLARACOES else "mobile",
         json.dumps(sorted(set(corpo.permitidos))[:16]),
         int(corpo.amostra_ts), int(time.time()),
         corpo.boot_uptime_min, corpo.bundle_idade_min, corpo.ac_idade_min,
         primeiro_hb["criado_em"] if primeiro_hb else agora, agora, agora,
         corpo.capacidade_memoria[:20], corpo.origem_guard[:20],
         1 if corpo.via_guard else 0),
    )

    indice = {r["idx"]: r for r in (todas + eof)}
    db.executar("UPDATE preflights SET usado = 1 WHERE id = ?", (corpo.preflight_id,))
    for spec in escolhidas:
        esperado = indice.get(spec["idx"], {})
        db.executar(
            """INSERT INTO range_hashes (match_id, idx, offset, length, esperado, eof_guard)
               VALUES (?,?,?,?,?,?)""",
            (match_id, spec["idx"], spec["offset"], spec["length"],
             esperado.get("sha256"), int(bool(spec.get("eof_guard")))),
        )

    return {
        "match_id": match_id,
        "nonce": nonce,
        "ranges": escolhidas,
        "versao_esperada": manifesto["versao"],
    }


def _token_caso(caso_id: str) -> str:
    return hmac.new(TOKEN.encode(), f"caso:{caso_id}".encode(), hashlib.sha256).hexdigest()[:32]


def _montar_caso(partida: dict, decisao: dict) -> dict | None:
    """H8: JSONL comprimido, sha256, linha do tempo e top-3 probes."""
    try:
        probes = db.consultar(
            "SELECT probe_id, family, estado, detalhe, peso, origem FROM probes"
            " WHERE match_id = ? ORDER BY peso DESC, id",
            (partida["id"],),
        )
        top3 = [{"probe": p["probe_id"], "peso": p["peso"], "estado": p["estado"]}
                for p in probes[:3]]
        caso_id = uuid.uuid4().hex[:12]
        linhas = [json.dumps({
            "kind": "timeline",
            "match_id": partida["id"],
            "criado_em": partida.get("criado_em"),
            "encerrado_em": partida.get("encerrado_em"),
            "primeiro_heartbeat": partida.get("primeiro_heartbeat"),
            "amostra_em": partida.get("amostra_em"),
            "recebido_em": partida.get("recebido_em"),
            "capacidade_memoria": partida.get("capacidade_memoria"),
            "origem_guard": partida.get("origem_guard"),
            "decisao": decisao["estado"],
            "confidence": decisao["confidence"],
        }, ensure_ascii=False)]
        for p in probes:
            linhas.append(json.dumps({"kind": "probe", **dict(p)}, ensure_ascii=False))
        comprimido = gzip.compress(("\n".join(linhas) + "\n").encode("utf-8"))
        pasta = EVIDENCIAS / "casos"
        pasta.mkdir(parents=True, exist_ok=True)
        arquivo = pasta / f"{caso_id}.jsonl.gz"
        arquivo.write_bytes(comprimido)
        resumo = hashlib.sha256(comprimido).hexdigest()
        db.executar(
            "INSERT INTO casos (id, match_id, equipe, sha256, arquivo, criado_em)"
            " VALUES (?,?,?,?,?,?)",
            (caso_id, partida["id"], partida.get("equipe"), resumo,
             str(arquivo), db.agora()),
        )
        return {"caso_id": caso_id, "sha256": resumo, "top3": top3}
    except Exception as erro:
        print(f"[caso] falhou para {partida.get('id')}: {erro}", flush=True)
        return None


def _resolver_grupo(partida: dict) -> str | None:
    """H5: 4x4 — um lado banido perde por W.O.; dois lados anulam."""
    if (partida.get("formato") or "1x1") != "4x4" or not partida.get("grupo"):
        return None
    linhas = db.consultar(
        "SELECT DISTINCT equipe FROM matches WHERE grupo = ? AND decisao = 'banido'"
        " AND equipe IS NOT NULL",
        (partida["grupo"],),
    )
    equipes = {linha["equipe"] for linha in linhas}
    if len(equipes) >= 2:
        db.executar(
            "UPDATE matches SET estado='anulada', decisao='anulada_dois_lados', wo=0,"
            " motivo='os dois lados tiveram banido: partida anulada, decide o árbitro',"
            " atualizado_em=? WHERE grupo=?",
            (db.agora(), partida["grupo"]),
        )
        return "anulada"
    if len(equipes) == 1:
        vencedor = next(iter(equipes))
        db.executar(
            "UPDATE matches SET estado='encerrada', wo=1, motivo=?, atualizado_em=?"
            " WHERE grupo = ? AND (equipe IS NULL OR equipe <> ?)",
            (f"W.O. para quem não teve banido (equipe {vencedor} banida)",
             db.agora(), partida["grupo"], vencedor),
        )
        return "wo"
    return None


def _classificar_baldes(probes: list[dict]) -> dict:
    """Play Integrity-style: app, device e account, cada um com estado próprio."""
    metodos_app = {"cdhash", "arquivo", "arquivo_unity", "arquivo_recursos",
                   "arquivo_desafio", "guard_cdhash", "assinatura"}
    metodos_conta = {"identidade", "uid", "grafo", "concorrente", "inventario_cheat"}
    baldes = {"app": [], "device": [], "account": []}
    for probe in probes:
        metodo = scoring.METODO.get(probe.get("id", ""), "")
        if metodo in metodos_app:
            baldes["app"].append(probe)
        elif metodo in metodos_conta:
            baldes["account"].append(probe)
        else:
            baldes["device"].append(probe)

    def estado(itens: list[dict]) -> str:
        if any(i["state"] == "suspeito" for i in itens):
            return "suspeito"
        if not itens or any(i["state"] == "indeterminado" for i in itens):
            return "indeterminado"
        return "ok"

    return {nome: {"estado": estado(itens), "probes": len(itens)}
            for nome, itens in baldes.items()}


def pesos_efetivos(bucket: int | None = None) -> dict[str, float]:
    """PESOS do arquivo + overlay do banco: sombra, desligado e coorte canário."""
    pesos = dict(scoring.PESOS)
    for linha in db.consultar(
        "SELECT probe_id, peso, sombra, ativo, coorte FROM probe_config"
    ):
        pid = linha["probe_id"]
        if not linha["ativo"] or linha["sombra"]:
            pesos.pop(pid, None)
            continue
        coorte = int(linha["coorte"] or 0)
        if coorte > 0 and bucket is not None and bucket >= coorte:
            pesos.pop(pid, None)
            continue
        if linha["peso"] is not None:
            pesos[pid] = float(linha["peso"])
    return pesos


def bucket_do_match(match_id: str) -> int:
    return int(hashlib.sha256(match_id.encode()).hexdigest()[:8], 16) % 100


def _auditar(request: Request, acao: str, alvo: str, detalhe: str = "") -> None:
    db.executar(
        "INSERT INTO auditoria (usuario, acao, alvo, detalhe, ip, criado_em)"
        " VALUES (?,?,?,?,?,?)",
        (ADMIN_USER, acao, alvo, detalhe[:500], ip_cliente(request), db.agora()),
    )


def _probes_de_rede(match_id: str) -> list[dict]:
    linhas = db.consultar(
        "SELECT probe_id, family, estado, detalhe FROM probes WHERE match_id = ?", (match_id,)
    )
    return [
        {"id": l["probe_id"], "family": l["family"], "state": l["estado"], "detail": l["detalhe"]}
        for l in linhas
    ]


def _gravar_probes(match_id: str, probes: list[dict], origem: str) -> None:
    agora = db.agora()
    for item in probes:
        db.executar(
            """INSERT INTO probes (match_id, probe_id, family, estado, detalhe, peso, origem, criado_em)
               VALUES (?,?,?,?,?,?,?,?)""",
            (match_id, item["id"], item.get("family", "?"), item["state"],
             item.get("detail", ""), scoring.PESOS.get(item["id"], 0.0),
             item.get("origem_probe", origem), agora),
        )


def _aplicar_decisao(partida: dict, decisao: dict, tarefas: BackgroundTasks,
                     relatorio_hash: str = "") -> None:
    partida = dict(partida)
    estado = decisao["estado"]
    agora = db.agora()
    wo = 1 if estado == "banido" else 0
    db.executar(
        """UPDATE matches SET estado = ?, confidence = ?, decisao = ?, motivo = ?, wo = ?,
                             atualizado_em = ? WHERE id = ?""",
        (estado if estado != "banido" else "encerrada", decisao["confidence"], estado,
         decisao["motivo"], wo, agora, partida["id"]),
    )
    if estado == "banido":
        db.executar("UPDATE players SET carteira_travada = 1 WHERE id = ?", (partida["player_id"],))

    jogador = db.um("SELECT id, nome FROM players WHERE id = ?", (partida["player_id"],))
    dados_jogador = {"id": jogador["id"], "nome": jogador["nome"]} if jogador else {}
    dados_partida = {
        "id": partida["id"],
        "valor_centavos": partida.get("valor_centavos", 0),
        "confidence": decisao["confidence"],
        "motivo": decisao["motivo"],
        "wo": wo,
    }
    url = webhook_de(partida["player_id"])
    probes_db = [
        {"probe_id": p["id"]} for p in decisao.get("probes", [])
    ]

    if estado == "banido":
        caso = _montar_caso(partida, decisao)
        _resolver_grupo(partida)
        pacote = _montar_evidencia(partida["id"])
        link = None
        if pacote and URL_PUBLICA:
            expira = _validade_evidencia()
            link = (f"{URL_PUBLICA}/api/evidencia/{partida['id']}"
                    f"?k={_token_evidencia(partida['id'], expira)}&e={expira}")
        link_caso = None
        if caso and URL_PUBLICA:
            link_caso = f"{URL_PUBLICA}/caso/{caso['caso_id']}?k={_token_caso(caso['caso_id'])}"
        tarefas.add_task(discord.banimento, url, dados_jogador, dados_partida,
                         probes_db, relatorio_hash, link,
                         caso["caso_id"] if caso else None,
                         caso["top3"] if caso else None,
                         link_caso)
    elif estado == "em_checagem" and decisao["confidence"] >= scoring.LIMIAR_FILA:
        tarefas.add_task(discord.fila_manual, url, dados_jogador, dados_partida, probes_db)


def _token_evidencia(match_id: str, expira: int | None = None) -> str:
    validade = expira if expira is not None else int(time.time()) + 7 * 86400
    return hmac.new(
        TOKEN.encode(), f"{match_id}:{validade}".encode(), hashlib.sha256
    ).hexdigest()[:32]


def _validade_evidencia() -> int:
    return int(time.time()) + 7 * 86400


def _montar_evidencia(match_id: str) -> str | None:
    """Zip assinado com tudo que sustenta o ban — anexo e link no Discord."""
    partida = db.um("SELECT * FROM matches WHERE id = ?", (match_id,))
    if not partida:
        return None
    EVIDENCIAS.mkdir(parents=True, exist_ok=True)
    alvo = EVIDENCIAS / f"{match_id}.zip"
    probes = db.consultar(
        "SELECT probe_id, family, estado, detalhe, peso, origem FROM probes WHERE match_id = ?",
        (match_id,),
    )
    ranges = db.consultar(
        "SELECT idx, offset, length, recebido, esperado, ok FROM range_hashes WHERE match_id = ?",
        (match_id,),
    )
    rede = db.consultar(
        """SELECT n.* FROM network_events n JOIN players p ON p.vip = n.vip
           WHERE p.id = ? ORDER BY n.id DESC LIMIT 500""",
        (partida["player_id"],),
    )
    leiaMe = (
        "Moon Guard — pacote de evidência\n"
        f"partida: {match_id}\n"
        f"decisão: {partida['decisao']} · confiança {partida['confidence']}\n"
        f"motivo: {partida['motivo']}\n\n"
        "partida.json   — estado da partida, nonce e hash do relatório\n"
        "probes.json    — cada probe, peso, origem (cliente/servidor/zeek)\n"
        "ranges.json    — faixas sorteadas, hash recebido e esperado\n"
        "rede.json      — eventos do Zeek para o VIP do jogador\n\n"
        "O hash do relatório é SHA-256 do corpo assinado com a chave P-256 do\n"
        "Secure Enclave do aparelho. A assinatura vai no verdict original.\n"
    )
    with zipfile.ZipFile(alvo, "w", zipfile.ZIP_DEFLATED) as pacote:
        pacote.writestr("partida.json", json.dumps(dict(partida), ensure_ascii=False, indent=2))
        pacote.writestr("probes.json",
                        json.dumps([dict(p) for p in probes], ensure_ascii=False, indent=2))
        pacote.writestr("ranges.json",
                        json.dumps([dict(r) for r in ranges], ensure_ascii=False, indent=2))
        pacote.writestr("rede.json",
                        json.dumps([dict(r) for r in rede], ensure_ascii=False, indent=2))
        pacote.writestr("LEIAME.txt", leiaMe)
        capturas = db.consultar(
            "SELECT arquivo FROM prints WHERE player_id = ? OR device_id = ?"
            " ORDER BY id DESC LIMIT 5",
            (partida["player_id"], partida["device_id"]),
        )
        total = 0
        for indice, captura in enumerate(capturas, start=1):
            caminho = PRINTS / captura["arquivo"]
            if not caminho.exists():
                continue
            tamanho = caminho.stat().st_size
            if total + tamanho > 25 * 1024 * 1024:
                break  # teto do pacote: zip grande não abre no Discord
            total += tamanho
            pacote.write(caminho, arcname=f"captura-{indice}.jpg")
    return alvo.name


@app.get("/api/evidencia/{match_id}")
def baixar_evidencia(match_id: str, k: str = "", e: int = 0):
    if not TOKEN or e <= int(time.time()) or not hmac.compare_digest(k, _token_evidencia(match_id, e)):
        raise HTTPException(403, "token de evidência inválido ou expirado")
    alvo = EVIDENCIAS / f"{match_id}.zip"
    if not alvo.exists():
        raise HTTPException(404, "evidência inexistente")
    return FileResponse(alvo, filename=alvo.name, media_type="application/zip")


@app.post("/api/verdict")
async def veredito(request: Request, tarefas: BackgroundTasks) -> dict:
    limitar(request)
    bruto = await request.json()
    match_id = bruto.get("match_id")
    device_id = bruto.get("device_id")
    body_b64 = bruto.get("body_b64")
    sig_b64 = bruto.get("sig")
    if not all(isinstance(x, str) and x for x in (match_id, device_id, body_b64, sig_b64)):
        raise HTTPException(400, "campos obrigatórios ausentes")

    dados_corpo = body_b64.encode("utf-8")
    relatorio_hash = hashlib.sha256(dados_corpo).hexdigest()

    partida = db.um("SELECT * FROM matches WHERE id = ?", (match_id,))
    if not partida:
        raise HTTPException(404, "partida inexistente")
    if partida["device_id"] != device_id:
        raise HTTPException(403, "device não é o da partida")
    if partida["nonce_usado"]:
        # Idempotência: mesmo corpo devolve o mesmo veredito; corpo diferente é replay.
        if partida["relatorio_hash"] == relatorio_hash and partida["decisao"]:
            return {
                "estado": partida["decisao"],
                "confidence": partida["confidence"],
                "motivo": partida["motivo"],
                "relatorio": relatorio_hash,
                "match_id": match_id,
            }
        raise HTTPException(409, "nonce_usado: veredito já enviado")
    if partida["estado"] == "encerrada":
        raise HTTPException(409, "partida encerrada")
    if not recente(partida["criado_em"], NONCE_TTL_S):
        raise HTTPException(409, "nonce_expirado")

    dispositivo = db.um("SELECT pubkey FROM devices WHERE device_id = ?", (device_id,))
    if not dispositivo or not dispositivo["pubkey"]:
        raise HTTPException(401, "device sem chave registrada")

    if not verificar_assinatura(dispositivo["pubkey"], dados_corpo, sig_b64):
        _gravar_probes(match_id, [probe("assinatura_invalida", "E", "suspeito",
                                        "ECDSA P-256 não confere com a chave do device")], "servidor")
        db.executar(
            "UPDATE matches SET estado='encerrada', decisao='banido', confidence=1.0, wo=1,"
            " motivo='assinatura_invalida', relatorio_hash=?, atualizado_em=? WHERE id=?",
            (relatorio_hash, db.agora(), match_id),
        )
        return {"estado": "banido", "confidence": 1.0, "motivo": "assinatura_invalida",
                "relatorio": "", "match_id": match_id}

    try:
        corpo = json.loads(base64.b64decode(body_b64, validate=True))
    except Exception:
        raise HTTPException(400, "corpo do relatório inválido")

    if not hmac.compare_digest(str(corpo.get("nonce", "")), str(partida["nonce"] or "")):
        raise HTTPException(409, "nonce_divergente")

    if corpo.get("player_id") and str(corpo["player_id"]) != str(partida["player_id"]):
        raise HTTPException(403, "jogador do corpo não é o da partida")

    db.executar("UPDATE matches SET nonce_usado = 1 WHERE id = ?", (match_id,))

    versao_cliente = str(corpo.get("versao", ""))
    manifesto_vigente = manifesto_atual()
    manifesto_medido = manifesto_da(versao_cliente) if versao_cliente else None
    manifesto = manifesto_medido
    probes_servidor: list[dict] = []

    # --- Camada A: identidade do binário
    if not manifesto_vigente:
        probes_servidor.append(probe("manifest_ausente", "A", "indeterminado",
                                     "nenhum manifesto publicado"))
    elif manifesto_medido is None:
        nova = bool(manifesto_vigente) and versao_maior(versao_cliente, manifesto_vigente["versao"])
        antiga = bool(manifesto_vigente) and versao_menor(versao_cliente, manifesto_vigente["versao"])
        if nova:
            probes_servidor.append(probe(
                "versao_nova", "A", "indeterminado",
                f"{versao_cliente} acima do manifesto {manifesto_vigente['versao']} — OB nova, fila manual",
            ))
        elif antiga:
            idade = idade_manifesto_horas(manifesto_vigente["versao"])
            em_graca = idade is not None and idade < GRACA_VERSAO_H
            probes_servidor.append(probe(
                "versao_antiga", "A", "indeterminado" if em_graca else "suspeito",
                f"{versao_cliente} abaixo do manifesto {manifesto_vigente['versao']}"
                + (" — dentro da janela de 72 h" if em_graca else " — rollout encerrado"),
            ))
            # Depois da graça a versão antiga entra na pontuação normal: sem o crítico
            # `manifest_desconhecido`, ela pode fechar ban junto de um segundo método.
            if not em_graca:
                probes_servidor.append(probe(
                    "manifest_desconhecido", "A", "indeterminado",
                    "sem hashes medidos para esta versão",
                ))
        else:
            probes_servidor.append(probe("versao_divergente", "A", "suspeito",
                                         f"versão {versao_cliente} sem manifesto — rode o cron"))
            probes_servidor.append(probe("manifest_desconhecido", "A", "indeterminado",
                                         "sem hashes medidos para esta versão"))
    else:
        if versao_cliente != manifesto_vigente["versao"]:
            probes_servidor.append(probe("versao_divergente", "A", "suspeito",
                                         f"instalada {versao_cliente}, vigente {manifesto_vigente['versao']}"))
        if not manifesto.get("sha256"):
            probes_servidor.append(probe("manifest_incompleto", "A", "indeterminado",
                                         "manifesto sem sha256 medido — rode o cron"))
        else:
            medido = str(corpo.get("hash_arquivo", ""))
            if not medido:
                probes_servidor.append(probe("hash_indisponivel", "A", "indeterminado",
                                             "cliente não conseguiu ler o binário"))
            elif not hmac.compare_digest(medido, manifesto["sha256"]):
                probes_servidor.append(probe("hash_arquivo_divergente", "A", "suspeito",
                                             "sha256 do binário difere do oficial"))
            if int(corpo.get("tamanho") or 0) and manifesto.get("tamanho"):
                if int(corpo["tamanho"]) != int(manifesto["tamanho"]):
                    probes_servidor.append(probe("tamanho_divergente", "A", "suspeito",
                                                 f"{corpo['tamanho']} != {manifesto['tamanho']}"))
            cdhash = str(corpo.get("cdhash", ""))
            oficial = str(manifesto.get("cdhash_sha1", ""))
            if cdhash and oficial and not hmac.compare_digest(cdhash, oficial):
                probes_servidor.append(probe("cdhash_divergente", "A", "suspeito",
                                             "cdhash difere do oficial"))
            team = str(corpo.get("team", ""))
            if team and manifesto.get("team") and team != manifesto["team"]:
                probes_servidor.append(probe("team_divergente", "A", "suspeito",
                                             f"team {team} != {manifesto['team']}"))

            uuid_alvo = str(corpo.get("uuid", "")).lower()
            oficial_uuid = str(manifesto.get("uuid", "")).lower()
            if uuid_alvo and oficial_uuid and uuid_alvo != oficial_uuid:
                probes_servidor.append(probe("uuid_divergente", "A", "suspeito",
                                             "LC_UUID do Mach-O difere do oficial"))

            cryptid = corpo.get("cryptid")
            oficial_cryptid = manifesto.get("cryptid")
            if isinstance(cryptid, int) and cryptid >= 0 and oficial_cryptid is not None:
                if int(cryptid) != int(oficial_cryptid):
                    probes_servidor.append(probe(
                        "cryptid_divergente", "A", "suspeito",
                        f"cryptid {cryptid} != oficial {oficial_cryptid} — binário decriptado"))

            if corpo.get("codedirectory") == 0:
                probes_servidor.append(probe("codedirectory_ausente", "A", "suspeito",
                                             "assinatura sem blob CodeDirectory"))

            cryptid_unity = corpo.get("cryptid_unity")
            oficial_unity = manifesto.get("cryptid_unity")
            if isinstance(cryptid_unity, int) and cryptid_unity >= 0 and oficial_unity is not None:
                if int(cryptid_unity) != int(oficial_unity):
                    probes_servidor.append(probe(
                        "cryptid_unity_divergente", "A", "suspeito",
                        f"UnityFramework cryptid {cryptid_unity} != oficial {oficial_unity}",
                    ))

    if not corpo.get("sc_info", False):
        probes_servidor.append(probe("sc_info_ausente", "A", "suspeito",
                                     "SC_Info/ ausente no bundle"))

    # --- Camada A: ranges (desafio anti-forjaria)
    linhas = db.consultar("SELECT * FROM range_hashes WHERE match_id = ?", (match_id,))
    recebidos = {int(r.get("idx", -1)): r for r in (corpo.get("ranges") or []) if isinstance(r, dict)}
    divergentes = 0
    curtos = 0
    for linha in linhas:
        medido = recebidos.get(linha["idx"])
        ok = None
        if medido is None:
            ok = 0
            divergentes += 1
        elif int(medido.get("bytes", 0)) < int(linha["length"]):
            ok = 0
            curtos += 1
        elif linha["esperado"]:
            ok = int(hmac.compare_digest(str(medido.get("sha256", "")), str(linha["esperado"])))
            if not ok:
                divergentes += 1
        db.executar(
            "UPDATE range_hashes SET recebido = ?, ok = ? WHERE id = ?",
            (str(medido.get("sha256", "")) if medido else None, ok, linha["id"]),
        )
    if divergentes:
        probes_servidor.append(probe("range_divergente", "A", "suspeito",
                                     f"{divergentes} de {len(linhas)} ranges não conferem"))
    if curtos:
        probes_servidor.append(probe("range_curto", "A", "suspeito",
                                     f"{curtos} ranges além do fim do arquivo"))

    # --- Camada E: identidade
    if not corpo.get("player_id"):
        probes_servidor.append(probe("binding_ausente", "E", "indeterminado",
                                     "relatório sem jogador vinculado"))

    # --- Camada A: prólogo de libc (baseline aprendida)
    prologo = corpo.get("prologo") or {}
    ios = str(corpo.get("ios", ""))
    if isinstance(prologo, dict):
        for simbolo, bytes_hex in prologo.items():
            if not bytes_hex:
                continue
            linha = db.um(
                "SELECT n FROM prologue_baseline WHERE ios=? AND simbolo=? AND prologo=?",
                (ios, simbolo, bytes_hex),
            )
            total = db.um("SELECT COALESCE(SUM(n),0) AS n FROM prologue_baseline WHERE ios=? AND simbolo=?",
                          (ios, simbolo))
            if linha:
                db.executar(
                    "UPDATE prologue_baseline SET n = n + 1 WHERE ios=? AND simbolo=? AND prologo=?",
                    (ios, simbolo, bytes_hex),
                )
            elif total and total["n"] >= 20:
                db.executar(
                    "INSERT INTO prologue_baseline (ios, simbolo, prologo, n) VALUES (?,?,?,1)",
                    (ios, simbolo, bytes_hex),
                )
                probes_servidor.append(probe("prologo_divergente", "B", "suspeito",
                                             f"{simbolo} fora do baseline de iOS {ios}"))
            else:
                db.executar(
                    "INSERT INTO prologue_baseline (ios, simbolo, prologo, n) VALUES (?,?,?,1)",
                    (ios, simbolo, bytes_hex),
                )

    # --- Camada E: grafo de aparelho (ban-evasion)
    for linha in db.consultar(
        "SELECT DISTINCT player_id FROM device_players WHERE device_id = ? AND player_id <> ?",
        (device_id, partida["player_id"]),
    ):
        banido = db.um(
            "SELECT 1 AS x FROM matches WHERE player_id = ? AND decisao = 'banido' LIMIT 1",
            (linha["player_id"],),
        )
        if banido:
            probes_servidor.append(probe(
                "device_reincidente", "E", "suspeito",
                f"aparelho já vinculado a {linha['player_id']}, que tem ban",
            ))

    # --- Camada E: fingerprint de hardware (mesmo aparelho, outro device_id)
    fp = str(corpo.get("fp", ""))
    if fp:
        outros = db.consultar(
            "SELECT COUNT(DISTINCT device_id) AS n FROM devices WHERE fp = ? AND device_id <> ?",
            (fp, device_id),
        )
        if outros and outros[0]["n"]:
            probes_servidor.append(probe(
                "device_fp_duplicado", "E", "suspeito",
                f"mesmo hardware em {outros[0]['n']} outro(s) device_id",
            ))
    else:
        probes_servidor.append(probe("fp_indisponivel", "E", "indeterminado",
                                     "relatório sem fingerprint de hardware"))

    # --- App Attest (opcional: só se o app mandar o blob)
    if corpo.get("attest"):
        laudo = appattest.verificar(
            str(corpo["attest"]), hashlib.sha256(dados_corpo).digest()
        )
        if laudo["status"] == "invalida":
            probes_servidor.append(probe("attest_invalida", "E", "suspeito",
                                         laudo.get("motivo", "attestation inválida")))
        elif laudo["status"] == "indeterminado":
            probes_servidor.append(probe("attest_indisponivel", "E", "indeterminado",
                                         laudo.get("motivo", "sem raiz Apple")))

    # --- probes do cliente (peso do cliente é ignorado)
    for item in corpo.get("probes") or []:
        if not isinstance(item, dict):
            continue
        pid = str(item.get("id", ""))
        estado = str(item.get("state", "indeterminado"))
        if pid not in scoring.PESOS:
            continue
        if estado not in ("ok", "suspeito", "indeterminado"):
            estado = "indeterminado"
        probes_servidor.append(probe(pid, str(item.get("family", "?")), estado,
                                     str(item.get("detail", ""))[:300]))
        if pid in ("fork_escapou", "hide_jailbreak_suspeito"):
            # Só pontua quando a origem é o app, não a extensão de tweak.
            origem_probe = str(item.get("origem", "")).lower()
            if origem_probe != "app":
                probes_servidor[-1]["state"] = "indeterminado"
                probes_servidor[-1]["detail"] = (
                    probes_servidor[-1]["detail"] + f" [origem={origem_probe or 'desconhecida'}]"
                )[:300]
            probes_servidor[-1]["origem_probe"] = origem_probe or "desconhecida"

    # Recursos (Data/): patch de asset/ESP muda o hash amostrado.
    esperado_recursos = manifesto.get("recursos_sha256") if manifesto else None
    if esperado_recursos:
        medido_rec = next((p for p in probes_servidor if p["id"] == "recursos_sha256"), None)
        if not medido_rec or medido_rec["state"] == "indeterminado":
            probes_servidor.append(probe("recursos_ausente", "A", "indeterminado",
                                         "recursos não medidos pelo app"))
        elif str(medido_rec["detail"]).strip().lower() != str(esperado_recursos).lower():
            probes_servidor.append(probe("recursos_divergentes", "A", "suspeito",
                                         "Data/ diverge do manifesto"))

    # UnityFramework: hash medido pelo app contra o manifesto do build.
    esperado_unity = manifesto.get("unityframework_sha256") if manifesto else None
    if esperado_unity:
        medido = next((p for p in probes_servidor if p["id"] == "unity_sha256"), None)
        if not medido or medido["state"] == "indeterminado":
            probes_servidor.append(probe("unity_ausente", "A", "suspeito",
                                         "UnityFramework não medido pelo app"))
        elif str(medido["detail"]).strip().lower() != str(esperado_unity).lower():
            probes_servidor.append(probe(
                "unity_divergente", "A", "suspeito",
                f"unity {str(medido['detail'])[:16]}… diverge do manifesto",
            ))

    # UUID de imagem só vale contra baseline chaveada por (build iOS, versão do app),
    # gerada em aparelho limpo. Aprendizado em campo envenenaria a baseline.
    imagens = corpo.get("imagens") or []
    ios_cliente = str(corpo.get("ios", ""))
    if imagens:
        base = db.consultar(
            "SELECT uuid, nome FROM image_baseline WHERE ios = ? AND versao_app = ?",
            (ios_cliente, versao_cliente),
        )
        if not base:
            probes_servidor.append(probe(
                "imagem_uuid_indisponivel", "B", "indeterminado",
                f"sem baseline de UUID para iOS {ios_cliente} / {versao_cliente}",
            ))
        else:
            conhecidos = {linha["uuid"] for linha in base}
            desconhecidas: list[str] = []
            for item in imagens[:300]:
                if not isinstance(item, str):
                    continue
                uuid_img = item.split(" ", 1)[0].strip().lower()
                if uuid_img and uuid_img != "sem-uuid" and uuid_img not in conhecidos:
                    desconhecidas.append(uuid_img[:12])
            if desconhecidas:
                probes_servidor.append(probe(
                    "imagem_uuid_desconhecida", "B", "suspeito",
                    f"{len(desconhecidas)} UUID fora do baseline",
                ))

    # Classe "ajuda externa": derivada só no servidor, nunca decidida pelo cliente.
    inicio_ts = int(datetime.fromisoformat(partida["criado_em"]).timestamp())
    eventos_tela: list[dict] = []
    for evento in corpo.get("eventos_tela") or []:
        if isinstance(evento, dict) and isinstance(evento.get("ts"), (int, float)):
            eventos_tela.append({**evento, "dentro_da_partida": int(evento["ts"]) >= inicio_ts})

    derivados, acao_externa = perifericos.derivar(
        probes_servidor,
        str(partida["tier"] or "mobile"),
        str(partida["declaracao"] or "mobile"),
        eventos_tela,
        corpo.get("tela_capturada"),
        corpo.get("cursor_print") is True,
        devmode_incerto=corpo.get("devmode_incerto") is True,
        maquina=str(corpo.get("maquina", "")),
        flick=any(p["id"] == "flick_sobrenatural" and p["state"] == "suspeito"
                  for p in probes_servidor) and flick_liberado(),
    )
    probes_servidor += derivados

    # Higiene do aparelho: cenário montado, nunca ban sozinho.
    dispositivo_higiene = db.um(
        "SELECT relogio_desvio_ms FROM devices WHERE device_id = ?", (device_id,)
    )
    desvio = abs(int((dispositivo_higiene or {})["relogio_desvio_ms"] or 0)) \
        if dispositivo_higiene else 0
    if desvio > 60000:
        probes_servidor.append(probe(
            "relogio_alterado", "higiene", "suspeito",
            f"relógio do aparelho a {desvio // 1000} s do servidor",
        ))
    externos = {"mouse_externo", "teclado_externo", "controle_externo",
                "segunda_tela", "tela_capturada"}
    presentes = sorted(externos & {p["id"] for p in probes_servidor if p["state"] == "suspeito"})
    try:
        permitidos = json.loads(partida["permitidos"] or "[]")
    except (TypeError, ValueError):
        permitidos = []
    tunel_min = 0.0
    if partida["primeiro_heartbeat"]:
        try:
            tunel_min = (datetime.now(timezone.utc)
                         - datetime.fromisoformat(partida["primeiro_heartbeat"])).total_seconds() / 60
        except ValueError:
            tunel_min = 0.0
    derivados_higiene, acao_higiene = higiene.agregar(
        probes_servidor,
        str(partida["tier"] or "mobile"),
        bool(presentes),
        boot_uptime_min=corpo.get("boot_uptime_min") or partida["boot_start_min"],
        tunel_idade_min=tunel_min,
        permitidos=permitidos,
        presentes=presentes,
        carencia=em_carencia(),
    )
    probes_servidor += derivados_higiene
    if acao_higiene == "wo" and not acao_externa:
        acao_externa = "wo"

    # Regra cruzada: imagem anômala só vale junto de binário decriptado ou jailbreak.
    # Isolada, é contornável por repack — por isso o peso baixo no probe original.
    suspeitos = {p["id"] for p in probes_servidor if p["state"] == "suspeito"}
    if ({"imagem_fora_sistema", "imagem_uuid_desconhecida"} & suspeitos) and \
            ({"cryptid_divergente", "var_jb_presente"} & suspeitos):
        probes_servidor.append(probe(
            "imagem_fora_cruzada", "B", "suspeito",
            "imagem fora do baseline + binário decriptado ou jailbreak",
        ))

    _gravar_probes(match_id, probes_servidor, "servidor")

    # Tier mobile + periférico externo = W.O. declarado, sem entrar na pontuação.
    if acao_externa == "wo":
        confianca = round(min(1.0, scoring.PESOS.get("externo_provavel", 0.6) + 0.2), 3)
        motivo = "externo_provavel: captura ou HID externo em partida mobile"
        db.executar(
            "UPDATE matches SET estado='encerrada', decisao='w_o_externo', wo=1,"
            " confidence=?, motivo=?, relatorio_hash=?, atualizado_em=? WHERE id=?",
            (confianca, motivo, relatorio_hash, db.agora(), match_id),
        )
        jogador = db.um("SELECT id, nome FROM players WHERE id = ?", (partida["player_id"],))
        dados_jogador = {"id": jogador["id"], "nome": jogador["nome"]} if jogador else {}
        tarefas.add_task(discord.banimento, webhook_de(partida["player_id"]), dados_jogador,
                         {"id": match_id, "valor_centavos": partida["valor_centavos"],
                          "confidence": confianca, "motivo": motivo, "wo": 1},
                         [{"probe_id": p["id"]} for p in derivados], relatorio_hash, None)
        return {"estado": "w_o_externo", "confidence": confianca, "motivo": motivo,
                "relatorio": relatorio_hash, "match_id": match_id}

    todos = _probes_de_rede(match_id)
    if db.um("SELECT 1 AS x FROM heartbeats WHERE device_id = ? AND traced = 1"
             " AND criado_em >= ? LIMIT 1",
             (partida["device_id"], partida["criado_em"])):
        todos.append(probe("debugger_ptraced", "B", "suspeito",
                           "P_TRACED durante a partida"))

    decisao = scoring.avaliar(todos, risco_alto=bool(partida["risco_alto"]),
                                   pesos=pesos_efetivos(bucket_do_match(partida["id"])))
    _aplicar_decisao(partida, decisao, tarefas, relatorio_hash)

    db.executar(
        "UPDATE matches SET relatorio = ?, relatorio_hash = ? WHERE id = ?",
        (json.dumps({"hash": relatorio_hash, "corpo": corpo}, ensure_ascii=False)[:200000],
         relatorio_hash, match_id),
    )

    return {
        "estado": decisao["estado"],
        "confidence": decisao["confidence"],
        "motivo": decisao["motivo"],
        "relatorio": relatorio_hash,
        "baldes": _classificar_baldes(todos),
        "request_hash": hashlib.sha256(dados_corpo).hexdigest(),
        "match_id": match_id,
        # P8: o relatório ecoa a tabela inteira, não só o que coube na verificação.
        "tabela_pesos": {
            pid: {"peso": peso, "metodo": scoring.METODO.get(pid, "?")}
            for pid, peso in sorted(scoring.PESOS.items())
        },
        "limiares": {"ban": scoring.LIMIAR_BAN, "fila": scoring.LIMIAR_FILA},
        "pesos_total": len(scoring.PESOS),
        # A5: separa por teste de bancada e expõe o que não tem teste.
        "cobertura": {
            "por_teste": {teste: sorted(probes) for teste, probes in COBERTURA_BANCADA.items()},
            "sem_teste": sorted(set(scoring.PESOS) - _TESTADOS),
        },
    }


# --------------------------------------------------------------------------- print
@app.post("/api/match/end")
def encerrar_partida(corpo: FimIn, request: Request, tarefas: BackgroundTasks) -> dict:
    """Reamostragem obrigatória no fim: é a autoridade final sobre a classe externa."""
    limitar(request)
    partida = db.um("SELECT * FROM matches WHERE id = ?", (corpo.match_id,))
    if not partida:
        raise HTTPException(404, "partida inexistente")
    if partida["device_id"] != corpo.device_id:
        raise HTTPException(403, "device não é o da partida")
    erro_amostra = amostra_valida(corpo.amostra_ts)
    if erro_amostra:
        raise HTTPException(409, erro_amostra)

    # P7: guard expirou no meio da partida → sem_amostra_final, nunca W.O.
    if corpo.perfil_expirado and partida["estado"] != "encerrada":
        db.executar(
            "UPDATE matches SET estado='encerrada', decisao='sem_amostra_final', wo=0,"
            " motivo=?, atualizado_em=? WHERE id=?",
            ("assinatura do guard expirou durante a partida — decide o árbitro",
             db.agora(), corpo.match_id),
        )
        db.executar("UPDATE players SET carteira_travada = 1 WHERE id = ?",
                    (partida["player_id"],))
        return {"estado": "sem_amostra_final", "confidence": 0.0,
                "motivo": "assinatura do guard expirou na partida", "match_id": corpo.match_id}

    if corpo.duracao_ms:
        inicio_partida = partida["criado_em"]
        try:
            inicio_dt = datetime.fromisoformat(inicio_partida)
            servidor_ms = int((datetime.now(timezone.utc) - inicio_dt).total_seconds() * 1000)
            cliente_ms = int(corpo.duracao_ms)
            if servidor_ms > 20000 and cliente_ms > 0:
                desvio = abs(servidor_ms - cliente_ms) / servidor_ms
                if desvio > 0.03:
                    probes_duracao = [probe(
                        "duracao_divergente", "tempo", "suspeito",
                        f"cliente={cliente_ms} ms servidor={servidor_ms} ms",
                    )]
                    db.executar("INSERT INTO probes (match_id, probe_id, family, estado, detalhe,"
                                " peso, origem, criado_em) VALUES (?,?,?,?,?,?,?,?)",
                                (corpo.match_id, "duracao_divergente", "tempo", "suspeito",
                                 f"cliente={cliente_ms} servidor={servidor_ms}", 0.70,
                                 "servidor", db.agora()))
        except ValueError:
            pass

    finais: list[dict] = []
    for item in corpo.probes:
        if not isinstance(item, dict):
            continue
        pid = str(item.get("id", ""))
        if pid not in scoring.PESOS:
            continue
        estado = str(item.get("state", "indeterminado"))
        if estado not in ("ok", "suspeito", "indeterminado"):
            estado = "indeterminado"
        finais.append(probe(pid, str(item.get("family", "?")), estado,
                            str(item.get("detail", ""))[:300]))
    _gravar_probes(corpo.match_id, finais, "servidor")

    # Anti-forense: replay é a prova de que a partida aconteceu de fato.
    higiene_fim: list[dict] = []
    replay = (corpo.replay_id or "").strip()
    if not replay:
        higiene_fim.append(probe("replay_ausente", "higiene", "suspeito",
                                 "/match/end sem replay_id"))
    else:
        anterior = db.um(
            "SELECT replay_id FROM matches WHERE player_id = ? AND id <> ?"
            " AND replay_id IS NOT NULL ORDER BY criado_em DESC LIMIT 1",
            (partida["player_id"], corpo.match_id),
        )
        if anterior and anterior["replay_id"] == replay:
            higiene_fim.append(probe("replay_repetido", "higiene", "suspeito",
                                     "mesmo replay_id de uma partida anterior"))
        db.executar("UPDATE matches SET replay_id = ? WHERE id = ?", (replay, corpo.match_id))
    _gravar_probes(corpo.match_id, higiene_fim, "servidor")

    encerrado = db.agora()
    db.executar(
        "UPDATE matches SET encerrado_em = ?, recebido_em = ?, boot_end_min = ?,"
        " atualizado_em = ? WHERE id = ?",
        (encerrado, int(time.time()), corpo.boot_uptime_min, encerrado, corpo.match_id),
    )
    partida = db.um("SELECT * FROM matches WHERE id = ?", (corpo.match_id,))

    inicio_ts = int(datetime.fromisoformat(partida["criado_em"]).timestamp())
    fim_ts = int(datetime.fromisoformat(encerrado).timestamp())
    eventos = [
        {**evento, "dentro_da_partida": inicio_ts <= int(evento["ts"]) <= fim_ts}
        for evento in corpo.eventos_tela
        if isinstance(evento, dict) and isinstance(evento.get("ts"), (int, float))
    ]

    todos = _probes_de_rede(corpo.match_id)
    dispositivo = db.um("SELECT modelo FROM devices WHERE device_id = ?", (corpo.device_id,))
    derivados, acao = perifericos.derivar(
        todos,
        str(partida["tier"] or "mobile"),
        str(partida["declaracao"] or "mobile"),
        eventos,
        None,
        False,
        devmode_incerto=corpo.devmode_incerto,
        maquina=(dispositivo["modelo"] if dispositivo else ""),
    )
    _gravar_probes(corpo.match_id, derivados, "servidor")

    externos = {"mouse_externo", "teclado_externo", "controle_externo",
                "segunda_tela", "tela_capturada"}
    tem_externo = bool(externos & {p["id"] for p in _probes_de_rede(corpo.match_id)
                                   if p["state"] == "suspeito"})
    tunel_min = 0.0
    if partida["primeiro_heartbeat"]:
        try:
            tunel_min = (datetime.now(timezone.utc)
                         - datetime.fromisoformat(partida["primeiro_heartbeat"])).total_seconds() / 60
        except ValueError:
            tunel_min = 0.0
    derivados_higiene, acao_higiene = higiene.agregar(
        _probes_de_rede(corpo.match_id),
        str(partida["tier"] or "mobile"),
        tem_externo,
        boot_uptime_min=corpo.boot_uptime_min or partida["boot_start_min"],
        tunel_idade_min=tunel_min,
    )
    _gravar_probes(corpo.match_id, derivados_higiene, "servidor")
    if acao_higiene == "wo" and not acao:
        acao = "wo"

    if acao == "wo":
        confianca = round(min(1.0, scoring.PESOS.get("externo_provavel", 0.6) + 0.2), 3)
        motivo = "externo_provavel na reamostragem final — W.O. declarado"
        db.executar(
            "UPDATE matches SET estado='encerrada', decisao='w_o_externo', wo=1,"
            " confidence=?, motivo=?, atualizado_em=? WHERE id=?",
            (confianca, motivo, encerrado, corpo.match_id),
        )
        return {"estado": "w_o_externo", "confidence": confianca, "motivo": motivo,
                "match_id": corpo.match_id}

    decisao = scoring.avaliar(_probes_de_rede(corpo.match_id),
                              risco_alto=bool(partida["risco_alto"]),
                              pesos=pesos_efetivos(bucket_do_match(partida["id"])))
    _aplicar_decisao(partida, decisao, tarefas)
    return {"estado": decisao["estado"], "confidence": decisao["confidence"],
            "motivo": decisao["motivo"], "match_id": corpo.match_id}


@app.post("/api/print")
async def enviar_print(tarefas: BackgroundTasks, device_id: str = Form(...),
                       player_id: str = Form(""), ocr: str = Form(""),
                       capturado_em: str = Form(""), largura: int = Form(0),
                       imagem: UploadFile = ...) -> dict:
    if not db.um("SELECT 1 AS x FROM devices WHERE device_id = ?", (device_id,)):
        raise HTTPException(401, "device não registrado")
    dados = await imagem.read()
    if len(dados) > 12 * 1024 * 1024:
        raise HTTPException(413, "imagem acima de 12 MB")
    if not dados[:4] in (b"\x89PNG", b"\xff\xd8\xff\xe0", b"\xff\xd8\xff\xe1"):
        raise HTTPException(415, "envie PNG ou JPEG")
    PRINTS.mkdir(parents=True, exist_ok=True)
    nome = f"{uuid.uuid4().hex}.jpg"
    (PRINTS / nome).write_bytes(dados)
    resumo = hashlib.sha256(dados).hexdigest()
    db.executar(
        "INSERT INTO prints (player_id, device_id, arquivo, sha256, criado_em) VALUES (?,?,?,?,?)",
        (player_id or None, device_id, nome, resumo, db.agora()),
    )

    # OCR só vale para print da sessão: carimbo recente, resolução de tela real e
    # termos em pt-BR e inglês. Print é forjável; sem esses filtros vira ruído.
    achado = None
    sessao_ok = False
    if capturado_em:
        try:
            quando = datetime.fromisoformat(capturado_em.replace("Z", "+00:00"))
            sessao_ok = (datetime.now(timezone.utc) - quando).total_seconds() <= 600
        except ValueError:
            sessao_ok = False
    if largura and largura < 1000:
        sessao_ok = False

    if ocr and player_id and sessao_ok:
        texto = ocr.lower()
        termos = (
            "usando um modificador", "using a modifier", "modifier", "mod menu",
            "menu mod", "aimbot", "wallhack", "auto head", "auto aim",
        )
        achado = next((termo for termo in termos if termo in texto), None)

    if achado and player_id:
        partida = _partida_em_checagem(player_id)
        if partida:
            _sinalizar(partida, probe(
                "ocr_modifier", "C", "suspeito", f"OCR do lobby encontrou '{achado}'",
            ), tarefas)

    # Vínculo de conta: o UID lido no lobby tem que ser o do jogador registrado.
    uid_lido = None
    if ocr and player_id and sessao_ok:
        encontrado = re.search(r"\b\d{6,12}\b", ocr)
        if encontrado:
            uid_lido = encontrado.group(0)
    if uid_lido and player_id:
        jogador_uid = db.um("SELECT uid_freefire FROM players WHERE id = ?", (player_id,))
        partida = _partida_em_checagem(player_id)
        if partida and jogador_uid and jogador_uid["uid_freefire"]:
            if uid_lido != str(jogador_uid["uid_freefire"]):
                _sinalizar(partida, probe(
                    "uid_divergente", "E", "suspeito",
                    f"OCR leu UID {uid_lido}, registrado {jogador_uid['uid_freefire']}",
                ), tarefas)
        elif partida and jogador_uid:
            _sinalizar(partida, probe(
                "uid_desconhecido", "E", "indeterminado",
                "jogador sem UID registrado — vínculo de conta não verificável",
            ), tarefas)

    return {"ok": True, "sha256": resumo, "ocr": achado, "uid": uid_lido}


@app.get("/api/print/{nome}")
def ver_print(nome: str, _: str = Depends(exigir_admin)):
    alvo = (PRINTS / Path(nome).name).resolve()
    if not alvo.exists():
        raise HTTPException(404, "print inexistente")
    from fastapi.responses import FileResponse
    return FileResponse(alvo)


# --------------------------------------------------------------------------- contestação
@app.post("/api/appeal")
def contestar(corpo: AppealIn) -> dict:
    partida = db.um("SELECT id, player_id FROM matches WHERE id = ?", (corpo.match_id,))
    if not partida:
        raise HTTPException(404, "partida inexistente")
    db.executar(
        "INSERT INTO appeals (match_id, texto, criado_em) VALUES (?,?,?)",
        (corpo.match_id, corpo.texto[:8000], db.agora()),
    )
    db.executar("UPDATE players SET carteira_travada = 1 WHERE id = ?", (partida["player_id"],))
    return {"ok": True, "janela_horas": 48}


# --------------------------------------------------------------------------- rede
def baseline_ja4() -> set[str]:
    total = db.um("SELECT COALESCE(SUM(n),0) AS n FROM ja4_baseline")
    minimo = netrules.config().get("ja4_aprendizado_n", 50)
    if not total or total["n"] < minimo:
        return set()
    return {linha["ja4"] for linha in db.consultar("SELECT ja4 FROM ja4_baseline")}


class RTTIn(BaseModel):
    player_id: str | None = None
    vip: str | None = None
    rtt_ms: float


@app.post("/api/rtt")
def registrar_rtt(corpo: RTTIn, request: Request, tarefas: BackgroundTasks) -> dict:
    """RTT medido NO SERVIDOR (ping pelo túnel). O iOS suspende o app em background,
    então cronômetro do app não vale como medida de rede."""
    exigir_token(request)
    jogador = None
    if corpo.player_id:
        jogador = db.um("SELECT id FROM players WHERE id = ?", (corpo.player_id,))
    elif corpo.vip:
        jogador = db.um("SELECT id FROM players WHERE vip = ?", (corpo.vip,))
    if not jogador:
        raise HTTPException(404, "jogador/VIP não encontrado")

    db.executar("UPDATE players SET rtt_ms = ?, rtt_visto = ? WHERE id = ?",
                (corpo.rtt_ms, db.agora(), jogador["id"]))
    if corpo.rtt_ms > RTT_MAX_MS:
        partida = _partida_em_checagem(jogador["id"])
        if partida:
            _sinalizar(partida, probe(
                "rtt_tunel_alto", "D", "suspeito",
                f"RTT medido no servidor: {corpo.rtt_ms:.0f} ms (limite {RTT_MAX_MS:.0f})",
            ), tarefas)
    return {"ok": True, "rtt_ms": corpo.rtt_ms}


class CompIn(BaseModel):
    match_id: str
    desvio_graus: float
    aquisicao_ms: float
    engajamentos: int
    headshot: float | None = None


@app.post("/api/comportamental")
def comportamental(corpo: CompIn, request: Request, tarefas: BackgroundTasks) -> dict:
    """Métricas de replay fornecidas pelo analista. Único caminho contra HID invisível."""
    exigir_token(request)
    partida = db.um("SELECT * FROM matches WHERE id = ?", (corpo.match_id,))
    if not partida:
        raise HTTPException(404, "partida inexistente")
    if corpo.engajamentos >= 3 and corpo.desvio_graus < 1.5 and corpo.aquisicao_ms < 120:
        liberado = flick_liberado()
        _sinalizar(partida, probe(
            "flick_sobrenatural", "C", "suspeito" if liberado else "indeterminado",
            f"desvio {corpo.desvio_graus:.2f}° e aquisição {corpo.aquisicao_ms:.0f} ms"
            f" em {corpo.engajamentos} engajamentos"
            + ("" if liberado else " — contexto até 30 partidas medidas (ROC)"),
        ), tarefas)
        return {"ok": True, "engajamentos": corpo.engajamentos, "gatilho": liberado}
    return {"ok": True, "engajamentos": corpo.engajamentos, "gatilho": False}


@app.post("/api/net/saude")
def saude_zeek(request: Request) -> dict:
    """Ping do zeek_ingest. Sem isto por 60 s, o matchmaking fecha."""
    exigir_token(request)
    db.executar(
        "INSERT INTO servico_saude (nome, visto_em) VALUES ('zeek', ?)"
        " ON CONFLICT(nome) DO UPDATE SET visto_em = excluded.visto_em",
        (db.agora(),),
    )
    return {"ok": True, "zeek_vivo": zeek_vivo()}


@app.post("/api/baseline/imagens")
async def baseline_imagens(request: Request) -> dict:
    """Recebe a lista de UUIDs de um aparelho limpo. Só com token; nunca automático."""
    exigir_token(request)
    corpo = await request.json()
    ios = str(corpo.get("ios", "")).strip()
    versao = str(corpo.get("versao", "")).strip()
    imagens = corpo.get("imagens") or []
    if not ios or not versao or not isinstance(imagens, list):
        raise HTTPException(400, "ios, versao e imagens são obrigatórios")
    agora = db.agora()
    gravadas = 0
    for item in imagens[:600]:
        if not isinstance(item, str):
            continue
        partes = item.split(" ", 1)
        uuid_img = partes[0].strip().lower()
        if not uuid_img or uuid_img == "sem-uuid":
            continue
        nome = partes[1].strip() if len(partes) > 1 else ""
        db.executar(
            "INSERT OR IGNORE INTO image_baseline (ios, versao_app, uuid, nome, criado_em)"
            " VALUES (?,?,?,?,?)",
            (ios, versao, uuid_img, nome, agora),
        )
        gravadas += 1
    return {"ok": True, "gravadas": gravadas, "ios": ios, "versao": versao}


@app.post("/api/net/event")
def evento_rede(corpo: dict, request: Request, tarefas: BackgroundTasks) -> dict:
    exigir_token(request)
    vip = str(corpo.get("vip", ""))
    jogador = db.um("SELECT id, nome FROM players WHERE vip = ?", (vip,))
    player_id = jogador["id"] if jogador else None

    db.executar(
        """INSERT INTO network_events (player_id, vip, proto, dst, dport, sni, alpn, ja4, bytes, criado_em)
           VALUES (?,?,?,?,?,?,?,?,?,?)""",
        (player_id, vip, corpo.get("proto"), corpo.get("dst"), corpo.get("dport"),
         corpo.get("sni"), corpo.get("alpn"), corpo.get("ja4"), corpo.get("bytes"), db.agora()),
    )

    probes = netrules.avaliar(corpo, baseline_ja4())
    if not probes or not player_id:
        return {"ok": True, "probes": [p["id"] for p in probes]}

    partida = db.um(
        """SELECT * FROM matches WHERE player_id = ? AND estado = 'em_checagem'
           ORDER BY criado_em DESC LIMIT 1""",
        (player_id,),
    )
    if not partida:
        return {"ok": True, "probes": [p["id"] for p in probes], "partida": None}

    _gravar_probes(partida["id"], probes, "zeek")
    decisao = scoring.avaliar(_probes_de_rede(partida["id"]),
                              risco_alto=bool(partida["risco_alto"]),
                              pesos=pesos_efetivos(bucket_do_match(partida["id"])))
    _aplicar_decisao(partida, decisao, tarefas)
    return {"ok": True, "probes": [p["id"] for p in probes], "estado": decisao["estado"],
            "confidence": decisao["confidence"]}


@app.post("/api/ja4/baseline")
def aprender_ja4(corpo: dict, request: Request) -> dict:
    exigir_token(request)
    ja4 = str(corpo.get("ja4", "")).strip()
    if not ja4:
        raise HTTPException(400, "ja4 obrigatório")
    db.executar(
        """INSERT INTO ja4_baseline (ja4, n, criado_em) VALUES (?,1,?)
           ON CONFLICT(ja4) DO UPDATE SET n = n + 1""",
        (ja4, db.agora()),
    )
    return {"ok": True, "total": db.um("SELECT COALESCE(SUM(n),0) AS n FROM ja4_baseline")["n"]}


# --------------------------------------------------------------------------- manifesto
@app.post("/api/manifest")
async def publicar_manifesto(request: Request) -> dict:
    exigir_token(request)
    corpo = await request.json()
    versao = str(corpo.get("versao", "")).strip()
    if not versao or not corpo.get("bundle"):
        raise HTTPException(400, "versao e bundle são obrigatórios")
    db.executar(
        "INSERT OR REPLACE INTO manifests (versao, payload, criado_em) VALUES (?,?,?)",
        (versao, json.dumps(corpo, ensure_ascii=False), db.agora()),
    )
    return {"ok": True, "versao": versao, "ranges": len(corpo.get("ranges") or [])}


@app.get("/api/manifest")
def ler_manifesto() -> dict:
    manifesto = manifesto_atual()
    if not manifesto:
        raise HTTPException(404, "nenhum manifesto")
    publico = {chave: manifesto.get(chave) for chave in
               ("versao", "bundle", "team", "tamanho", "cdhash_sha1", "text_sha256", "atualizado_em")}
    publico["ranges_total"] = len(manifesto.get("ranges") or [])
    return publico


# --------------------------------------------------------------------------- painel
@app.get("/admin", response_class=HTMLResponse)
def painel(_: str = Depends(exigir_admin)) -> HTMLResponse:
    return HTMLResponse((RAIZ / "static" / "admin.html").read_text(encoding="utf-8"))


@app.get("/admin/painel", response_class=HTMLResponse)
def painel_novo(_: str = Depends(exigir_admin)) -> HTMLResponse:
    """Painel novo: visão geral, partidas, probes, T12, auditoria e bundles."""
    return HTMLResponse((RAIZ / "static" / "admin.html").read_text(encoding="utf-8"))


@app.get("/ref/painel/{match_id}", response_class=HTMLResponse)
def painel_arbitro(match_id: str, _: str = Depends(exigir_admin)) -> HTMLResponse:
    """G2: uma linha por jogador, verde/vermelho com motivo. Sem W.O. aqui."""
    partida = db.um("SELECT * FROM matches WHERE id = ?", (match_id,))
    if not partida:
        raise HTTPException(404, "partida inexistente")

    jogador = db.um("SELECT id, nome FROM players WHERE id = ?", (partida["player_id"],))
    dispositivo = db.um("SELECT * FROM devices WHERE device_id = ?", (partida["device_id"],))
    hb = db.um(
        "SELECT criado_em, tunel, assinado FROM heartbeats WHERE device_id = ?"
        " ORDER BY id DESC LIMIT 1",
        (partida["device_id"],),
    )
    linhas: list[tuple[str, bool, str]] = []
    if jogador:
        motivos: list[str] = []
        if not hb or not recente(hb["criado_em"], 10):
            motivos.append("heartbeat velho")
        if not hb or not hb["tunel"]:
            motivos.append("sem túnel")
        if not hb or not hb["assinado"]:
            motivos.append("heartbeat não assinado")
        horas = dispositivo["assinatura_horas"] if dispositivo else None
        if horas is None:
            motivos.append("validade desconhecida")
        elif horas < 2:
            motivos.append(f"assinatura {horas:.1f} h")
        linhas.append((jogador["nome"], not motivos, "; ".join(motivos) or "pronto"))

    corpo = "".join(
        f"<tr><td>{nome}</td><td class='{'ok' if pronto else 'ruim'}'>"
        f"{'verde' if pronto else 'vermelho'}</td><td>{motivo}</td></tr>"
        for nome, pronto, motivo in linhas
    )
    habilitado = all(pronto for _, pronto, _ in linhas) and bool(linhas)
    return HTMLResponse(f"""<!doctype html><html lang="pt-BR"><head><meta charset="utf-8">
<title>Moon Guard — admissão {match_id}</title>
<style>body{{background:#0b0f14;color:#e8eef5;font:14px system-ui;padding:24px}}
table{{width:100%;border-collapse:collapse}}td,th{{padding:10px;border-bottom:1px solid #1e2833;text-align:left}}
.ok{{color:#35d07f}}.ruim{{color:#e85c5c}}
button{{margin-top:18px;padding:12px 18px;border:0;border-radius:10px;font-weight:700;
background:{'#35d07f' if habilitado else '#1a232e'};color:{'#04140c' if habilitado else '#4d5c6d'}}}
</style></head><body>
<h1>Admissão — partida {match_id}</h1>
<table><tr><th>Jogador</th><th>Estado</th><th>Motivo</th></tr>{corpo}</table>
<button {'disabled' if not habilitado else ''}>{'Iniciar partida' if habilitado else 'Bloqueado: há jogador em vermelho'}</button>
</body></html>""")


@app.get("/caso/{caso_id}")
def baixar_caso(caso_id: str, k: str = ""):
    """H8: caso de prova (JSONL gzip). Retenção de 90 dias."""
    if not TOKEN or not hmac.compare_digest(k, _token_caso(caso_id)):
        raise HTTPException(403, "token do caso inválido")
    linha = db.um("SELECT * FROM casos WHERE id = ?", (caso_id,))
    if not linha:
        raise HTTPException(404, "caso inexistente")
    if not recente(linha["criado_em"], 90 * 86400):
        raise HTTPException(410, "caso expirado (retenção de 90 dias)")
    alvo = Path(linha["arquivo"])
    if not alvo.exists():
        raise HTTPException(404, "arquivo do caso ausente")
    return FileResponse(alvo, filename=alvo.name, media_type="application/gzip")


class ProbeConfigIn(BaseModel):
    sombra: bool | None = None
    ativo: bool | None = None
    peso: float | None = None


@app.get("/caso/{caso_id}/ver", response_class=HTMLResponse)
def caso_html(caso_id: str, k: str = "") -> HTMLResponse:
    """Caso de prova em HTML, para o árbitro ler sem baixar gzip."""
    if not TOKEN or not hmac.compare_digest(k, _token_caso(caso_id)):
        raise HTTPException(403, "token do caso inválido")
    linha = db.um("SELECT * FROM casos WHERE id = ?", (caso_id,))
    if not linha:
        raise HTTPException(404, "caso inexistente")
    if not recente(linha["criado_em"], 90 * 86400):
        raise HTTPException(410, "caso expirado")
    bruto = gzip.decompress(Path(linha["arquivo"]).read_bytes()).decode("utf-8")
    linhas = [json.loads(l) for l in bruto.splitlines() if l.strip()]
    def linha_html(item: dict) -> str:
        if item.get("kind") == "timeline":
            pares = "".join(
                f"<tr><td>{html.escape(str(c))}</td><td>{html.escape(str(v))}</td></tr>"
                for c, v in item.items() if c != "kind"
            )
            return f"<table>{pares}</table>"
        return ("<tr><td>" + html.escape(str(item.get("probe_id", "")))
                + "</td><td>" + html.escape(str(item.get("estado", "")))
                + "</td><td>" + html.escape(str(item.get("peso", "")))
                + "</td><td>" + html.escape(str(item.get("detalhe", ""))[:200])
                + "</td></tr>")
    corpo = "".join(linha_html(i) for i in linhas)
    return HTMLResponse(f"""<!doctype html><html lang="pt-BR"><head><meta charset="utf-8">
<title>Caso {caso_id}</title><style>body{{background:#0b0f14;color:#e8eef5;font:13px system-ui;padding:20px}}
table{{width:100%;border-collapse:collapse;margin:8px 0}}td{{border-bottom:1px solid #1e2833;padding:6px}}
h1{{font-size:16px}}</style></head><body>
<h1>Caso {caso_id} — partida {html.escape(str(linha['match_id']))}</h1>
<p>sha256 do JSONL: <code>{html.escape(linha['sha256'])}</code> · criado em {html.escape(linha['criado_em'])}</p>
<table>{corpo}</table></body></html>""")


class T12In(BaseModel):
    device_id: str
    ios: str = "?"
    maquina: str = "?"
    abertura: int = 0
    linhas: str


class VotoIn(BaseModel):
    voto: str
    motivo: str = ""
    arbitro: str | None = None


class SuspenderIn(BaseModel):
    motivo: str
    minutos: int = 10


@app.post("/admin/api/partida/{match_id}/suspender")
def admin_suspender(match_id: str, corpo: SuspenderIn, _: str = Depends(exigir_admin)) -> dict:
    """H7: árbitro suspende até 10 min, com motivo escrito; W.O. é final."""
    partida = db.um("SELECT id, estado FROM matches WHERE id = ?", (match_id,))
    if not partida:
        raise HTTPException(404, "partida inexistente")
    minutos = max(1, min(10, int(corpo.minutos)))
    ate = (datetime.now(timezone.utc) + timedelta(minutes=minutos)).isoformat(timespec="seconds")
    db.executar(
        "UPDATE matches SET estado='suspensa', suspensa_ate=?, motivo_suspensao=?,"
        " atualizado_em=? WHERE id=?",
        (ate, corpo.motivo[:400], db.agora(), match_id),
    )
    _auditar(request, "suspender", match_id, f"{minutos} min: {corpo.motivo[:120]}")
    return {"ok": True, "suspensa_ate": ate, "minutos": minutos}


@app.get("/admin/api/probes")
def admin_probes(_: str = Depends(exigir_admin)) -> dict:
    linhas = db.consultar("SELECT * FROM probe_config ORDER BY probe_id")
    return {"probes": [dict(l) for l in linhas], "total": len(scoring.PESOS)}


@app.post("/admin/api/probes/{probe_id}")
def admin_configurar_probe(probe_id: str, corpo: ProbeConfigIn, request: Request,
                           _: str = Depends(exigir_admin)) -> dict:
    if probe_id not in scoring.PESOS:
        raise HTTPException(404, "probe inexistente no motor")
    atual = db.um("SELECT * FROM probe_config WHERE probe_id = ?", (probe_id,))
    sombra = int(corpo.sombra) if corpo.sombra is not None else (atual["sombra"] if atual else 0)
    ativo = int(corpo.ativo) if corpo.ativo is not None else (atual["ativo"] if atual else 1)
    peso = corpo.peso if corpo.peso is not None else (atual["peso"] if atual else scoring.PESOS[probe_id])
    if peso is not None and not 0.0 <= float(peso) <= 1.0:
        raise HTTPException(400, "peso fora de 0..1")
    db.executar(
        "INSERT INTO probe_config (probe_id, peso, sombra, ativo, atualizado_em)"
        " VALUES (?,?,?,?,?) ON CONFLICT(probe_id) DO UPDATE SET"
        " peso=excluded.peso, sombra=excluded.sombra, ativo=excluded.ativo,"
        " atualizado_em=excluded.atualizado_em",
        (probe_id, float(peso) if peso is not None else None, sombra, ativo, db.agora()),
    )
    _auditar(request, "probe_config", probe_id,
             f"sombra={sombra} ativo={ativo} peso={peso}")
    return {"ok": True, "probe": probe_id, "sombra": bool(sombra),
            "ativo": bool(ativo), "peso": peso}


def _auto_sombra(match_id: str, request: Request) -> list[str]:
    """Métrica por probe: reversão > 5% com pelo menos 5 bans cai para sombra."""
    afetados: list[str] = []
    for linha in db.consultar(
        "SELECT DISTINCT probe_id FROM probes WHERE match_id = ? AND estado = 'suspeito'",
        (match_id,),
    ):
        pid = linha["probe_id"]
        banidos = db.um(
            "SELECT COUNT(DISTINCT match_id) AS n FROM probes"
            " WHERE probe_id = ? AND estado = 'suspeito'",
            (pid,),
        )
        reversos = db.um(
            "SELECT COUNT(DISTINCT p.match_id) AS n FROM probes p"
            " JOIN appeals a ON a.match_id = p.match_id"
            " WHERE p.probe_id = ? AND p.estado = 'suspeito' AND a.estado = 'aceita'",
            (pid,),
        )
        total = int(banidos["n"] or 0)
        ruins = int(reversos["n"] or 0)
        if total >= 5 and ruins / total > 0.05:
            db.executar(
                "INSERT INTO probe_config (probe_id, peso, sombra, ativo, coorte, atualizado_em)"
                " VALUES (?,?,?,?,?,?) ON CONFLICT(probe_id) DO UPDATE SET"
                " sombra=1, atualizado_em=excluded.atualizado_em",
                (pid, None, 1, 1, 0, db.agora()),
            )
            _auditar(request, "auto_sombra", pid,
                     f"reversões {ruins}/{total} acima de 5%")
            afetados.append(pid)
    return afetados


class AppealDecisaoIn(BaseModel):
    estado: str


@app.post("/admin/api/appeal/{appeal_id}")
def admin_resolver_appeal(appeal_id: int, corpo: AppealDecisaoIn,
                          request: Request, _: str = Depends(exigir_admin)) -> dict:
    if corpo.estado not in ("aceita", "negada"):
        raise HTTPException(400, "estado inválido")
    linha = db.um("SELECT * FROM appeals WHERE id = ?", (appeal_id,))
    if not linha:
        raise HTTPException(404, "apelação inexistente")
    db.executar("UPDATE appeals SET estado = ? WHERE id = ?",
                (corpo.estado, appeal_id))
    _auditar(request, "appeal", str(appeal_id), corpo.estado)
    sombras = _auto_sombra(linha["match_id"], request) if corpo.estado == "aceita" else []
    return {"ok": True, "estado": corpo.estado, "sombreados": sombras}


@app.post("/diag/t12")
def diag_t12(corpo: T12In, request: Request) -> dict:
    """T12: bancada de introspecção. Mesmo token do T1, mesmo rate limit."""
    if not DIAG_TOKEN or request.headers.get("x-diag-token", "") != DIAG_TOKEN:
        raise HTTPException(401, "token de diagnóstico inválido")
    limitar(request, 30)
    if len(corpo.linhas) > 1024 * 1024:
        raise HTTPException(413, "linhas grandes demais")
    db.executar(
        "INSERT INTO t12 (device_id, ios, maquina, abertura, linhas, criado_em)"
        " VALUES (?,?,?,?,?,?)",
        (corpo.device_id, corpo.ios[:20], corpo.maquina[:40],
         int(corpo.abertura), corpo.linhas, db.agora()),
    )
    return {"ok": True, "abertura": int(corpo.abertura)}


def _consenso(match_id: str) -> dict:
    linhas = db.consultar("SELECT arbitro, voto FROM votos WHERE match_id = ?", (match_id,))
    suspeitos = {l["arbitro"] for l in linhas if l["voto"] == "suspeito"}
    limpos = {l["arbitro"] for l in linhas if l["voto"] == "limpo"}
    estado = "pendente"
    if len(suspeitos) >= 2:
        estado = "suspeito"
    elif len(limpos) >= 2:
        estado = "limpo"
    return {"estado": estado, "suspeitos": len(suspeitos), "limpos": len(limpos),
            "votos": len(linhas)}


@app.post("/admin/api/partida/{match_id}/voto")
def votar_partida(match_id: str, corpo: VotoIn, request: Request,
                  _: str = Depends(exigir_admin)) -> dict:
    if corpo.voto not in ("suspeito", "limpo"):
        raise HTTPException(400, "voto inválido")
    partida = db.um("SELECT * FROM matches WHERE id = ?", (match_id,))
    if not partida:
        raise HTTPException(404, "partida inexistente")
    arbitro = (corpo.arbitro or ADMIN_USER)[:40]
    db.executar(
        "INSERT INTO votos (match_id, arbitro, voto, motivo, criado_em) VALUES (?,?,?,?,?)",
        (match_id, arbitro, corpo.voto, corpo.motivo[:300], db.agora()),
    )
    _auditar(request, "voto", match_id, f"{corpo.voto} por {arbitro}")
    consenso = _consenso(match_id)
    if consenso["estado"] == "suspeito":
        ja = db.um("SELECT 1 AS x FROM probes WHERE match_id = ? AND probe_id = 'consenso_arbitro'",
                   (match_id,))
        if not ja:
            db.executar(
                "INSERT INTO probes (match_id, probe_id, family, estado, detalhe, peso,"
                " origem, criado_em) VALUES (?,?,?,?,?,?,?,?)",
                (match_id, "consenso_arbitro", "consenso", "suspeito",
                 f"{consenso['suspeitos']} árbitros independentes", 0.60,
                 "servidor", db.agora()),
            )
    return {"ok": True, "consenso": consenso}


@app.get("/admin/api/partida/{match_id}/voto")
def ler_votos(match_id: str, _: str = Depends(exigir_admin)) -> dict:
    linhas = db.consultar(
        "SELECT arbitro, voto, motivo, criado_em FROM votos WHERE match_id = ?"
        " ORDER BY id DESC", (match_id,))
    return {"consenso": _consenso(match_id), "votos": [dict(l) for l in linhas]}


@app.get("/admin/api/t12")
def admin_t12(_: str = Depends(exigir_admin), limite: int = 200) -> dict:
    linhas = db.consultar(
        "SELECT id, device_id, ios, maquina, abertura, criado_em FROM t12"
        " ORDER BY id DESC LIMIT ?", (max(1, min(limite, 1000)),)
    )
    return {"linhas": [dict(l) for l in linhas]}


@app.get("/admin/api/bundles")
def admin_bundles(_: str = Depends(exigir_admin)) -> dict:
    linhas = db.consultar("SELECT * FROM bundles_proibidos ORDER BY bundle_id")
    return {"bundles": [dict(l) for l in linhas]}


@app.post("/admin/api/bundles")
def admin_add_bundle(corpo: dict, request: Request,
                     _: str = Depends(exigir_admin)) -> dict:
    bundle_id = str(corpo.get("bundle_id", "")).strip()
    if not bundle_id or len(bundle_id) > 120:
        raise HTTPException(400, "bundle_id inválido")
    motivo = str(corpo.get("motivo", ""))[:300]
    db.executar(
        "INSERT INTO bundles_proibidos (bundle_id, motivo, criado_em) VALUES (?,?,?)"
        " ON CONFLICT(bundle_id) DO UPDATE SET motivo=excluded.motivo",
        (bundle_id, motivo, db.agora()),
    )
    _auditar(request, "bundle_add", bundle_id, motivo)
    return {"ok": True, "bundle_id": bundle_id}


@app.delete("/admin/api/bundles/{bundle_id}")
def admin_remove_bundle(bundle_id: str, request: Request,
                        _: str = Depends(exigir_admin)) -> dict:
    db.executar("DELETE FROM bundles_proibidos WHERE bundle_id = ?", (bundle_id,))
    _auditar(request, "bundle_remove", bundle_id, "")
    return {"ok": True}


@app.get("/admin/api/metricas")
def admin_metricas(_: str = Depends(exigir_admin)) -> dict:
    bans = {l["probe_id"]: int(l["n"]) for l in db.consultar(
        "SELECT probe_id, COUNT(DISTINCT match_id) AS n FROM probes"
        " WHERE estado = 'suspeito' GROUP BY probe_id")}
    reversos = {l["probe_id"]: int(l["n"]) for l in db.consultar(
        "SELECT p.probe_id AS probe_id, COUNT(DISTINCT p.match_id) AS n FROM probes p"
        " JOIN appeals a ON a.match_id = p.match_id"
        " WHERE p.estado = 'suspeito' AND a.estado = 'aceita' GROUP BY p.probe_id")}
    linhas = []
    for pid, total in sorted(bans.items(), key=lambda x: -x[1]):
        ruins = reversos.get(pid, 0)
        linhas.append({"probe": pid, "bans": total, "reversoes": ruins,
                       "taxa": round(ruins / total, 4) if total else 0.0})
    return {"probes": linhas[:60], "total_probes": len(bans)}


@app.get("/admin/api/auditoria")
def admin_auditoria(_: str = Depends(exigir_admin), limite: int = 100) -> dict:
    linhas = db.consultar("SELECT * FROM auditoria ORDER BY id DESC LIMIT ?",
                          (max(1, min(limite, 500)),))
    return {"linhas": [dict(l) for l in linhas]}


@app.get("/admin/api/partidas")
def admin_partidas(_: str = Depends(exigir_admin)) -> dict:
    linhas = db.consultar(
        """SELECT m.id, m.estado, m.confidence, m.decisao, m.motivo, m.wo, m.criado_em,
                  p.nome, m.player_id, m.device_id
           FROM matches m LEFT JOIN players p ON p.id = m.player_id
           ORDER BY m.criado_em DESC LIMIT 100"""
    )
    return {"partidas": [dict(l) for l in linhas]}


@app.get("/admin/api/partida/{match_id}")
def admin_partida(match_id: str, _: str = Depends(exigir_admin)) -> dict:
    partida = db.um("SELECT * FROM matches WHERE id = ?", (match_id,))
    if not partida:
        raise HTTPException(404, "partida inexistente")
    probes = db.consultar(
        "SELECT probe_id, family, estado, detalhe, origem FROM probes WHERE match_id = ?", (match_id,)
    )
    ranges = db.consultar(
        "SELECT idx, offset, length, recebido, esperado, ok FROM range_hashes WHERE match_id = ?",
        (match_id,),
    )
    return {
        "partida": dict(partida),
        "probes": [dict(p) for p in probes],
        "ranges": [dict(r) for r in ranges],
    }


class ResolverIn(BaseModel):
    acao: str  # liberar | banir | arquivar
    observacao: str = ""


@app.post("/admin/api/partida/{match_id}/resolver")
def admin_resolver(match_id: str, corpo: ResolverIn, _: str = Depends(exigir_admin)) -> dict:
    partida = db.um("SELECT * FROM matches WHERE id = ?", (match_id,))
    if not partida:
        raise HTTPException(404, "partida inexistente")
    agora = db.agora()
    if corpo.acao == "liberar":
        db.executar(
            "UPDATE matches SET estado='liberada', wo=0, motivo=?, atualizado_em=? WHERE id=?",
            (f"árbitro liberou: {corpo.observacao}"[:400], agora, match_id),
        )
        db.executar("UPDATE players SET carteira_travada = 0 WHERE id = ?", (partida["player_id"],))
    elif corpo.acao == "banir":
        db.executar(
            "UPDATE matches SET estado='encerrada', decisao='banido', wo=1, motivo=?, atualizado_em=? WHERE id=?",
            (f"árbitro baniu: {corpo.observacao}"[:400], agora, match_id),
        )
        db.executar("UPDATE players SET carteira_travada = 1 WHERE id = ?", (partida["player_id"],))
    elif corpo.acao == "arquivar":
        db.executar(
            "UPDATE matches SET estado='encerrada', atualizado_em=? WHERE id=?",
            (agora, match_id),
        )
    else:
        raise HTTPException(400, "ação inválida")
    return {"ok": True, "estado": corpo.acao}


@app.get("/admin/api/contestacoes")
def admin_contestacoes(_: str = Depends(exigir_admin)) -> dict:
    linhas = db.consultar("SELECT * FROM appeals ORDER BY id DESC LIMIT 100")
    return {"contestacoes": [dict(l) for l in linhas]}
