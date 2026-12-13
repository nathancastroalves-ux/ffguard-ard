"""Classe "ajuda externa": captura, HID e controle.

Nenhum probe desta classe bane sozinho no tier aberto, e captura sozinha jamais
fecha W.O. — ela é contexto. Quem decide é o tier e a declaração assinada na aposta.
"""
from __future__ import annotations

MOUSE = "mouse_externo"
TECLADO = "teclado_externo"
CONTROLE = "controle_externo"
CAPTURA = "tela_capturada"
TELA2 = "segunda_tela"
ASSISTIVE = "assistivetouch_ativo"

CLASSES = {
    "externo_provavel": 0.60,
    "controle_e_mouse": 0.75,
    "mobilador": 0.90,
    "aimbot_por_cabo": 0.90,
    "segunda_tela_cabo": 0.85,
    "segunda_tela_airplay": 0.40,
    "hid_indigo_suspeito": 0.60,
    "declaracao_falsa": 0.85,
    "tela_mudou_na_partida": 0.65,
    "mobilador_print": 0.95,
}

TIERS = ("mobile", "aberto")
DECLARACOES = ("mobile", "mobilador", "controle", "pc")

# 16e e 17e não têm saída de vídeo: cabo é fisicamente impossível, só AirPlay.
SEM_VIDEO = ("iPhone17,5",)


def sem_saida_video(maquina: str | None) -> bool:
    alvo = (maquina or "").strip()
    if alvo in SEM_VIDEO:
        return True
    return alvo.startswith("iPhone18,")


def _probe(pid: str, detalhe: str, estado: str = "suspeito") -> dict:
    return {"id": pid, "family": "periferico_externo", "state": estado, "detail": detalhe}


def _ativos(probes: list[dict]) -> set[str]:
    return {p["id"] for p in probes if p.get("state") == "suspeito"}


def derivar(probes: list[dict], tier: str, declaracao: str,
            eventos: list[dict], capturada: bool | None,
            cursor_no_print: bool = False,
            devmode_incerto: bool = False,
            maquina: str | None = None,
            flick: bool = False) -> tuple[list[dict], str | None]:
    """(probes derivados, ação). W.O. só no tier mobile, e nunca por captura sozinha."""
    tier = tier if tier in TIERS else "mobile"
    declaracao = declaracao if declaracao in DECLARACOES else "mobile"
    ids = _ativos(probes)
    derivados: list[dict] = []

    mouse = MOUSE in ids
    teclado = TECLADO in ids
    controle = CONTROLE in ids
    tela2 = TELA2 in ids
    assistive = ASSISTIVE in ids
    captura = CAPTURA in ids if capturada is None else (bool(capturada) or CAPTURA in ids)
    carga = "carga_na_partida" in ids

    sem_video = sem_saida_video(maquina)
    # Controle em tier mobile só fecha se a declaração foi "mobile puro".
    controle_fecha = controle and declaracao == "mobile"
    periferico = mouse or teclado or tela2 or controle_fecha
    externo = periferico or controle or captura

    if externo:
        derivados.append(_probe(
            "externo_provavel",
            f"mouse={mouse} teclado={teclado} controle={controle} "
            f"tela2={tela2} captura={captura}",
            "suspeito" if tier == "mobile" else "indeterminado",
        ))
    if controle and mouse:
        derivados.append(_probe(
            "controle_e_mouse",
            "controle + mouse: Backbone/Cronus/Xim",
            "suspeito" if (tier == "mobile" and declaracao == "mobile") else "indeterminado",
        ))
    if mouse and assistive:
        derivados.append(_probe(
            "mobilador",
            "mouse externo + AssistiveTouch: controle por ponteiro",
            "suspeito" if (tier == "mobile" and declaracao == "mobile") else "indeterminado",
        ))
        if cursor_no_print:
            derivados.append(_probe(
                "mobilador_print",
                "cursor circular do AssistiveTouch no print do lobby",
                "suspeito" if (tier == "mobile" and declaracao == "mobile") else "indeterminado",
            ))
    if tela2:
        if sem_video:
            derivados.append(_probe(
                "segunda_tela_airplay",
                f"{maquina} sem saída de vídeo: AirPlay (cabo impossível)",
                "suspeito" if tier == "mobile" else "indeterminado",
            ))
        else:
            derivados.append(_probe(
                "segunda_tela_cabo",
                f"{maquina} com saída de vídeo: segunda tela por cabo",
                "suspeito" if tier == "mobile" else "indeterminado",
            ))
    if tela2 and mouse and not captura and not sem_video:
        derivados.append(_probe(
            "aimbot_por_cabo",
            "segunda tela + mouse sem espelhamento: DP alt mode",
            "suspeito" if (tier == "mobile" and declaracao == "mobile") else "indeterminado",
        ))
    if devmode_incerto and carga and not (mouse or teclado or controle or tela2) and flick:
        derivados.append(_probe(
            "hid_indigo_suspeito",
            "Developer Mode incerto + carga + sem periférico + flick sobrenatural",
        ))

    if declaracao == "mobile" and (mouse or teclado or controle or tela2):
        derivados.append(_probe(
            "declaracao_falsa",
            f"declarou mobile e o servidor viu {_classe(mouse, teclado, controle, tela2)}",
        ))

    if any(isinstance(e, dict) and e.get("dentro_da_partida")
           and e.get("tipo") in ("captura", "tela_conectada", "tela_desconectada")
           for e in (eventos or [])):
        derivados.append(_probe("tela_mudou_na_partida", "estado de tela mudou na partida"))

    acao = "wo" if (tier == "mobile" and periferico) else None
    return derivados, acao


def _classe(mouse: bool, teclado: bool, controle: bool, tela2: bool) -> str:
    vistos = []
    if mouse:
        vistos.append("mouse")
    if teclado:
        vistos.append("teclado")
    if controle:
        vistos.append("controle")
    if tela2:
        vistos.append("segunda tela")
    return " + ".join(vistos) or "nada"
