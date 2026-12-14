"""v6.19 — coorte canário, métricas por probe e auto-sombra."""
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent

# schema
p = RAIZ / "schema.sql"
t = p.read_text(encoding="utf-8")
if "coorte" not in t:
    t = t.replace("    ativo         INTEGER NOT NULL DEFAULT 1,",
                  "    ativo         INTEGER NOT NULL DEFAULT 1,\n    coorte        INTEGER NOT NULL DEFAULT 0,")
p.write_text(t, encoding="utf-8")

p = RAIZ / "app.py"
t = p.read_text(encoding="utf-8")

# pesos_efetivos com coorte
antigo = '''def pesos_efetivos() -> dict[str, float]:
    """PESOS do arquivo + overlay do banco: sombra/desligado = não pontua."""
    pesos = dict(scoring.PESOS)
    for linha in db.consultar("SELECT probe_id, peso, sombra, ativo FROM probe_config"):
        pid = linha["probe_id"]
        if not linha["ativo"] or linha["sombra"]:
            pesos.pop(pid, None)
        elif linha["peso"] is not None:
            pesos[pid] = float(linha["peso"])
    return pesos'''
novo = '''def pesos_efetivos(bucket: int | None = None) -> dict[str, float]:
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
    return int(hashlib.sha256(match_id.encode()).hexdigest()[:8], 16) % 100'''
if antigo in t:
    t = t.replace(antigo, novo)
else:
    # tenta versão sem docstring alterada
    inicio = t.find("def pesos_efetivos(")
    fim = t.find("def bucket_do_match") if "def bucket_do_match" in t else t.find("\n\ndef ", inicio + 10)
    if inicio != -1 and fim != -1:
        t = t[:inicio] + novo + "\n\n" + t[fim:]

# usa bucket nos três avaliar
t = t.replace("pesos=pesos_efetivos())", "pesos=pesos_efetivos(bucket_do_match(partida[\"id\"])))")
t = t.replace("pesos=pesos_efetivos(bucket_do_match(partida[\"id\"])))",
              "pesos=pesos_efetivos(bucket_do_match(partida[\"id\"])))")

# resolve appeal + auto-sombra
if "def _auto_sombra" not in t:
    t = t.replace("@app.get(\"/admin/api/auditoria\")", '''def _auto_sombra(match_id: str, request: Request) -> list[str]:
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


@app.get("/admin/api/auditoria")''')
p.write_text(t, encoding="utf-8")
print("ok: v6.19")
