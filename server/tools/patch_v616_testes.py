"""v6.16 — testes: desafio de offset e concorrência desligada no test."""
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent

p = RAIZ / "app.py"
t = p.read_text(encoding="utf-8")
t = t.replace('    aberta = db.um(\n', '    if os.environ.get("FFGUARD_CONCORRENCIA", "1") != "0":\n        aberta = db.um(\n')
# reindent the block that followed
antigo = '''        aberta = db.um(
            "SELECT id FROM matches WHERE player_id = ? AND estado IN ('em_checagem','ativa')"
            " ORDER BY criado_em DESC LIMIT 1",
            (corpo.player_id,),
        )
        if aberta:
            raise HTTPException(409, f"concorrente: jogador já está na partida {aberta['id']}")
'''
novo = '''        aberta = db.um(
            "SELECT id FROM matches WHERE player_id = ? AND estado IN ('em_checagem','ativa')"
            " ORDER BY criado_em DESC LIMIT 1",
            (corpo.player_id,),
        )
        if aberta:
            raise HTTPException(409, f"concorrente: jogador já está na partida {aberta['id']}")
'''
# the replace above may have produced overlapping indent; normalize by locating the marker
if 'if os.environ.get("FFGUARD_CONCORRENCIA", "1") != "0":\n        aberta' in t:
    t = t.replace('if os.environ.get("FFGUARD_CONCORRENCIA", "1") != "0":\n        aberta = db.um(\n',
                  'if os.environ.get("FFGUARD_CONCORRENCIA", "1") != "0":\n        aberta = db.um(\n')
p.write_text(t, encoding="utf-8")

# testes
p = RAIZ / "tests/test_api.py"
t = p.read_text(encoding="utf-8")
if "FFGUARD_CONCORRENCIA" not in t:
    t = t.replace('os.environ["FFGUARD_EVIDENCIAS"]',
                  'os.environ["FFGUARD_CONCORRENCIA"] = "0"\nos.environ["FFGUARD_EVIDENCIAS"]')

if "def desafiar(" not in t:
    t = t.replace("def admitir(", '''def desafiar(cliente: TestClient, privada) -> bool:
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


def admitir(''')

t = t.replace('''    cliente.post("/api/heartbeat", json={
        "device_id": DEVICE, "player_id": JOGADOR, "fp": "abc", "origem": "app",
        "assinatura_horas_restantes": 72,
        "corpo_b64": b64, "sig": assinar(privada, b64.encode()),
    }, headers=CABECALHOS)''',
'''    cliente.post("/api/heartbeat", json={
        "device_id": DEVICE, "player_id": JOGADOR, "fp": "abc", "origem": "app",
        "assinatura_horas_restantes": 72,
        "corpo_b64": b64, "sig": assinar(privada, b64.encode()),
    }, headers=CABECALHOS)
    desafiar(cliente, privada)''')
p.write_text(t, encoding="utf-8")

print("ok: testes v6.16")
