"""Acrescenta os probes da v5 ao template de pesos."""
import json
from pathlib import Path

ALVO = Path(__file__).resolve().parent.parent / "data" / "pesos.example.json"

NOVOS = {
    "cryptid_unity_divergente": (0.90, "macho_cryptid_unity"),
    "versao_antiga": (0.60, "versao_rollout"),
    "rtt_tunel_alto": (0.20, "rtt_tunel"),
}

dados = json.loads(ALVO.read_text(encoding="utf-8"))
for pid, (peso, metodo) in NOVOS.items():
    dados["probes"][pid] = {"peso": peso, "metodo": metodo}
ALVO.write_text(json.dumps(dados, indent=2, ensure_ascii=False), encoding="utf-8")
print(f"ok: {len(dados['probes'])} probes")
