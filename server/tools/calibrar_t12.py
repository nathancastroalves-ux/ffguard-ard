"""Calibra o T12: lê JSONL por abertura e sugere peso/coorte por camada.

Uso:
    python server/tools/calibrar_t12.py t12-1.jsonl t12-2.jsonl ... --panics 0

Não aplica nada por padrão: escreve `server/data/pesos.calibrado.json` e imprime a
tabela. Aplicar é decisão humana (e passa por probe_config, não por deploy).
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
DESTINO = RAIZ / "data" / "pesos.calibrado.json"

LIMIARES = {
    "csops": 0.95,
    "task_alto": 0.95,
    "task_medio": 0.50,
}


def ler(caminhos: list[str]) -> list[dict]:
    aberturas: list[dict] = []
    for caminho in caminhos:
        atual: dict = {"passos": {}}
        for linha in Path(caminho).read_text(encoding="utf-8").splitlines():
            linha = linha.strip()
            if not linha or linha.startswith("#"):
                continue
            try:
                item = json.loads(linha)
            except json.JSONDecodeError:
                continue
            if item.get("step") == "resumo":
                atual["resumo"] = item
            else:
                atual["passos"][item.get("step", "")] = item
        if "resumo" in atual:
            aberturas.append(atual)
    return aberturas


def sugerir(aberturas: list[dict], panics: int) -> dict:
    total = len(aberturas) or 1
    csops_ok = sum(1 for a in aberturas
                   if a["passos"].get("csops_cdhash", {}).get("status") == "ok")
    task_ok = sum(1 for a in aberturas
                  if a["passos"].get("memoria_legivel", {}).get("status") == "ok")

    taxa_csops = csops_ok / total
    taxa_task = task_ok / total

    sugestao: dict = {"aberturas": len(aberturas), "panics": panics,
                      "taxa_csops": round(taxa_csops, 4),
                      "taxa_task": round(taxa_task, 4), "probes": {}}

    if taxa_csops >= LIMIARES["csops"]:
        sugestao["probes"]["patch_em_disco"] = {"peso": 0.80, "coorte": 0}
    else:
        sugestao["probes"]["patch_em_disco"] = {"peso": 0.0, "motivo": "camada 0 instável"}

    if taxa_task >= LIMIARES["task_alto"]:
        sugestao["probes"]["memoria_patchada"] = {"peso": 0.95, "coorte": 0}
    elif taxa_task >= LIMIARES["task_medio"]:
        sugestao["probes"]["memoria_patchada"] = {"peso": 0.60, "coorte": 20,
                                                  "motivo": "canário em 20% das partidas"}
    else:
        sugestao["probes"]["memoria_patchada"] = {"peso": 0.0, "motivo": "canal raro"}

    sugestao["camada2"] = "desligada" if panics > 0 else "disponível para teste"
    return sugestao


def principal(argv: list[str]) -> int:
    panics = 0
    caminhos: list[str] = []
    i = 0
    while i < len(argv):
        if argv[i] == "--panics" and i + 1 < len(argv):
            panics = int(argv[i + 1])
            i += 2
            continue
        caminhos.append(argv[i])
        i += 1
    if not caminhos:
        print("uso: calibrar_t12.py <t12.jsonl> [...] [--panics N]")
        return 2

    aberturas = ler(caminhos)
    sugestao = sugerir(aberturas, panics)
    DESTINO.write_text(json.dumps(sugestao, indent=2, ensure_ascii=False), encoding="utf-8")

    print(f"aberturas lidas: {sugestao['aberturas']}")
    print(f"camada 0 (csops): {sugestao['taxa_csops']:.1%}")
    print(f"camada 1 (task):  {sugestao['taxa_task']:.1%}")
    print(f"panics: {panics} -> camada 2 {sugestao['camada2']}")
    for probe, valor in sugestao["probes"].items():
        print(f"  {probe}: peso={valor['peso']} coorte={valor.get('coorte', 0)}"
              + (f" ({valor['motivo']})" if valor.get("motivo") else ""))
    print(f"\nsugestão salva em {DESTINO}")
    return 0


if __name__ == "__main__":
    raise SystemExit(principal(sys.argv[1:]))
