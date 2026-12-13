"""Ajusta o teste de API para a amostragem obrigatória da v6.4."""
from pathlib import Path

ALVO = Path(__file__).resolve().parent.parent / "tests" / "test_api.py"
texto = ALVO.read_text(encoding="utf-8")

if "import time" not in texto:
    texto = texto.replace("import tempfile", "import tempfile\nimport time", 1)

texto = texto.replace(
    '"versao": "OB55",',
    '"versao": "OB55", "amostra_ts": int(time.time()),',
)
texto = texto.replace(
    '"versao": "OB55", "tier": "mobile",',
    '"versao": "OB55", "tier": "mobile", "amostra_ts": int(time.time()),',
)

marcador = "        # 12. painel lista as partidas"
bloco = '''        # 12. amostra velha é rejeitada
        antiga = cliente.post("/api/match/start", json={
            "player_id": JOGADOR, "device_id": DEVICE, "versao": "OB55",
            "amostra_ts": int(time.time()) - 60,
        }, headers=CABECALHOS)
        assert antiga.status_code == 409, antiga.text

        # 13. reamostragem final é a autoridade: aparelho limpo continua liberada
        inicio = cliente.post("/api/match/start", json={
            "player_id": JOGADOR, "device_id": DEVICE, "versao": "OB55",
            "amostra_ts": int(time.time()),
        }, headers=CABECALHOS).json()
        b64, sig = corpo_veredito(inicio, privada)
        cliente.post("/api/verdict", json={
            "match_id": inicio["match_id"], "device_id": DEVICE, "body_b64": b64, "sig": sig,
        })
        fim = cliente.post("/api/match/end", json={
            "match_id": inicio["match_id"], "device_id": DEVICE,
            "amostra_ts": int(time.time()), "probes": [], "eventos_tela": [],
        })
        assert fim.status_code == 200, fim.text
        assert fim.json()["estado"] in ("liberada", "em_checagem"), fim.json()

''' + marcador

texto = texto.replace(marcador, bloco, 1)
texto = texto.replace("ok 12 cenários", "ok 13 cenários")
ALVO.write_text(texto, encoding="utf-8")
print("ok: test_api ajustado")
