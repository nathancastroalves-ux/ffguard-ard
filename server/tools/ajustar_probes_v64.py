"""v6.4 — classe externa: controle, captura como contexto, hid_indigo por incerteza."""
import json
from pathlib import Path

ALVO = Path(__file__).resolve().parent.parent / "data" / "pesos.example.json"

NOVOS = {
    "controle_externo": (0.70, "periferico_controle"),
    "controle_e_mouse": (0.75, "periferico_controle_mouse"),
    "segunda_tela_hub": (0.85, "periferico_hub"),
}
existentes = {
    "switch_control": (0.20, "periferico_switch"),
    "hid_indigo_suspeito": (0.60, "periferico_hid"),
}

dados = json.loads(ALVO.read_text(encoding="utf-8"))
for pid, (peso, metodo) in {**NOVOS, **existentes}.items():
    dados["probes"][pid] = {"peso": peso, "metodo": metodo}
ALVO.write_text(json.dumps(dados, indent=2, ensure_ascii=False), encoding="utf-8")
print(f"ok: {len(dados['probes'])} probes")
