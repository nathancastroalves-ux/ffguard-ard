"""v6.1 — correção de premissa de jailbreak e política por chip.

- `fork_escapou` cai de 1,00 para 0,95 (deixa de ser prova absoluta por si).
- novo `hide_jailbreak_suspeito` (0,85): /var/jb ausente/vazio + fork() OK.
"""
import json
from pathlib import Path

ALVO = Path(__file__).resolve().parent.parent / "data" / "pesos.example.json"

dados = json.loads(ALVO.read_text(encoding="utf-8"))
dados["probes"]["fork_escapou"] = {"peso": 0.95, "metodo": "kernel"}
dados["probes"]["hide_jailbreak_suspeito"] = {"peso": 0.85, "metodo": "kernel_fs"}
ALVO.write_text(json.dumps(dados, indent=2, ensure_ascii=False), encoding="utf-8")
print(f"ok: {len(dados['probes'])} probes; fork_escapou=0.95")
