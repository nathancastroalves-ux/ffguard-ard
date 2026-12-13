"""v6.16 â€” desafio de offset, guard cdhash e concorrÃªncia de conta."""
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent

# schema
p = RAIZ / "schema.sql"
t = p.read_text(encoding="utf-8")
if "CREATE TABLE IF NOT EXISTS desafios" not in t:
    t += '''
-- Desafio de offset: o servidor escolhe uma faixa do manifesto e o app prova leitura.
CREATE TABLE IF NOT EXISTS desafios (
    id            TEXT PRIMARY KEY,
    device_id     TEXT NOT NULL,
    idx           INTEGER NOT NULL,
    offset        INTEGER NOT NULL,
    length        INTEGER NOT NULL,
    criado_em     TEXT NOT NULL,
    respondido_em TEXT,
    respondido_ok INTEGER
);

CREATE TABLE IF NOT EXISTS guard_hashes (
    device_id TEXT PRIMARY KEY,
    cdhash    TEXT NOT NULL,
    criado_em TEXT NOT NULL
);
'''
p.write_text(t, encoding="utf-8")

# app.py
p = RAIZ / "app.py"
t = p.read_text(encoding="utf-8")

if "class DesafioIn" not in t:
    t = t.replace("class FilaIn(BaseModel):", '''class DesafioIn(BaseModel):
    device_id: str
    player_id: str | None = None
    corpo_b64: str | None = None
    sig: str | None = None


class RespostaDesafioIn(BaseModel):
    desafio_id: str
    device_id: str
    sha256: str
    corpo_b64: str | None = None
    sig: str | None = None


class FilaIn(BaseModel):''')

if "@app.post(\"/api/desafio\")" not in t:
    marcador = "@app.post(\"/match/preflight\")"
    bloco = '''def _exigir_assinatura(device_id: str, corpo_b64: str | None, sig: str | None,
                       texto: str) -> None:
    if not corpo_b64 or not sig:
        raise HTTPException(401, f"{texto} exige corpo assinado")
    dispositivo = db.um("SELECT pubkey FROM devices WHERE device_id = ?", (device_id,))
    if not dispositivo or not dispositivo["pubkey"]:
        raise HTTPException(401, "device sem chave registrada")
    if not verificar_assinatura(dispositivo["pubkey"], corpo_b64.encode(), sig):
        raise HTTPException(401, f"assinatura do {texto} invÃ¡lida")


@app.post("/api/desafio")
def abrir_desafio(corpo: DesafioIn, request: Request) -> dict:
    """Servidor escolhe uma faixa do manifesto; o app prova que lÃª o arquivo."""
    limitar(request)
    _exigir_assinatura(corpo.device_id, corpo.corpo_b64, corpo.sig, "desafio")
    manifesto = manifesto_atual()
    faixas = (manifesto or {}).get("ranges") or []
    if not faixas:
        raise HTTPException(409, "manifesto_incompleto: rode o cron de hashes")
    escolhida = random.choice(faixas)
    identificador = uuid.uuid4().hex[:16]
    db.executar(
        "INSERT INTO desafios (id, device_id, idx, offset, length, criado_em)"
        " VALUES (?,?,?,?,?,?)",
        (identificador, corpo.device_id, int(escolhida["idx"]),
         int(escolhida["offset"]), int(escolhida["length"]), db.agora()),
    )
    return {"desafio_id": identificador, "idx": int(escolhida["idx"]),
            "offset": int(escolhida["offset"]), "length": int(escolhida["length"]),
            "expira_s": 120}


@app.post("/api/desafio/responder")
def responder_desafio(corpo: RespostaDesafioIn, request: Request) -> dict:
    limitar(request)
    _exigir_assinatura(corpo.device_id, corpo.corpo_b64, corpo.sig, "desafio")
    linha = db.um("SELECT * FROM desafios WHERE id = ?", (corpo.desafio_id,))
    if not linha:
        raise HTTPException(404, "desafio inexistente")
    if linha["device_id"] != corpo.device_id:
        raise HTTPException(403, "desafio de outro aparelho")
    if linha["respondido_em"]:
        raise HTTPException(409, "desafio jÃ¡ respondido")
    if not recente(linha["criado_em"], 120):
        raise HTTPException(409, "desafio expirado")

    manifesto = manifesto_atual() or {}
    faixa = next((f for f in (manifesto.get("ranges") or [])
                  if int(f["idx"]) == int(linha["idx"])), None)
    if not faixa:
        raise HTTPException(409, "manifesto sem a faixa do desafio")
    ok = hmac.compare_digest(str(corpo.sha256).lower(), str(faixa["sha256"]).lower())
    db.executar("UPDATE desafios SET respondido_em = ?, respondido_ok = ? WHERE id = ?",
                (db.agora(), 1 if ok else 0, corpo.desafio_id))
    return {"ok": ok, "idx": int(linha["idx"])}


''' + marcador
    if "def abrir_desafio" not in t:
        t = t.replace(marcador, bloco, 1)

# preflight exige desafio respondido
if "desafio_ausente: peÃ§a o desafio" not in t:
    alvo = '    laudo = _admissao(corpo)\n    if laudo["motivos"]:'
    novo = '''    laudo = _admissao(corpo)
    if laudo["motivos"]:'''
    t = t.replace(alvo, novo)
    alvo2 = '    if laudo["motivos"]:\n        raise HTTPException(409, "; ".join(laudo["motivos"]))\n    identificador = uuid.uuid4().hex[:16]'
    novo2 = '''    if laudo["motivos"]:
        raise HTTPException(409, "; ".join(laudo["motivos"]))

    desafio = db.um(
        "SELECT * FROM desafios WHERE device_id = ? ORDER BY criado_em DESC LIMIT 1",
        (corpo.device_id,),
    )
    if not desafio or not recente(desafio["criado_em"], 300):
        raise HTTPException(409, "desafio_ausente: peÃ§a o desafio de offset")
    if desafio["respondido_ok"] != 1:
        raise HTTPException(409, "desafio_divergente: refaÃ§a o desafio")

    identificador = uuid.uuid4().hex[:16]'''
    t = t.replace(alvo2, novo2)

# concorrÃªncia de conta no start
if "concorrente: jogador jÃ¡ estÃ¡ em partida" not in t:
    marcador2 = "    erro_preflight = _preflight_valido("
    bloco2 = '''    aberta = db.um(
        "SELECT id FROM matches WHERE player_id = ? AND estado IN ('em_checagem','ativa')"
        " ORDER BY criado_em DESC LIMIT 1",
        (corpo.player_id,),
    )
    if aberta:
        raise HTTPException(409, f"concorrente: jogador jÃ¡ estÃ¡ na partida {aberta['id']}")

''' + marcador2
    t = t.replace(marcador2, bloco2, 1)

p.write_text(t, encoding="utf-8")
print("ok: desafio, guard e concorrÃªncia")

