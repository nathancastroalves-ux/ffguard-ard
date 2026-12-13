"""Acrescenta probes novos ao template de pesos sem perder os existentes."""
import json
from pathlib import Path

ALVO = Path(__file__).resolve().parent.parent / "data" / "pesos.example.json"

NOVOS = {
    "fluxo_ff_ausente": (0.80, "liveness_ff"),
    "saida_fora_do_tunel": (0.70, "rota"),
    "quic_sem_classificacao": (0.25, "quic"),
    "imagem_uuid_desconhecida": (0.25, "dyld_uuid"),
    "doh_publico": (0.20, "doh"),
    "device_fp_duplicado": (0.40, "grafo_fp"),
}

dados = json.loads(ALVO.read_text(encoding="utf-8"))
for pid, (peso, metodo) in NOVOS.items():
    dados["probes"][pid] = {"peso": peso, "metodo": metodo}
ALVO.write_text(json.dumps(dados, indent=2, ensure_ascii=False), encoding="utf-8")
print(f"ok: {len(dados['probes'])} probes")
