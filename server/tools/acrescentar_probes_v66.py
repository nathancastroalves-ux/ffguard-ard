"""v6.6 — classe higiene."""
import json
from pathlib import Path

ALVO = Path(__file__).resolve().parent.parent / "data" / "pesos.example.json"

NOVOS = {
    "boot_recente": (0.25, "higiene_boot"),
    "relogio_alterado": (0.55, "higiene_relogio"),
    "usb_pc_conectado": (0.50, "higiene_usb"),
    "ff_instalado_ha_min": (0.45, "higiene_bundle"),
    "ff_reinstalado": (0.65, "higiene_reinstalado"),
    "replay_ausente": (0.30, "higiene_replay"),
    "replay_repetido": (0.50, "higiene_replay_id"),
    "ac_recem_instalado": (0.35, "higiene_anticheat"),
    "higiene_suja": (0.40, "higiene_agregada"),
}

dados = json.loads(ALVO.read_text(encoding="utf-8"))
for pid, (peso, metodo) in NOVOS.items():
    dados["probes"][pid] = {"peso": peso, "metodo": metodo}
ALVO.write_text(json.dumps(dados, indent=2, ensure_ascii=False), encoding="utf-8")
print(f"ok: {len(dados['probes'])} probes")
