"""v6.9 — P7: perfil de provisionamento vencendo (contexto puro)."""
import json
from pathlib import Path

ALVO = Path(__file__).resolve().parent.parent / "data" / "pesos.example.json"

dados = json.loads(ALVO.read_text(encoding="utf-8"))
dados["probes"]["perfil_vencendo"] = {"peso": 0.15, "metodo": "perfil"}
ALVO.write_text(json.dumps(dados, indent=2, ensure_ascii=False), encoding="utf-8")
print(f"ok: {len(dados['probes'])} probes")
