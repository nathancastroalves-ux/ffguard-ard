"""v6.2 — mesmo sinal de kernel não conta como dois métodos; novo app_hookado."""
import json
from pathlib import Path

ALVO = Path(__file__).resolve().parent.parent / "data" / "pesos.example.json"

dados = json.loads(ALVO.read_text(encoding="utf-8"))
# fork e hide são o MESMO sinal de kernel: mesmo método, nunca dois.
dados["probes"]["hide_jailbreak_suspeito"] = {"peso": 0.85, "metodo": "kernel"}
dados["probes"]["app_hookado"] = {"peso": 0.80, "metodo": "dyld_proprio"}
ALVO.write_text(json.dumps(dados, indent=2, ensure_ascii=False), encoding="utf-8")
print(f"ok: {len(dados['probes'])} probes")
