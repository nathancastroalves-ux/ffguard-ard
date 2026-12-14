"""Semeia um banco de demonstração para o painel (não usar em produção)."""
import os
import sys
import time
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
os.environ.setdefault("FFGUARD_DB", str(RAIZ / "demo.db"))
os.environ.setdefault("FFGUARD_ADMIN_PASS", "teste")
os.environ.setdefault("FFGUARD_PRINTS", str(Path(os.environ["FFGUARD_DB"]).parent / "demo-prints"))
os.environ.setdefault("FFGUARD_EVIDENCIAS", str(Path(os.environ["FFGUARD_DB"]).parent / "demo-evidencias"))
sys.path.insert(0, str(RAIZ))

import app  # noqa: E402
from app import db  # noqa: E402

db.iniciar()
app.semear_manifesto()
app.semear_bundles()

agora = app.db.agora()
jogadores = [("demo1", "dj"), ("demo2", "rival"), ("demo3", "sniper")]
for pid, nome in jogadores:
    db.executar("INSERT OR IGNORE INTO players (id, nome) VALUES (?,?)", (pid, nome))

partidas = [
    ("m-demo-1", "demo1", "dev-a", "em_checagem", None, 0.42),
    ("m-demo-2", "demo2", "dev-b", "encerrada", "banido", 0.97),
    ("m-demo-3", "demo3", "dev-c", "encerrada", "liberada", 0.10),
    ("m-demo-4", "demo1", "dev-a", "encerrada", "sem_amostra_final", 0.00),
]
for mid, pid, did, estado, decisao, conf in partidas:
    db.executar(
        "INSERT OR REPLACE INTO matches (id, player_id, device_id, estado, decisao,"
        " confidence, criado_em, atualizado_em, capacidade_memoria, origem_guard)"
        " VALUES (?,?,?,?,?,?,?,?,?,?)",
        (mid, pid, did, estado, decisao, conf, agora, agora, "csops", "sideload"),
    )

probes = [
    ("m-demo-2", "unity_divergente", "A", "suspeito", "UnityFramework diverge", 0.90),
    ("m-demo-2", "cdhash_divergente", "A", "suspeito", "cdhash != cron", 1.00),
    ("m-demo-2", "hardware_vm", "C", "suspeito", "hv_vmm_present=1", 0.80),
    ("m-demo-1", "memoria_patchada", "introspecao", "indeterminado", "sem canal", 0.00),
    ("m-demo-3", "fork_escapou", "B", "ok", "sem fork", 0.00),
]
for mid, pid, fam, estado, detalhe, peso in probes:
    db.executar(
        "INSERT INTO probes (match_id, probe_id, family, estado, detalhe, peso, origem, criado_em)"
        " VALUES (?,?,?,?,?,?,?,?)",
        (mid, pid, fam, estado, detalhe, peso, "demo", agora),
    )

config = [
    ("unity_divergente", 0.90, 0, 1, 5),
    ("memoria_patchada", 0.60, 1, 1, 20),
    ("ff_regiao_rwx", 0.75, 1, 1, 0),
]
for pid, peso, sombra, ativo, coorte in config:
    db.executar(
        "INSERT OR REPLACE INTO probe_config (probe_id, peso, sombra, ativo, coorte, atualizado_em)"
        " VALUES (?,?,?,?,?,?)",
        (pid, peso, sombra, ativo, coorte, agora),
    )

for acao, alvo, detalhe in [
    ("auto_sombra", "memoria_patchada", "reversões 2/30 acima de 5%"),
    ("bundle_add", "com.kdt.livecontainer", "LiveContainer"),
    ("suspender", "m-demo-2", "10 min: revisão de replay"),
]:
    db.executar(
        "INSERT INTO auditoria (usuario, acao, alvo, detalhe, ip, criado_em)"
        " VALUES (?,?,?,?,?,?)",
        ("admin", acao, alvo, detalhe, "127.0.0.1", agora),
    )

for abertura in range(1, 4):
    db.executar(
        "INSERT INTO t12 (device_id, ios, maquina, abertura, linhas, criado_em)"
        " VALUES (?,?,?,?,?,?)",
        ("dev-a", "18.7.1", "iPhone12,1", abertura,
         '{"step":"camada0","status":"ok"}\n', agora),
    )

print("demo pronta em", os.environ["FFGUARD_DB"])
