"""Smoke test do consenso do árbitro (banco temporário)."""
import base64
import os
import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent))

os.environ["FFGUARD_DB"] = str(pathlib.Path(__file__).parent.parent / "votos-teste.db")
os.environ["FFGUARD_ADMIN_PASS"] = "teste"
os.environ["FFGUARD_PRINTS"] = str(pathlib.Path(__file__).parent.parent / "votos-prints")
os.environ["FFGUARD_EVIDENCIAS"] = str(pathlib.Path(__file__).parent.parent / "votos-ev")

from fastapi.testclient import TestClient  # noqa: E402

import app  # noqa: E402
from app import db  # noqa: E402

auth = {"Authorization": "Basic " + base64.b64encode(b"admin:teste").decode()}

with TestClient(app.app) as c:
    db.executar("INSERT OR IGNORE INTO players (id, nome) VALUES ('p1','dj')")
    db.executar(
        "INSERT OR REPLACE INTO matches (id, player_id, device_id, estado, criado_em,"
        " atualizado_em) VALUES ('m1','p1','d1','em_checagem',?,?)",
        (db.agora(), db.agora()),
    )
    r1 = c.post("/admin/api/partida/m1/voto",
                json={"voto": "suspeito", "arbitro": "a1"}, headers=auth)
    print("v1", r1.status_code, r1.json())
    r2 = c.post("/admin/api/partida/m1/voto",
                json={"voto": "suspeito", "arbitro": "a2"}, headers=auth)
    print("v2", r2.status_code, r2.json())
    lg = c.get("/admin/api/partida/m1/voto", headers=auth)
    print("ler", lg.status_code, lg.json()["consenso"])
    print("probes", db.consultar(
        "SELECT probe_id, estado FROM probes WHERE match_id = 'm1'"))
