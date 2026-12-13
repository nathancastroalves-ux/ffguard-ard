"""Motor de pontuação e regras de rede — teste local, sem dependências externas.

Rode: python3 server/tests/test_motor.py
"""
from __future__ import annotations

import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ))

import higiene  # noqa: E402
import netrules  # noqa: E402
import perifericos  # noqa: E402
import scoring  # noqa: E402


def p(pid: str, estado: str = "suspeito", family: str = "A") -> dict:
    return {"id": pid, "family": family, "state": estado, "detail": ""}


def teste_aparelho_limpo() -> None:
    resultado = scoring.avaliar([p("fork_escapou", "ok"), p("dylib_injetada", "ok")])
    assert resultado["estado"] == "liberada", resultado
    assert resultado["confidence"] == 0.0


def teste_ipa_modado() -> None:
    # cdhash + hash de arquivo + range: três métodos, ban imediato
    probes = [p("cdhash_divergente"), p("hash_arquivo_divergente"), p("range_divergente")]
    resultado = scoring.avaliar(probes)
    assert resultado["estado"] == "banido", resultado
    assert resultado["confidence"] == 1.0
    assert len(resultado["probes"]) == 3


def teste_um_metodo_nao_bane() -> None:
    # cdhash e team vêm do mesmo método: confiança alta, ban não
    probes = [p("cdhash_divergente"), p("team_divergente")]
    resultado = scoring.avaliar(probes)
    assert resultado["estado"] == "em_checagem", resultado
    assert resultado["confidence"] >= 0.85


def teste_jailbreak_mais_proxy() -> None:
    probes = [p("fork_escapou", family="B"), p("var_jb_presente", family="B"),
              p("destino_privado", family="D")]
    resultado = scoring.avaliar(probes)
    assert resultado["estado"] == "banido", resultado


def teste_so_sinal_fraco() -> None:
    probes = [p("sni_fora_allowlist", family="D"), p("rtt_fora_perfil", family="D")]
    resultado = scoring.avaliar(probes)
    assert resultado["estado"] in ("liberada", "em_checagem"), resultado
    assert resultado["estado"] != "banido"


def teste_medicao_indisponivel() -> None:
    resultado = scoring.avaliar([p("hash_indisponivel", "indeterminado")])
    assert resultado["estado"] == "em_checagem", resultado
    assert "medição indisponível" in resultado["motivo"]


def teste_probe_desconhecido_ignorado() -> None:
    resultado = scoring.avaliar([p("probe_inventado_pelo_cliente")])
    assert resultado["estado"] == "liberada", resultado


def teste_rede_privada() -> None:
    probes = netrules.avaliar(
        {"vip": "10.66.0.10", "proto": "tcp", "dst": "192.168.0.10", "dport": 8080,
         "sni": None, "alpn": None, "ja4": None},
    )
    ids = {x["id"] for x in probes}
    assert "destino_privado" in ids, ids
    assert "porta_fora_padrao" in ids, ids


def teste_rede_limpa() -> None:
    probes = netrules.avaliar(
        {"vip": "10.66.0.10", "proto": "udp", "dst": "13.32.1.1", "dport": 11000,
         "sni": None, "alpn": None, "ja4": None},
    )
    assert probes == [], probes


def teste_sni_allowlist() -> None:
    probes = netrules.avaliar(
        {"vip": "10.66.0.10", "proto": "tcp", "dst": "13.32.1.1", "dport": 443,
         "sni": "ff.garena.com", "alpn": "h2", "ja4": None},
    )
    assert probes == [], probes
    probes = netrules.avaliar(
        {"vip": "10.66.0.10", "proto": "tcp", "dst": "13.32.1.1", "dport": 443,
         "sni": "meu-relay.duckdns.org", "alpn": "h2", "ja4": None},
    )
    assert {x["id"] for x in probes} == {"sni_fora_allowlist"}, probes


def teste_dns_bypass_udp53() -> None:
    probes = netrules.avaliar(
        {"vip": "10.66.0.10", "proto": "udp", "dst": "13.32.1.1", "dport": 53,
         "sni": None, "alpn": None, "ja4": None},
    )
    assert "dns_bypass" in {x["id"] for x in probes}, probes


