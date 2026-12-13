"""v6.14: UnityFramework comparado ao manifesto e novos testes."""
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent.parent

# 1) app.py: comparação do unity
p = RAIZ / "server/app.py"
t = p.read_text(encoding="utf-8")
marcador = '    # UUID de imagem só vale contra baseline chaveada por (build iOS, versão do app),'
assert marcador in t
novo = '''    # UnityFramework: hash medido pelo app contra o manifesto do build.
    esperado_unity = manifesto.get("unityframework_sha256") if manifesto else None
    if esperado_unity:
        medido = next((p for p in probes_servidor if p["id"] == "unity_sha256"), None)
        if not medido or medido["state"] == "indeterminado":
            probes_servidor.append(probe("unity_ausente", "A", "suspeito",
                                         "UnityFramework não medido pelo app"))
        elif str(medido["detail"]).strip().lower() != str(esperado_unity).lower():
            probes_servidor.append(probe(
                "unity_divergente", "A", "suspeito",
                f"unity {str(medido['detail'])[:16]}… diverge do manifesto",
            ))

'''
if "esperado_unity" not in t:
    t = t.replace(marcador, novo + marcador, 1)
p.write_text(t, encoding="utf-8")

# 2) testes novos
p = RAIZ / "server/tests/test_motor.py"
t = p.read_text(encoding="utf-8")
if "teste_unity_divergente_bane_em_risco_alto" not in t:
    bloco = '''

def teste_unity_divergente_bane_em_risco_alto() -> None:
    decisao = scoring.avaliar([p("unity_divergente", family="A")], risco_alto=True)
    assert decisao["estado"] == "banido", decisao


def teste_unity_divergente_sem_risco_alto_vai_manual() -> None:
    decisao = scoring.avaliar([p("unity_divergente", family="A")], risco_alto=False)
    assert decisao["estado"] != "banido", decisao


def teste_cheat_app_sozinho_nao_bane() -> None:
    decisao = scoring.avaliar([p("cheat_app_instalado", family="inventario")],
                              risco_alto=True)
    assert decisao["estado"] != "banido", decisao

'''
    t = t.replace("\ndef principal() -> int:", bloco + "\ndef principal() -> int:", 1)
p.write_text(t, encoding="utf-8")

print("ok: unity no veredito e testes")
