"""G1: preflight passa a ser a porta; cenário 3 vira recusa da admissão."""
from pathlib import Path

P = Path(__file__).resolve().parent.parent / "tests" / "test_api.py"
t = P.read_text(encoding="utf-8")

t = t.replace(
    "def admitir(cliente: TestClient, privada) -> str:",
    "def admitir(cliente: TestClient, privada, exigir: bool = True):",
)
t = t.replace(
    '''    assert resposta.status_code == 200, resposta.text
    return resposta.json()["preflight_id"]''',
    '''    if not exigir:
        return resposta
    assert resposta.status_code == 200, resposta.text
    return resposta.json()["preflight_id"]''',
)

antigo_inicio = t.find("        # 3. com t")
antigo_fim = t.find("        # 4. publica manifesto medido")
assert antigo_inicio != -1 and antigo_fim != -1, "bloco 3 não encontrado"

novo = '''        # 3. manifesto sem hash: a admissão recusa
        recusa = admitir(cliente, privada, exigir=False)
        assert recusa.status_code == 409 and "manifesto_incompleto" in recusa.text, recusa.text

'''
t = t[:antigo_inicio] + novo + t[antigo_fim:]

P.write_text(t, encoding="utf-8")
print("ok: cenário 3 vira recusa de admissão")
