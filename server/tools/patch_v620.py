"""v6.20 — recursos do Unity no cron, comparação no servidor, VM e HTML do caso."""
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent.parent

# cron: recursos_sha256
p = RAIZ / "cron/extract.py"
t = p.read_text(encoding="utf-8")
if "recursos_sha256" not in t:
    alvo = '''    return {
        "versao": versao,'''
    bloco = '''    recursos = None
    try:
        import hashlib as _h
        import struct as _s
        with zipfile.ZipFile(caminho) as pacote:
            prefixo_data = prefixo + "Data/"
            nomes = [n for n in pacote.namelist()
                     if n.startswith(prefixo_data) and not n.endswith("/")]
            itens = []
            for nome in nomes[:40]:
                info = pacote.getinfo(nome)
                with pacote.open(nome) as arquivo:
                    cabeca = arquivo.read(4096)
                itens.append((nome[len(prefixo_data):], info.file_size, cabeca))
            if itens:
                h = _h.sha256()
                for rel, tamanho, cabeca in sorted(itens, key=lambda x: x[0]):
                    h.update(rel.encode())
                    h.update(_s.pack("<Q", tamanho))
                    h.update(cabeca)
                recursos = h.hexdigest()
    except Exception:
        recursos = None

''' + alvo
    t = t.replace(alvo, bloco, 1)
    t = t.replace('"unityframework_sha256": unidade,',
                  '"unityframework_sha256": unidade,\n        "recursos_sha256": recursos,')
p.write_text(t, encoding="utf-8")

# servidor: comparação e pesos
p = RAIZ / "server/app.py"
t = p.read_text(encoding="utf-8")
if "recursos_divergentes" not in t:
    alvo = '    # UnityFramework: hash medido pelo app contra o manifesto do build.'
    bloco = '''    # Recursos (Data/): patch de asset/ESP muda o hash amostrado.
    esperado_recursos = manifesto.get("recursos_sha256") if manifesto else None
    if esperado_recursos:
        medido_rec = next((p for p in probes_servidor if p["id"] == "recursos_sha256"), None)
        if not medido_rec or medido_rec["state"] == "indeterminado":
            probes_servidor.append(probe("recursos_ausente", "A", "indeterminado",
                                         "recursos não medidos pelo app"))
        elif str(medido_rec["detail"]).strip().lower() != str(esperado_recursos).lower():
            probes_servidor.append(probe("recursos_divergentes", "A", "suspeito",
                                         "Data/ diverge do manifesto"))

''' + alvo
    t = t.replace(alvo, bloco, 1)

if "caso_html" not in t:
    t = t.replace('class SuspenderIn(BaseModel):', '''@app.get("/caso/{caso_id}/ver", response_class=HTMLResponse)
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


class SuspenderIn(BaseModel):''')
p.write_text(t, encoding="utf-8")

# pesos
import json
p = RAIZ / "server/data/pesos.example.json"
d = json.loads(p.read_text(encoding="utf-8"))
d["probes"]["recursos_sha256"] = {"peso": 0.01, "metodo": "arquivo_recursos"}
d["probes"]["recursos_ausente"] = {"peso": 0.55, "metodo": "arquivo_recursos"}
d["probes"]["recursos_divergentes"] = {"peso": 0.85, "metodo": "arquivo_recursos"}
d["probes"]["vm_assinatura"] = {"peso": 0.80, "metodo": "hardware_vm"}
p.write_text(json.dumps(d, indent=2, ensure_ascii=False), encoding="utf-8")

print("ok: v6.20 servidor")
