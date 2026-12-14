"""v6.18 — heartbeat: traced e desafio a cada 5 batimentos."""
from pathlib import Path

p = Path(__file__).resolve().parent.parent / "app.py"
t = p.read_text(encoding="utf-8")

antigo = '''    partida = db.um(
        """SELECT estado FROM matches
           WHERE device_id = ? AND estado IN ('aguardando','em_checagem','liberada')
           ORDER BY criado_em DESC LIMIT 1""",
        (corpo.device_id,),
    )

    if tunel and corpo.player_id:
        _checar_fluxo_ff(corpo.player_id, tarefas)
        _checar_identidade(corpo, ip, ip_anterior, tarefas)
    fechar_partidas_vencidas()

    return {
        "tunel": tunel,
        "ip": ip,
        "jogador": jogador,
        "partida": partida["estado"] if partida else None,
    }'''

novo = '''    partida = db.um(
        """SELECT id, estado, criado_em FROM matches
           WHERE device_id = ? AND estado IN ('aguardando','em_checagem','liberada')
           ORDER BY criado_em DESC LIMIT 1""",
        (corpo.device_id,),
    )

    if corpo.traced:
        db.executar(
            "UPDATE heartbeats SET traced = 1 WHERE id ="
            " (SELECT id FROM heartbeats WHERE device_id = ? ORDER BY id DESC LIMIT 1)",
            (corpo.device_id,),
        )

    desafio_due = False
    if partida:
        total = db.um(
            "SELECT COUNT(*) AS n FROM heartbeats WHERE device_id = ? AND criado_em >= ?",
            (corpo.device_id, partida["criado_em"]),
        )
        desafio_due = bool(total and int(total["n"]) % 5 == 0)

    if tunel and corpo.player_id:
        _checar_fluxo_ff(corpo.player_id, tarefas)
        _checar_identidade(corpo, ip, ip_anterior, tarefas)
    fechar_partidas_vencidas()

    return {
        "tunel": tunel,
        "ip": ip,
        "jogador": jogador,
        "partida": partida["estado"] if partida else None,
        "desafio": desafio_due,
    }'''

assert antigo in t, "bloco do heartbeat não encontrado"
t = t.replace(antigo, novo)

# trace do heartbeat no veredito
if "traced_recente" not in t:
    marcador = "    decisao = scoring.avaliar(todos, risco_alto=bool(partida[\"risco_alto\"]),"
    bloco = '''    if db.um("SELECT 1 AS x FROM heartbeats WHERE device_id = ? AND traced = 1"
             " AND criado_em >= ? LIMIT 1",
             (partida["device_id"], partida["criado_em"])):
        todos.append(probe("debugger_ptraced", "B", "suspeito",
                           "P_TRACED durante a partida"))

'''
    t = t.replace(marcador, bloco + marcador, 1)

p.write_text(t, encoding="utf-8")
print("ok: heartbeat v6.18")
