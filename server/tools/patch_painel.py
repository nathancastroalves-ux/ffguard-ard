"""Adiciona a rota /admin/painel servindo o painel novo."""
from pathlib import Path

P = Path(__file__).resolve().parent.parent / "app.py"
t = P.read_text(encoding="utf-8")

antigo = '''@app.get("/admin", response_class=HTMLResponse)
def painel(_: str = Depends(exigir_admin)) -> HTMLResponse:
    return HTMLResponse((RAIZ / "static" / "admin.html").read_text(encoding="utf-8"))'''

novo = antigo + '''


@app.get("/admin/painel", response_class=HTMLResponse)
def painel_novo(_: str = Depends(exigir_admin)) -> HTMLResponse:
    """Painel novo: visão geral, partidas, probes, T12, auditoria e bundles."""
    return HTMLResponse((RAIZ / "static" / "admin.html").read_text(encoding="utf-8"))'''

if "painel_novo" not in t:
    assert antigo in t
    t = t.replace(antigo, novo)
P.write_text(t, encoding="utf-8")
print("ok: rota /admin/painel")
