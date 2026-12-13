"""Motor de pontuação.

Pesos, métodos e limiares vêm de arquivo **fora do repositório público**:

    FFGUARD_PESOS=/etc/ffguard/pesos.json     (produção)
    server/data/pesos.json                    (privado, gitignored)
    server/data/pesos.example.json            (template público, fallback)

Assim o repo pode ser público — para CI com macOS grátis — sem entregar a lógica
de pontuação. Gere o arquivo privado com `tools/exportar_pesos.py` e ajuste os
números com a calibração ROC.
"""
from __future__ import annotations

import json
import os
from pathlib import Path

PADRAO = Path(__file__).with_name("data") / "pesos.example.json"

# Probes que, em `indeterminado`, impedem liberar automaticamente.
# Regra do edital: dado não provado nunca vira "limpo".
CRITICOS_INDETERMINADOS = {
    "hash_indisponivel",
    "binario_ilegivel",
    "assinatura_ilegivel",
    "binding_ausente",
    "manifest_ausente",
    "manifest_incompleto",
    "manifest_desconhecido",
    "attest_indisponivel",
    "macho_ilegivel",
    "fluxo_ff_ausente",
    "versao_nova",
    "imagem_uuid_indisponivel",
    "uid_desconhecido",
    "portal_cativo",
    "higiene_suja",
}


def caminho_pesos() -> Path:
    escolhido = os.environ.get("FFGUARD_PESOS")
    if escolhido:
        return Path(escolhido)
    privado = Path(__file__).with_name("data") / "pesos.json"
    return privado if privado.exists() else PADRAO


def _validar(dados: dict) -> tuple[dict[str, float], dict[str, str], float, float]:
    probes = dados.get("probes")
    if not isinstance(probes, dict) or not probes:
        raise ValueError("probes ausente ou vazio")
    pesos: dict[str, float] = {}
    metodos: dict[str, str] = {}
    for pid, item in probes.items():
        if not isinstance(item, dict):
            raise ValueError(f"probe {pid} não é objeto")
        peso = item.get("peso")
        metodo = item.get("metodo")
        if not isinstance(peso, (int, float)) or not 0.0 < float(peso) <= 1.0:
            raise ValueError(f"peso inválido em {pid}")
        if not isinstance(metodo, str) or not metodo:
            raise ValueError(f"método ausente em {pid}")
        pesos[pid] = float(peso)
        metodos[pid] = metodo
    limiares = dados.get("limiares") or {}
    ban = float(limiares.get("ban", 0.85))
    fila = float(limiares.get("fila", 0.50))
    if not 0.0 < fila < ban < 1.0:
        raise ValueError("limiares incoerentes")
    return pesos, metodos, ban, fila


def carregar(caminho: Path | None = None) -> tuple[dict[str, float], dict[str, str], float, float]:
    """Valida schema; arquivo corrompido cai no exemplo e nunca derruba o boot."""
    alvo = caminho or caminho_pesos()
    try:
        return _validar(json.loads(alvo.read_text(encoding="utf-8")))
    except Exception as erro:
        if alvo != PADRAO:
            try:
                print(f"[scoring] pesos inválidos em {alvo}: {erro}. Usando exemplo.", flush=True)
                return _validar(json.loads(PADRAO.read_text(encoding="utf-8")))
            except Exception as erro2:
                print(f"[scoring] exemplo inválido: {erro2}. Usando piso neutro.", flush=True)
        # último recurso: nada pontua acima de 0,5 e nada bane sozinho
        return ({"_fallback": 0.0}, {"_fallback": "fallback"}, 1.01, 0.99)


PESOS, METODO, LIMIAR_BAN, LIMIAR_FILA = carregar()


# Probes que, num aparelho de risco alto (A12/A13 em faixa jailbreakável),
# banem sem segunda opinião — `fork` é fato de kernel, não heurística.
SOZINHOS_RISCO_ALTO = {
    "unity_divergente",
    "fork_escapou",
    "hide_jailbreak_suspeito",
}


def avaliar(probes: list[dict], risco_alto: bool = False,
            pesos: dict[str, float] | None = None) -> dict:
    """Recebe probes normalizados (id, family, state, detail) e decide."""
    ativos: list[dict] = []
    for probe in probes:
        if probe.get("state") != "suspeito":
            continue
        peso = (pesos if pesos is not None else PESOS).get(probe.get("id", ""))
        if peso is None:
            continue  # probe desconhecido: registra, não pontua
        ativos.append({**probe, "peso": peso})

    if not ativos:
        criticos = sorted(
            {p["id"] for p in probes
             if p.get("state") == "indeterminado" and p.get("id") in CRITICOS_INDETERMINADOS}
        )
        if criticos:
            return {
                "confidence": 0.0,
                "estado": "em_checagem",
                "motivo": "medição indisponível: " + ", ".join(criticos),
                "probes": [],
            }
        return {"confidence": 0.0, "estado": "liberada", "motivo": "nenhum probe suspeito", "probes": []}

    restante = 1.0
    for probe in ativos:
        restante *= 1.0 - probe["peso"]
    confidence = round(1.0 - restante, 3)

    metodos = {METODO.get(p["id"], p["id"]) for p in ativos}
    nomes = " + ".join(sorted({p["id"] for p in ativos}))

    # A12/A13: Hide Jailbreak esconde o bootstrap, não o fork. Um probe basta.
    sozinho_basta = risco_alto and any(p["id"] in SOZINHOS_RISCO_ALTO for p in ativos)

    if confidence >= LIMIAR_BAN and (len(metodos) >= 2 or sozinho_basta):
        return {
            "confidence": confidence,
            "estado": "banido",
            "motivo": f"{nomes} ({len(metodos)} métodos"
                      + ("; chip de risco alto, probe de kernel)" if sozinho_basta and len(metodos) < 2 else ")"),
            "probes": ativos,
        }

    if confidence >= LIMIAR_FILA:
        detalhe = f"{nomes} ({len(metodos)} método)" if len(metodos) < 2 else nomes
        return {
            "confidence": confidence,
            "estado": "em_checagem",
            "motivo": f"{detalhe} — confiança abaixo do limiar de ban",
            "probes": ativos,
        }

    return {
        "confidence": confidence,
        "estado": "liberada",
        "motivo": f"probes fracos: {nomes}",
        "probes": ativos,
    }
