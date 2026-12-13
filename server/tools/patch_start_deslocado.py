"""Adiciona preflight às chamadas de start com amostra deslocada."""
import re
from pathlib import Path

P = Path(__file__).resolve().parent.parent / "tests" / "test_api.py"
t = P.read_text(encoding="utf-8")

padrao = re.compile(r'"amostra_ts": int\(time\.time\(\)\) - (\d+),')
t, n = padrao.subn(
    lambda m: f'"amostra_ts": int(time.time()) - {m.group(1)}, '
              f'"preflight_id": admitir(cliente, privada),',
    t,
)
P.write_text(t, encoding="utf-8")
print("ok: preflight adicionado em", n, "chamadas deslocadas")
