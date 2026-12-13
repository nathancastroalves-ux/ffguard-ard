"""Adiciona preflight obrigatório ao teste de API (G1)."""
from pathlib import Path

P = Path(__file__).resolve().parent.parent / "tests" / "test_api.py"
t = P.read_text(encoding="utf-8")

helper = '''
def admitir(cliente: TestClient, privada) -> str:
    """Heartbeat assinado + preflight assinado; devolve o preflight_id."""
    corpo = {"device_id": DEVICE, "player_id": JOGADOR, "ts": int(time.time())}
    b64 = base64.b64encode(
        json.dumps(corpo, sort_keys=True, separators=(",", ":")).encode()
    ).decode()
    cliente.post("/api/heartbeat", json={
        "device_id": DEVICE, "player_id": JOGADOR, "fp": "abc", "origem": "app",
        "assinatura_horas_restantes": 72,
        "corpo_b64": b64, "sig": assinar(privada, b64.encode()),
    }, headers=CABECALHOS)
    resposta = cliente.post("/match/preflight", json={
        "player_id": JOGADOR, "device_id": DEVICE, "versao": "OB55",
        "corpo_b64": b64, "sig": assinar(privada, b64.encode()),
    }, headers=CABECALHOS)
    assert resposta.status_code == 200, resposta.text
    return resposta.json()["preflight_id"]

'''

if "def admitir(" not in t:
    marcador = "def principal() -> int:"
    t = t.replace(marcador, helper + marcador, 1)

alvo = '"amostra_ts": int(time.time()),'
novo = '"amostra_ts": int(time.time()), "preflight_id": admitir(cliente, privada),'
t = t.replace(alvo, novo)

# heartbeat do iniciar() precisa da validade para o preflight
t = t.replace(
    '"device_id": DEVICE, "player_id": JOGADOR, "fp": "abc", "origem": "app",\n        "corpo_b64": b64,',
    '"device_id": DEVICE, "player_id": JOGADOR, "fp": "abc", "origem": "app",\n        "assinatura_horas_restantes": 72,\n        "corpo_b64": b64,',
)

P.write_text(t, encoding="utf-8")
print("ok: preflight injetado em", t.count(novo), "chamadas de start")
