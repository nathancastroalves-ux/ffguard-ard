"""v7.0 — iniciar FF pelo Moon Guard, keep-alive de áudio e W.O. por guard fechado."""
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent

# schema
p = RAIZ / "schema.sql"
t = p.read_text(encoding="utf-8")
if "via_guard" not in t:
    t = t.replace("    capacidade_memoria TEXT,", "    capacidade_memoria TEXT,\n    via_guard       INTEGER NOT NULL DEFAULT 0,")
p.write_text(t, encoding="utf-8")

# app.py
p = RAIZ / "app.py"
t = p.read_text(encoding="utf-8")
if "via_guard" not in t:
    t = t.replace('    capacidade_memoria: str = "impossivel"',
                  '    capacidade_memoria: str = "impossivel"\n    via_guard: bool = False')
    t = t.replace("                                capacidade_memoria, origem_guard)",
                  "                                capacidade_memoria, origem_guard, via_guard)")
    t = t.replace("           VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
                  "           VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)")
    t = t.replace("         corpo.capacidade_memoria[:20], corpo.origem_guard[:20]),",
                  "         corpo.capacidade_memoria[:20], corpo.origem_guard[:20],\n"
                  "         1 if corpo.via_guard else 0),")
    # W.O. quando a partida foi aberta pelo guard e o guard sumiu
    t = t.replace(
        "        # G3: guard morto no início reinicia a partida; depois do minuto 3 é manual.",
        "        if partida[\"via_guard\"] and sem_hb >= 90:\n"
        "            db.executar(\n"
        "                \"UPDATE matches SET estado='encerrada', wo=1, decisao='wo_guard_fechado',\"\n"
        "                \" motivo=?, atualizado_em=? WHERE id=?\",\n"
        "                (f\"guard fechado por {int(sem_hb)} s durante a partida — W.O.\",\n"
        "                 db.agora(), partida[\"id\"]),\n"
        "            )\n"
        "            fechadas += 1\n"
        "            continue\n"
        "        # G3: guard morto no início reinicia a partida; depois do minuto 3 é manual.",
    )
p.write_text(t, encoding="utf-8")

# project.yml: background audio
p = RAIZ.parent / "ios" / "project.yml"
t = p.read_text(encoding="utf-8")
if "UIBackgroundModes" not in t:
    t = t.replace("        LSRequiresIPhoneOS: true",
                  "        LSRequiresIPhoneOS: true\n        UIBackgroundModes:\n          - audio")
p.write_text(t, encoding="utf-8")

print("ok: servidor + background audio")