def teste_dns_bypass_doh() -> None:
    probes = netrules.avaliar(
        {"vip": "10.66.0.10", "proto": "tcp", "dst": "1.1.1.1", "dport": 443,
         "sni": "cloudflare-dns.com", "alpn": "h2", "ja4": None},
    )
    ids = {x["id"] for x in probes}
    assert "doh_publico" in ids, probes
    # DoH é ruído neste jogo: nunca pode ser o probe que fecha um ban
    resultado = scoring.avaliar(probes)
    assert resultado["estado"] != "banido", resultado


def teste_sinais_fracos_nao_banem_sozinhos() -> None:
    for pid in ("porta_27042", "texto_gravavel", "texto_rwx",
                "imagem_fora_sistema", "doh_publico"):
        resultado = scoring.avaliar([p(pid, family="B")])
        assert resultado["estado"] != "banido", (pid, resultado)


def teste_cross_imagem_mais_cryptid() -> None:
    # isolada não bane; cruzada com cryptid divergente bane
    isolada = scoring.avaliar([p("imagem_fora_sistema", family="B")])
    assert isolada["estado"] != "banido", isolada
    cruzada = scoring.avaliar([p("imagem_fora_sistema", family="B"),
                               p("cryptid_divergente", family="A"),
                               p("imagem_fora_cruzada", family="B")])
    assert cruzada["estado"] == "banido", cruzada


def teste_dot_da_org_nao_e_desvio() -> None:
    # nosso próprio DoT sai para o IP público do VPS na 853: não pode virar ruído
    probes = netrules.avaliar(
        {"vip": "10.66.0.10", "proto": "tcp", "dst": "203.0.113.10", "dport": 853,
         "sni": None, "alpn": None, "ja4": None},
    )
    assert probes == [], probes


def teste_injecao_no_proprio_app() -> None:
    probes = [p("imagem_fora_sistema", family="B"), p("fork_escapou", family="B")]
    resultado = scoring.avaliar(probes)
    assert resultado["estado"] == "banido", resultado


def teste_risco_alto_ban_so_com_fork() -> None:
    # A12/A13 em faixa jailbreakável: fork sozinho bane.
    alto = scoring.avaliar([p("fork_escapou", family="B")], risco_alto=True)
    assert alto["estado"] == "banido", alto
    # mesmíssimo probe em A14+: continua exigindo segundo método
    baixo = scoring.avaliar([p("fork_escapou", family="B")], risco_alto=False)
    assert baixo["estado"] != "banido", baixo


def teste_hide_jailbreak_risco_alto() -> None:
    alto = scoring.avaliar([p("hide_jailbreak_suspeito", family="B")], risco_alto=True)
    assert alto["estado"] == "banido", alto
    baixo = scoring.avaliar([p("hide_jailbreak_suspeito", family="B")], risco_alto=False)
    assert baixo["estado"] != "banido", baixo


def teste_perifericos_mobilador() -> None:
    probes = [p("mouse_externo", family="periferico_externo"),
              p("assistivetouch_ativo", family="periferico_externo")]
    derivados, acao = perifericos.derivar(probes, "mobile", "mobile", [], True)
    ids = {d["id"] for d in derivados}
    assert {"externo_provavel", "mobilador"} <= ids, ids
    assert acao == "wo", acao


def teste_perifericos_aberto_so_registra() -> None:
    probes = [p("mouse_externo", family="periferico_externo"),
              p("assistivetouch_ativo", family="periferico_externo")]
    derivados, acao = perifericos.derivar(probes, "aberto", "mobilador", [], True)
    ids = {d["id"] for d in derivados}
    assert "mobilador" in ids and "declaracao_falsa" not in ids, ids
    assert acao is None
    assert all(d["state"] == "indeterminado" for d in derivados), derivados


def teste_perifericos_cabo_sem_captura() -> None:
    probes = [p("segunda_tela", family="periferico_externo"),
              p("mouse_externo", family="periferico_externo")]
    derivados, acao = perifericos.derivar(probes, "mobile", "mobile", [], False)
    ids = {d["id"] for d in derivados}
    assert "aimbot_por_cabo" in ids, ids
    assert acao == "wo"


def teste_perifericos_hid_indigo() -> None:
    probes = [p("carga_na_partida", family="periferico_externo")]
    derivados, acao = perifericos.derivar(
        probes, "mobile", "mobile", [], False,
        devmode_incerto=True, maquina="iPhone13,2", flick=True,
    )
    ids = {d["id"] for d in derivados}
    assert "hid_indigo_suspeito" in ids and "externo_provavel" not in ids, ids
    assert acao is None


