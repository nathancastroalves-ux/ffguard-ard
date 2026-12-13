"""Acrescenta os probes da v6 ao template de pesos."""
import json
from pathlib import Path

ALVO = Path(__file__).resolve().parent.parent / "data" / "pesos.example.json"

NOVOS = {
    "uid_divergente": (0.80, "ocr_uid"),
    "destino_desconhecido": (0.15, "destino"),
}

dados = json.loads(ALVO.read_text(encoding="utf-8"))
for pid, (peso, metodo) in NOVOS.items():
    dados["probes"][pid] = {"peso": peso, "metodo": metodo}
ALVO.write_text(json.dumps(dados, indent=2, ensure_ascii=False), encoding="utf-8")
print(f"ok: {len(dados['probes'])} probes")
