"""Exporta os pesos atuais para data/pesos.example.json (ferramenta de manutenção).

Uso: python3 tools/exportar_pesos.py
O arquivo real fica em data/pesos.json (gitignored); este é o template público.
"""
import json
import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ))

import scoring  # noqa: E402


def main() -> int:
    dados = {
        "_nota": "Template público. Gere o privado em data/pesos.json e mantenha fora do git.",
        "probes": {
            pid: {"peso": peso, "metodo": scoring.METODO[pid]}
            for pid, peso in scoring.PESOS.items()
        },
        "limiares": {"ban": scoring.LIMIAR_BAN, "fila": scoring.LIMIAR_FILA},
    }
    destino = RAIZ / "data" / "pesos.example.json"
    destino.write_text(json.dumps(dados, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"ok: {destino} — {len(dados['probes'])} probes")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
