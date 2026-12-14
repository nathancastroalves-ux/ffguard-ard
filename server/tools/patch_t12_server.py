"""v6.21 — bancada T12: endpoint, tabela e ferramenta de calibração."""
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent

# schema
p = RAIZ / "schema.sql"
t = p.read_text(encoding="utf-8")
if "CREATE TABLE IF NOT EXISTS t12" not in t:
    t += '''
-- T12: uma linha por abertura do app, com o JSONL das camadas 0/1.
CREATE TABLE IF NOT EXISTS t12 (
    id         INTEGER PRIMARY KEY AUTOINCREMENT,
    device_id  TEXT NOT NULL,
    ios        TEXT,
    maquina    TEXT,
    abertura   INTEGER,
    linhas     TEXT NOT NULL,
    criado_em  TEXT NOT NULL
);
'''
p.write_text(t, encoding="utf-8")

# app.py
p = RAIZ / "app.py"
t = p.read_text(encoding="utf-8")
if "class T12In" not in t:
    t = t.replace("class SuspenderIn(BaseModel):", '''class T12In(BaseModel):
    device_id: str
    ios: str = "?"
    maquina: str = "?"
    abertura: int = 0
    linhas: str


class SuspenderIn(BaseModel):''')

if '"/diag/t12"' not in t:
    t = t.replace('@app.get("/admin/api/metricas")', '''@app.post("/diag/t12")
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


@app.get("/admin/api/t12")
def admin_t12(_: str = Depends(exigir_admin), limite: int = 200) -> dict:
    linhas = db.consultar(
        "SELECT id, device_id, ios, maquina, abertura, criado_em FROM t12"
        " ORDER BY id DESC LIMIT ?", (max(1, min(limite, 1000)),)
    )
    return {"linhas": [dict(l) for l in linhas]}


@app.get("/admin/api/metricas")''')
p.write_text(t, encoding="utf-8")
print("ok: endpoint t12")
