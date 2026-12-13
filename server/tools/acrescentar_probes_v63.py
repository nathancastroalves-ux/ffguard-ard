"""v6.3 — classe externa: captura e HID."""
import json
from pathlib import Path

ALVO = Path(__file__).resolve().parent.parent / "data" / "pesos.example.json"

NOVOS = {
    "mouse_externo": (0.85, "periferico_mouse"),
    "teclado_externo": (0.60, "periferico_teclado"),
    "tela_capturada": (0.70, "periferico_captura"),
    "segunda_tela": (0.75, "periferico_tela2"),
    "assistivetouch_ativo": (0.45, "periferico_at"),
    "switch_control": (0.30, "periferico_switch"),
    "carga_na_partida": (0.15, "periferico_carga"),
    "devmode_ligado": (0.25, "periferico_devmode"),
    "externo_provavel": (0.60, "periferico_classe"),
    "mobilador": (0.90, "periferico_mobilador"),
    "mobilador_print": (0.95, "periferico_mobilador_print"),
    "aimbot_por_cabo": (0.90, "periferico_cabo"),
    "hid_indigo_suspeito": (0.50, "periferico_hid"),
    "declaracao_falsa": (0.85, "declaracao"),
    "tela_mudou_na_partida": (0.65, "periferico_transicao"),
    "flick_sobrenatural": (0.85, "comportamental"),
}

dados = json.loads(ALVO.read_text(encoding="utf-8"))
for pid, (peso, metodo) in NOVOS.items():
    dados["probes"][pid] = {"peso": peso, "metodo": metodo}
ALVO.write_text(json.dumps(dados, indent=2, ensure_ascii=False), encoding="utf-8")
print(f"ok: {len(dados['probes'])} probes")
