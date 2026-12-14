"""Inclui device_id na listagem de partidas do painel."""
from pathlib import Path

P = Path(__file__).resolve().parent.parent / "app.py"
t = P.read_text(encoding="utf-8")

antigo = "                  p.nome, m.player_id\n"
novo = "                  p.nome, m.player_id, m.device_id\n"
if "m.device_id\n" not in t.split("def admin_partidas")[1][:400]:
    assert antigo in t
    t = t.replace(antigo, novo, 1)
P.write_text(t, encoding="utf-8")
print("ok: device_id no painel")
