"""Classe "higiene do aparelho": quando o cenário foi montado, não o que ele faz."""
from __future__ import annotations

BOOT = "boot_recente"
BOOT_CTX = "boot_recente_contexto"
RELOGIO = "relogio_alterado"
USB_NCM = "usb_host_ncm"
USB_CONF = "usb_host_confiavel"
USB = "usb_pc_conectado"
BUNDLE_NOVO = "ff_instalado_ha_min"
REINSTALADO = "ff_reinstalado"
REPLAY_AUSENTE = "replay_ausente"
REPLAY_REPETIDO = "replay_repetido"
AC_NOVO = "ac_recem_instalado"

CLASSES = {
    "usb_pc_conectado": 0.50,
    "higiene_suja": 0.40,
}

PERIFERICOS = {"mouse_externo", "teclado_externo", "controle_externo",
               "segunda_tela", "tela_capturada"}


def _probe(pid: str, detalhe: str, estado: str = "suspeito") -> dict:
    return {"id": pid, "family": "higiene", "state": estado, "detail": detalhe}


def agregar(probes: list[dict], tier: str, tem_externo: bool,
            boot_uptime_min: float | None = None,
            tunel_idade_min: float | None = None,
            permitidos: list[str] | None = None,
            presentes: list[str] | None = None,
            carencia: bool = False) -> tuple[list[dict], str | None]:
    """(probes derivados, ação). Higiene suja nunca vira ban sozinha."""
    ids = {p["id"] for p in probes if p.get("state") == "suspeito"}
    derivados: list[dict] = []

    # P1: soleira única. boot principal só com uptime < 10 min E túnel < 5 min.
    uptime = boot_uptime_min if boot_uptime_min is not None else 0.0
    tunel = tunel_idade_min if tunel_idade_min is not None else 0.0
    boot_ativo = BOOT in ids and uptime < 10 and tunel < 5
    if BOOT in ids and not boot_ativo:
        for item in probes:
            if item.get("id") == BOOT and item.get("state") == "suspeito":
                item["state"] = "indeterminado"
                item["detail"] = (item.get("detail", "")
                                  + f" — uptime {uptime:.0f} min / túnel {tunel:.0f} min").strip()
    if boot_ativo:
        derivados.append(_probe(BOOT, f"uptime {uptime:.0f} min e túnel {tunel:.0f} min"))

    # P5: USB é OR dos dois sinais, derivado no servidor.
    usb = USB_NCM in ids or USB_CONF in ids
    if usb:
        origem = "host pareado (anpi)" if USB_CONF in ids else "link-local (en)"
        derivados.append(_probe(USB, f"cabo com host: {origem}"))

    suja = (
        (boot_ativo and usb)
        or (RELOGIO in ids and tem_externo)
        or REINSTALADO in ids
        or AC_NOVO in ids
    )
    if not suja:
        return derivados, None

    # P7: carência de rollout — guard novo no parque não gera fila manual automática.
    if carencia:
        for item in probes:
            if item.get("id") == AC_NOVO:
                item["state"] = "indeterminado"
                item["detail"] = (item.get("detail", "") + " — carência de rollout").strip()
        return derivados, None

    # P4: W.O. só se houver periférico fora da lista permitida pelo tier.
    fora = [p for p in (presentes or []) if p not in set(permitidos or [])]
    detalhes = [
        nome for nome, presente in (
            ("boot recente", boot_ativo),
            ("cabo no PC", usb),
            ("relógio alterado", RELOGIO in ids),
            ("FF reinstalado", REINSTALADO in ids),
            ("guard reinstalado", AC_NOVO in ids),
        ) if presente
    ]
    autoriza_wo = tier == "mobile" and tem_externo and bool(fora)
    derivados.append(_probe(
        "higiene_suja",
        ", ".join(detalhes) + (f" — fora da lista: {', '.join(fora)}" if fora else ""),
        "suspeito" if autoriza_wo else "indeterminado",
    ))
    return derivados, ("wo" if autoriza_wo else None)
