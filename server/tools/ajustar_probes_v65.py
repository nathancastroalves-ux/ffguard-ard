"""v6.5 — peso de segunda tela por hardware; controle por declaração."""
import json
from pathlib import Path

ALVO = Path(__file__).resolve().parent.parent / "data" / "pesos.example.json"

dados = json.loads(ALVO.read_text(encoding="utf-8"))
dados["probes"].pop("segunda_tela_hub", None)
dados["probes"]["segunda_tela"] = {"peso": 0.30, "metodo": "periferico_tela2_bruta"}
dados["probes"]["segunda_tela_cabo"] = {"peso": 0.85, "metodo": "periferico_cabo_video"}
dados["probes"]["segunda_tela_airplay"] = {"peso": 0.40, "metodo": "periferico_airplay"}
ALVO.write_text(json.dumps(dados, indent=2, ensure_ascii=False), encoding="utf-8")
print(f"ok: {len(dados['probes'])} probes")
