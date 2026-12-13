"""v6.17 — pesos efetivos em todos os pontos e teste de sombra."""
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent

p = RAIZ / "app.py"
t = p.read_text(encoding="utf-8")
import re
def add_pesos(m):
    bloco = m.group(0)
    if "pesos=" in bloco:
        return bloco
    return bloco[:-1] + ", pesos=pesos_efetivos())"

t = re.sub(r"scoring\.avaliar\([^)]*\)", add_pesos, t)
p.write_text(t, encoding="utf-8")

p = RAIZ / "tests/test_motor.py"
t = p.read_text(encoding="utf-8")
if "teste_sombra_nao_pontua" not in t:
    bloco = '''

def teste_sombra_nao_pontua() -> None:
    # probe em sombra desaparece do mapa: mesmo com state suspeito, não pontua.
    decisao = scoring.avaliar([p("fork_escapou", family="B")], risco_alto=True,
                              pesos={"outro": 0.5})
    assert decisao["estado"] == "liberada", decisao


def teste_kill_switch_remove_peso() -> None:
    decisao = scoring.avaliar([p("unity_divergente", family="A")], risco_alto=True,
                              pesos={k: v for k, v in scoring.PESOS.items()
                                     if k != "unity_divergente"})
    assert decisao["estado"] != "banido", decisao

'''
    t = t.replace("\ndef principal() -> int:", bloco + "\ndef principal() -> int:", 1)
p.write_text(t, encoding="utf-8")

import json
p = RAIZ / "data/pesos.example.json"
d = json.loads(p.read_text(encoding="utf-8"))
d["probes"]["aparelho_concorrente"] = {"peso": 0.75, "metodo": "identidade_concorrente"}
p.write_text(json.dumps(d, indent=2, ensure_ascii=False), encoding="utf-8")
print("ok")
