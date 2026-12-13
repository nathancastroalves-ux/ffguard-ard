"""v6.7 — conserto mínimo de higiene: soleiras, USB e carência."""
import json
from pathlib import Path

ALVO = Path(__file__).resolve().parent.parent / "data" / "pesos.example.json"

MUDANCA = {
    "boot_recente": (0.25, "higiene_boot"),
    "boot_recente_contexto": (0.10, "higiene_boot_ctx"),
    "relogio_alterado": (0.45, "higiene_relogio"),
    "usb_host_ncm": (0.50, "higiene_usb_ncm"),
    "usb_host_confiavel": (0.75, "higiene_usb_conf"),
    "usb_pc_conectado": (0.50, "higiene_usb"),
    "higiene_suja": (0.40, "higiene_agregada"),
}

dados = json.loads(ALVO.read_text(encoding="utf-8"))
for pid, (peso, metodo) in MUDANCA.items():
    dados["probes"][pid] = {"peso": peso, "metodo": metodo}
ALVO.write_text(json.dumps(dados, indent=2, ensure_ascii=False), encoding="utf-8")
print(f"ok: {len(dados['probes'])} probes")
