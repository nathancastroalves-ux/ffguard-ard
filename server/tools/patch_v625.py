"""v6.25 — consenso do árbitro (votos por partida)."""
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent

p = RAIZ / "schema.sql"
t = p.read_text(encoding="utf-8")
if "CREATE TABLE IF NOT EXISTS votos" not in t:
    t += '''
-- v6.25: consenso do árbitro (Synopticon adaptado).
CREATE TABLE IF NOT EXISTS votos (
    id        INTEGER PRIMARY KEY AUTOINCREMENT,
    match_id  TEXT NOT NULL,
    arbitro   TEXT,
    voto      TEXT NOT NULL,
    motivo    TEXT,
    criado_em TEXT NOT NULL
);
'''
p.write_text(t, encoding="utf-8")

p = RAIZ / "app.py"
t = p.read_text(encoding="utf-8")

if "class VotoIn" not in t:
    t = t.replace("class SuspenderIn(BaseModel):", '''class VotoIn(BaseModel):
    voto: str
    motivo: str = ""
    arbitro: str | None = None


class SuspenderIn(BaseModel):''')

if "def votar_partida" not in t:
    t = t.replace("@app.get(\"/admin/api/t12\")", '''def _consenso(match_id: str) -> dict:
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


@app.get("/admin/api/t12")''')
p.write_text(t, encoding="utf-8")

import json
p = RAIZ / "data" / "pesos.example.json"
d = json.loads(p.read_text(encoding="utf-8"))
d["probes"]["consenso_arbitro"] = {"peso": 0.60, "metodo": "consenso"}
p.write_text(json.dumps(d, indent=2, ensure_ascii=False), encoding="utf-8")

print("ok: v6.25 servidor")
