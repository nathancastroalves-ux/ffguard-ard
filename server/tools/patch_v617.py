"""v6.17 — modo sombra, kill switch por probe, auditoria e concorrência de aparelho."""
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent

# schema
p = RAIZ / "schema.sql"
t = p.read_text(encoding="utf-8")
if "CREATE TABLE IF NOT EXISTS probe_config" not in t:
    t += '''
-- v6.17: peso/sombra por probe, editável sem deploy.
CREATE TABLE IF NOT EXISTS probe_config (
    probe_id      TEXT PRIMARY KEY,
    peso          REAL,
    sombra        INTEGER NOT NULL DEFAULT 0,
    ativo         INTEGER NOT NULL DEFAULT 1,
    atualizado_em TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS auditoria (
    id        INTEGER PRIMARY KEY AUTOINCREMENT,
    usuario   TEXT,
    acao      TEXT,
    alvo      TEXT,
    detalhe   TEXT,
    ip        TEXT,
    criado_em TEXT
);
'''
p.write_text(t, encoding="utf-8")

# scoring: pesos injetáveis
p = RAIZ / "scoring.py"
t = p.read_text(encoding="utf-8")
if "pesos: dict[str, float] | None = None" not in t:
    t = t.replace("def avaliar(probes: list[dict], risco_alto: bool = False) -> dict:",
                  "def avaliar(probes: list[dict], risco_alto: bool = False,\n"
                  "            pesos: dict[str, float] | None = None) -> dict:")
    t = t.replace("        peso = PESOS.get(probe.get(\"id\", \"\"))",
                  "        peso = (pesos if pesos is not None else PESOS).get(probe.get(\"id\", \"\"))")
p.write_text(t, encoding="utf-8")

# app: overlay, auditoria, admin probes, concorrência de aparelho
p = RAIZ / "app.py"
t = p.read_text(encoding="utf-8")

if "def pesos_efetivos" not in t:
    t = t.replace("def _probes_de_rede(match_id: str)", '''def pesos_efetivos() -> dict[str, float]:
    """PESOS do arquivo + overlay do banco: sombra/desligado = não pontua."""
    pesos = dict(scoring.PESOS)
    for linha in db.consultar("SELECT probe_id, peso, sombra, ativo FROM probe_config"):
        pid = linha["probe_id"]
        if not linha["ativo"] or linha["sombra"]:
            pesos.pop(pid, None)
        elif linha["peso"] is not None:
            pesos[pid] = float(linha["peso"])
    return pesos


def _auditar(request: Request, acao: str, alvo: str, detalhe: str = "") -> None:
    db.executar(
        "INSERT INTO auditoria (usuario, acao, alvo, detalhe, ip, criado_em)"
        " VALUES (?,?,?,?,?,?)",
        (ADMIN_USER, acao, alvo, detalhe[:500], ip_cliente(request), db.agora()),
    )


def _probes_de_rede(match_id: str)''')

if 'class ProbeConfigIn' not in t:
    t = t.replace("class SuspenderIn(BaseModel):", '''class ProbeConfigIn(BaseModel):
    sombra: bool | None = None
    ativo: bool | None = None
    peso: float | None = None


class SuspenderIn(BaseModel):''')

if "/admin/api/probes" not in t:
    t = t.replace('@app.get("/admin/api/partidas")', '''@app.get("/admin/api/probes")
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


@app.get("/admin/api/auditoria")
def admin_auditoria(_: str = Depends(exigir_admin), limite: int = 100) -> dict:
    linhas = db.consultar("SELECT * FROM auditoria ORDER BY id DESC LIMIT ?",
                          (max(1, min(limite, 500)),))
    return {"linhas": [dict(l) for l in linhas]}


@app.get("/admin/api/partidas")''')

# concorrência de aparelho no preflight
if "aparelho_concorrente" not in t:
    alvo = '    desafio = db.um(\n        "SELECT * FROM desafios WHERE device_id = ? ORDER BY criado_em DESC LIMIT 1",'
    t = t.replace(alvo, '''    heartbeats = db.consultar(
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

''' + alvo)

# auditar suspensão
if "acao=\"suspender\"" not in t:
    t = t.replace('    return {"ok": True, "suspensa_ate": ate, "minutos": minutos}',
                  '    _auditar(request, "suspender", match_id, f"{minutos} min: {corpo.motivo[:120]}")\n'
                  '    return {"ok": True, "suspensa_ate": ate, "minutos": minutos}')

# usar pesos efetivos nos três pontos de decisão
t = t.replace("decisao = scoring.avaliar(_probes_de_rede(partida[\"id\"]),\n                                       risco_alto=bool(partida[\"risco_alto\"]))",
              "decisao = scoring.avaliar(_probes_de_rede(partida[\"id\"]),\n                                       risco_alto=bool(partida[\"risco_alto\"]),\n                                       pesos=pesos_efetivos())")
t = t.replace("decisao = scoring.avaliar(todos, risco_alto=bool(partida[\"risco_alto\"]))",
              "decisao = scoring.avaliar(todos, risco_alto=bool(partida[\"risco_alto\"]),\n                                   pesos=pesos_efetivos())")
t = t.replace("decisao = scoring.avaliar(_probes_de_rede(corpo.match_id),\n                                        risco_alto=bool(partida[\"risco_alto\"]))",
              "decisao = scoring.avaliar(_probes_de_rede(corpo.match_id),\n                                        risco_alto=bool(partida[\"risco_alto\"]),\n                                        pesos=pesos_efetivos())")
p.write_text(t, encoding="utf-8")

print("ok: v6.17 servidor")
