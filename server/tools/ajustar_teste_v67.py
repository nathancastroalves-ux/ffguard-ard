"""Substitui o bloco de testes de higiene pelas regras da v6.7."""
from pathlib import Path

ALVO = Path(__file__).resolve().parent.parent / "tests" / "test_motor.py"
texto = ALVO.read_text(encoding="utf-8")

inicio = texto.index("def teste_higiene_boot_com_tunel_estavel")
fim = texto.index("def teste_higiene_relogio_sem_externo_nao_bane")

novo = '''def teste_higiene_boot_com_tunel_estavel() -> None:
    probes = [p("boot_recente", family="higiene"), p("usb_host_ncm", family="higiene")]
    derivados, acao = higiene.agregar(probes, "mobile", False,
                                      boot_uptime_min=2, tunel_idade_min=10)
    assert acao is None
    assert "higiene_suja" not in {d["id"] for d in derivados}
    assert all(item["state"] == "indeterminado" for item in probes if item["id"] == "boot_recente")


def teste_higiene_suja_manual() -> None:
    probes = [p("boot_recente", family="higiene"), p("usb_host_ncm", family="higiene")]
    derivados, acao = higiene.agregar(probes, "mobile", False,
                                      boot_uptime_min=5, tunel_idade_min=2)
    sujas = [d for d in derivados if d["id"] == "higiene_suja"]
    assert sujas and sujas[0]["state"] == "indeterminado", derivados
    assert acao is None


def teste_higiene_reinstalado_com_externo_vira_wo() -> None:
    probes = [p("ff_reinstalado", family="higiene")]
    derivados, acao = higiene.agregar(probes, "mobile", True,
                                      presentes=["mouse_externo"], permitidos=[])
    assert "higiene_suja" in {d["id"] for d in derivados}
    assert acao == "wo"


def teste_higiene_externo_permitido_nao_vira_wo() -> None:
    # P4: periférico dentro da lista do tier não autoriza W.O. por higiene
    probes = [p("ff_reinstalado", family="higiene")]
    derivados, acao = higiene.agregar(probes, "mobile", True,
                                      presentes=["mouse_externo"],
                                      permitidos=["mouse_externo"])
    assert acao is None
    assert derivados[-1]["state"] == "indeterminado"


def teste_higiene_carencia_nao_manual() -> None:
    probes = [p("ac_recem_instalado", family="higiene")]
    derivados, acao = higiene.agregar(probes, "mobile", False, carencia=True)
    assert acao is None
    assert "higiene_suja" not in {d["id"] for d in derivados}


'''

ALVO.write_text(texto[:inicio] + novo + texto[fim:], encoding="utf-8")
print("ok: bloco de higiene substituído")
