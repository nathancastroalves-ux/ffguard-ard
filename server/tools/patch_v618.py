"""v6.18 — desafio no heartbeat, P_TRACED contínuo e duração × relógio."""
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent

# schema: heartbeats.traced
p = RAIZ / "schema.sql"
t = p.read_text(encoding="utf-8")
if "traced        INTEGER" not in t:
    t = t.replace("    assinado    INTEGER NOT NULL DEFAULT 0,",
                  "    assinado    INTEGER NOT NULL DEFAULT 0,\n    traced      INTEGER NOT NULL DEFAULT 0,")
p.write_text(t, encoding="utf-8")

p = RAIZ / "app.py"
t = p.read_text(encoding="utf-8")

# HeartbeatIn: traced
if "traced: bool = False" not in t:
    t = t.replace("    guard_cdhash: str | None = None",
                  "    guard_cdhash: str | None = None\n    traced: bool = False")

# grava traced e devolve desafio a cada 5 batimentos com partida aberta
if "desafio\": desafio_due" not in t:
    alvo = '    return {"tunel": bool(ultimo and ultimo["tunel"]), "ip": ip_cliente(request),'
    t = t.replace(alvo, '''    partida_aberta = db.um(
        "SELECT id FROM matches WHERE device_id = ? AND estado IN ('em_checagem','ativa')"
        " ORDER BY criado_em DESC LIMIT 1",
        (corpo.device_id,),
    )
    desafio_due = False
    if partida_aberta:
        total = db.um("SELECT COUNT(*) AS n FROM heartbeats WHERE device_id = ? AND criado_em >= ?",
                      (corpo.device_id, partida_aberta and db.um(
                          "SELECT criado_em FROM matches WHERE id = ?",
                          (partida_aberta["id"],))["criado_em"]))
        desafio_due = bool(total and total["n"] % 5 == 0)

''' + alvo)
    t = t.replace(alvo, alvo + '\n        "desafio": desafio_due,', 1)

# FimIn duracao
if "duracao_ms" not in t:
    t = t.replace("    perfil_expirado: bool = False",
                  "    perfil_expirado: bool = False\n    duracao_ms: int | None = None")

# comparação de duração no /match/end
if "duracao_divergente" not in t:
    alvo2 = '    finais: list[dict] = []'
    bloco = '''    if corpo.duracao_ms:
        inicio_partida = partida["criado_em"]
        try:
            inicio_dt = datetime.fromisoformat(inicio_partida)
            servidor_ms = int((datetime.now(timezone.utc) - inicio_dt).total_seconds() * 1000)
            cliente_ms = int(corpo.duracao_ms)
            if servidor_ms > 20000 and cliente_ms > 0:
                desvio = abs(servidor_ms - cliente_ms) / servidor_ms
                if desvio > 0.03:
                    probes_duracao = [probe(
                        "duracao_divergente", "tempo", "suspeito",
                        f"cliente={cliente_ms} ms servidor={servidor_ms} ms",
                    )]
                    db.executar("INSERT INTO probes (match_id, probe_id, family, estado, detalhe,"
                                " peso, origem, criado_em) VALUES (?,?,?,?,?,?,?,?)",
                                (corpo.match_id, "duracao_divergente", "tempo", "suspeito",
                                 f"cliente={cliente_ms} servidor={servidor_ms}", 0.70,
                                 "servidor", db.agora()))
        except ValueError:
            pass

''' + alvo2
    t = t.replace(alvo2, bloco, 1)
p.write_text(t, encoding="utf-8")

# peso
import json
p = RAIZ / "data/pesos.example.json"
d = json.loads(p.read_text(encoding="utf-8"))
d["probes"]["duracao_divergente"] = {"peso": 0.70, "metodo": "tempo_partida"}
p.write_text(json.dumps(d, indent=2, ensure_ascii=False), encoding="utf-8")

print("ok: v6.18 servidor")
