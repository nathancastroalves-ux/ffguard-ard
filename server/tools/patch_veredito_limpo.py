"""Remove injeção indevida de amostra/preflight dentro do corpo do veredito."""
from pathlib import Path

P = Path(__file__).resolve().parent.parent / "tests" / "test_api.py"
t = P.read_text(encoding="utf-8")

inicio = t.find("def corpo_veredito(")
fim = t.find("def iniciar(")
assert inicio != -1 and fim != -1 and inicio < fim

trecho = t[inicio:fim]
ruim = '"versao": "OB55", "amostra_ts": int(time.time()), "preflight_id": admitir(cliente, privada),'
bom = '"versao": "OB55",'
assert ruim in trecho, "trecho não encontrado no corpo do veredito"
trecho = trecho.replace(ruim, bom)

t = t[:inicio] + trecho + t[fim:]
P.write_text(t, encoding="utf-8")
print("ok: corpo do veredito limpo")
