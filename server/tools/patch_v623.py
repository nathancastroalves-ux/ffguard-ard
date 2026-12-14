"""v6.23 — lista de bundles no servidor, devmode e RWX no FF."""
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent

p = RAIZ / "schema.sql"
t = p.read_text(encoding="utf-8")
if "bundles_proibidos" not in t:
    t += '''
-- Catálogo de bundles proibidos, atualizável sem deploy.
CREATE TABLE IF NOT EXISTS bundles_proibidos (
    bundle_id TEXT PRIMARY KEY,
    motivo    TEXT,
    criado_em TEXT NOT NULL
);
'''
p.write_text(t, encoding="utf-8")

p = RAIZ / "app.py"
t = p.read_text(encoding="utf-8")

if "semear_bundles" not in t:
    t = t.replace("def semear_manifesto() -> None:", '''BUNDLES_PADRAO = [
    ("com.kdt.livecontainer", "LiveContainer: roda app sem instalar e injeta tweaks"),
    ("com.iosgods.igamegod", "iGameGod: editor de memória"),
    ("com.opa334.trollstore", "TrollStore: assinatura CoreTrust"),
    ("com.trollstore", "TrollStore: assinatura CoreTrust"),
    ("com.esign.esign", "ESIGN: reassinatura de IPA"),
    ("com.feather.app", "Feather: reassinatura de IPA"),
    ("com.scarlet.app", "Scarlet: reassinatura de IPA"),
]


def semear_bundles() -> None:
    for bundle_id, motivo in BUNDLES_PADRAO:
        db.executar(
            "INSERT OR IGNORE INTO bundles_proibidos (bundle_id, motivo, criado_em)"
            " VALUES (?,?,?)",
            (bundle_id, motivo, db.agora()),
        )


def semear_manifesto() -> None:''')

if '@app.get("/api/bundles")' not in t:
    t = t.replace('@app.get("/api/manifesto")', '''@app.get("/api/bundles")
def bundles_publicos() -> dict:
    linhas = db.consultar("SELECT bundle_id FROM bundles_proibidos ORDER BY bundle_id")
    return {"ids": [l["bundle_id"] for l in linhas]}


@app.get("/api/manifesto")''')

if "admin_bundles" not in t:
    t = t.replace('@app.get("/admin/api/metricas")', '''@app.get("/admin/api/bundles")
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


@app.get("/admin/api/metricas")''')

# chamar semeadura no startup
if "semear_bundles()" not in t.split("def semear_bundles")[0] and "semear_bundles()" not in t:
    t = t.replace("    semear_manifesto()", "    semear_manifesto()\n    semear_bundles()")
p.write_text(t, encoding="utf-8")

import json
p = RAIZ / "data" / "pesos.example.json"
d = json.loads(p.read_text(encoding="utf-8"))
d["probes"]["bundle_proibido"] = {"peso": 0.80, "metodo": "inventario_remoto"}
d["probes"]["devmode_ativo"] = {"peso": 0.05, "metodo": "devmode"}
d["probes"]["ff_regiao_rwx"] = {"peso": 0.75, "metodo": "introspecao_rwx"}
p.write_text(json.dumps(d, indent=2, ensure_ascii=False), encoding="utf-8")

print("ok: v6.23 servidor")
