"""Acrescenta os probes da v4 ao template de pesos."""
import json
from pathlib import Path

ALVO = Path(__file__).resolve().parent.parent / "data" / "pesos.example.json"

NOVOS = {
    "perfil_compartilhado": (0.70, "grafo_perfil"),
    "ip6_mudou": (0.35, "rota_v6"),
    "ocr_modifier": (0.80, "ocr"),
}

dados = json.loads(ALVO.read_text(encoding="utf-8"))
for pid, (peso, metodo) in NOVOS.items():
    dados["probes"][pid] = {"peso": peso, "metodo": metodo}
ALVO.write_text(json.dumps(dados, indent=2, ensure_ascii=False), encoding="utf-8")
print(f"ok: {len(dados['probes'])} probes")