def teste_perifericos_hid_precisa_flick() -> None:
    derivados, _ = perifericos.derivar(
        [p("carga_na_partida", family="periferico_externo")],
        "mobile", "mobile", [], False,
        devmode_incerto=True, maquina="iPhone13,2", flick=False,
    )
    assert "hid_indigo_suspeito" not in {d["id"] for d in derivados}


def teste_captura_sozinha_nao_faz_wo() -> None:
    derivados, acao = perifericos.derivar([], "mobile", "mobile", [], True)
    ids = {d["id"] for d in derivados}
    assert "externo_provavel" in ids, ids
    assert acao is None, "captura é contexto, nunca W.O."


def teste_controle_e_mouse() -> None:
    probes = [p("mouse_externo", family="periferico_externo"),
              p("controle_externo", family="periferico_externo")]
    derivados, acao = perifericos.derivar(probes, "mobile", "mobile", [], False)
    ids = {d["id"] for d in derivados}
    assert "controle_e_mouse" in ids and acao == "wo", ids


def teste_16e_segunda_tela_airplay() -> None:
    derivados, _ = perifericos.derivar(
        [p("segunda_tela", family="periferico_externo")],
        "mobile", "mobile", [], False, maquina="iPhone17,5",
    )
    ids = {d["id"] for d in derivados}
    assert "segunda_tela_airplay" in ids and "segunda_tela_cabo" not in ids, ids
    assert perifericos.sem_saida_video("iPhone17,5") is True
    assert perifericos.sem_saida_video("iPhone15,4") is False


def teste_segunda_tela_por_cabo() -> None:
    derivados, _ = perifericos.derivar(
        [p("segunda_tela", family="periferico_externo")],
        "mobile", "mobile", [], False, maquina="iPhone15,4",
    )
    ids = {d["id"] for d in derivados}
    assert "segunda_tela_cabo" in ids and "segunda_tela_airplay" not in ids, ids


def teste_controle_por_declaracao() -> None:
    probes = [p("controle_externo", family="periferico_externo")]
    # declarou controle: joga normal no tier mobile
    derivados, acao = perifericos.derivar(probes, "mobile", "controle", [], False)
    assert acao is None, (derivados, acao)
    assert "declaracao_falsa" not in {d["id"] for d in derivados}
    # declarou mobile puro: W.O.
    _, acao_mobile = perifericos.derivar(probes, "mobile", "mobile", [], False)
    assert acao_mobile == "wo"


def teste_perifericos_declaracao_falsa() -> None:
    probes = [p("segunda_tela", family="periferico_externo"),
              p("mouse_externo", family="periferico_externo")]
    derivados, _ = perifericos.derivar(probes, "aberto", "mobile", [], False)
    ids = {d["id"] for d in derivados}
    assert "declaracao_falsa" in ids, ids


def teste_perifericos_transicao_na_partida() -> None:
    probes = [p("mouse_externo", family="periferico_externo")]
    eventos = [{"tipo": "captura", "dentro_da_partida": True}]
    derivados, _ = perifericos.derivar(probes, "aberto", "mobilador", eventos, True)
    ids = {d["id"] for d in derivados}
    assert "tela_mudou_na_partida" in ids, ids


def teste_higiene_boot_com_tunel_estavel() -> None:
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


def teste_higiene_relogio_sem_externo_nao_bane() -> None:
    derivados, acao = higiene.agregar([p("relogio_alterado", family="higiene")],
                                      "aberto", False)
    assert derivados == [] and acao is None


def teste_limiares_coerentes() -> None:
    assert 0 < scoring.LIMIAR_FILA < scoring.LIMIAR_BAN < 1
    for pid, peso in scoring.PESOS.items():
        assert 0 < peso <= 1, (pid, peso)
        assert pid in scoring.METODO, pid  # todo peso tem método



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


def principal() -> int:
    testes = [valor for nome, valor in sorted(globals().items()) if nome.startswith("teste_")]
    for teste in testes:
        teste()
        print(f"ok {teste.__name__}")
    print(f"\n{len(testes)} testes passaram")
    return 0


if __name__ == "__main__":
    raise SystemExit(principal())
