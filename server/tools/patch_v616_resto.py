"""v6.16 — API de desafio, guard cdhash no servidor, pesos e testes."""
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent.parent

# APIClient: tipos e métodos
p = RAIZ / "ios/GuardFF/Net/APIClient.swift"
t = p.read_text(encoding="utf-8")
if "struct DesafioResp" not in t:
    t = t.replace("struct ProbeJSON: Encodable {", '''struct DesafioReq: Encodable {
    let deviceId: String
    let playerId: String?
    let corpoB64: String
    let sig: String

    enum CodingKeys: String, CodingKey {
        case deviceId = "device_id"
        case playerId = "player_id"
        case corpoB64 = "corpo_b64"
        case sig
    }
}

struct DesafioResp: Decodable {
    let desafioId: String
    let idx: Int
    let offset: Int
    let length: Int
    let expiraS: Int
}

struct RespostaDesafioReq: Encodable {
    let desafioId: String
    let deviceId: String
    let sha256: String
    let corpoB64: String
    let sig: String

    enum CodingKeys: String, CodingKey {
        case desafioId = "desafio_id"
        case deviceId = "device_id"
        case sha256
        case corpoB64 = "corpo_b64"
        case sig
    }
}

struct RespostaDesafioResp: Decodable {
    let ok: Bool
    let idx: Int
}

struct ProbeJSON: Encodable {''')

if "func desafio(" not in t:
    t = t.replace("    func iniciarPartida(_ corpo: StartReq) async throws -> StartResp {",
'''    func desafio(deviceId: String, playerId: String, corpoB64: String,
                 sig: String) async throws -> DesafioResp {
        try await post("desafio",
                       corpo: DesafioReq(deviceId: deviceId, playerId: playerId,
                                         corpoB64: corpoB64, sig: sig),
                       tipo: DesafioResp.self)
    }

    func responderDesafio(desafioId: String, deviceId: String, sha256: String,
                          corpoB64: String, sig: String) async throws -> RespostaDesafioResp {
        try await post("desafio/responder",
                       corpo: RespostaDesafioReq(desafioId: desafioId, deviceId: deviceId,
                                                 sha256: sha256, corpoB64: corpoB64,
                                                 sig: sig),
                       tipo: RespostaDesafioResp.self)
    }

    func iniciarPartida(_ corpo: StartReq) async throws -> StartResp {''')
p.write_text(t, encoding="utf-8")

# Coletor: cdhash do próprio guard
p = RAIZ / "ios/GuardFF/Core/Coletor.swift"
t = p.read_text(encoding="utf-8")
if "guardCdhash =" not in t:
    t = t.replace("        fatos.imagens = Array(proprio.imagens.prefix(300))",
                  "        fatos.imagens = Array(proprio.imagens.prefix(300))\n"
                  "        if let exe = Bundle.main.executableURL,\n"
                  "           let laudoProprio = try? MachOAlvo.inspecionar(exe) {\n"
                  "            fatos.guardCdhash = laudoProprio.cdhashSHA1\n"
                  "        }")
p.write_text(t, encoding="utf-8")

# servidor: heartbeat guarda cdhash
p = RAIZ / "server/app.py"
t = p.read_text(encoding="utf-8")
if "INSERT INTO guard_hashes" not in t:
    alvo = '    if corpo.assinatura_horas_restantes is not None:'
    t = t.replace(alvo, '''    if corpo.guard_cdhash:
        db.executar(
            "INSERT INTO guard_hashes (device_id, cdhash, criado_em) VALUES (?,?,?)"
            " ON CONFLICT(device_id) DO UPDATE SET cdhash=excluded.cdhash,"
            " criado_em=excluded.criado_em",
            (corpo.device_id, corpo.guard_cdhash, db.agora()),
        )
''' + alvo)

# preflight: guard alterado
if "guard_alterado" not in t:
    alvo = '    desafio = db.um(\n        "SELECT * FROM desafios WHERE device_id = ? ORDER BY criado_em DESC LIMIT 1",'
    t = t.replace(alvo, '''    permitidos_guard = {x.strip().upper() for x in
                        os.environ.get("FFGUARD_GUARD_CDHASHES", "").split(",") if x.strip()}
    if permitidos_guard:
        registrado = db.um("SELECT cdhash FROM guard_hashes WHERE device_id = ?",
                           (corpo.device_id,))
        if not registrado or registrado["cdhash"].upper() not in permitidos_guard:
            raise HTTPException(409, "guard_alterado: build do guard fora da lista")

''' + alvo)
p.write_text(t, encoding="utf-8")

# pesos
p = RAIZ / "server/data/pesos.example.json"
import json
d = json.loads(p.read_text(encoding="utf-8"))
d["probes"]["desafio_divergente"] = {"peso": 0.95, "metodo": "arquivo_desafio"}
d["probes"]["guard_alterado"] = {"peso": 0.90, "metodo": "guard_cdhash"}
p.write_text(json.dumps(d, indent=2, ensure_ascii=False), encoding="utf-8")

print("ok: api/servidor/pesos v6.16")
