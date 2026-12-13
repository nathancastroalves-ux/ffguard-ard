"""v6.16 — cliente: cdhash do guard no heartbeat e desafio de offset."""
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent.parent

# Fatos
p = RAIZ / "ios/GuardFF/Core/Probe.swift"
t = p.read_text(encoding="utf-8")
if "guardCdhash" not in t:
    t = t.replace('    var origemGuard: String = "appstore"',
                  '    var origemGuard: String = "appstore"\n    var guardCdhash: String?')
p.write_text(t, encoding="utf-8")

# HeartbeatReq
p = RAIZ / "ios/GuardFF/Net/APIClient.swift"
t = p.read_text(encoding="utf-8")
if 'case guardCdhash = "guard_cdhash"' not in t:
    t = t.replace('    let assinaturaHorasRestantes: Double?',
                  '    let assinaturaHorasRestantes: Double?\n    let guardCdhash: String?')
    t = t.replace('        case assinaturaHorasRestantes = "assinatura_horas_restantes"',
                  '        case assinaturaHorasRestantes = "assinatura_horas_restantes"\n        case guardCdhash = "guard_cdhash"')
p.write_text(t, encoding="utf-8")

# GuardModel: manda cdhash e faz desafio antes do preflight
p = RAIZ / "ios/GuardFF/Core/GuardModel.swift"
t = p.read_text(encoding="utf-8")
if "guardCdhash: fatos.guardCdhash" not in t:
    t = t.replace("                assinaturaHorasRestantes: perfilHoras",
                  "                assinaturaHorasRestantes: perfilHoras,\n                guardCdhash: fatos.guardCdhash")
if "api.desafio" not in t:
    alvo = "            // G1: pré-partida assinada antes de qualquer start."
    bloco = '''            // v6.16: desafio de offset — o servidor escolhe uma faixa e eu provo leitura.
            if let caminho = fatos.binario {
                let corpoD = ["device_id": deviceID, "player_id": jogador,
                              "ts": String(Int(Date().timeIntervalSince1970))]
                if let dadosD = try? JSONSerialization.data(withJSONObject: corpoD,
                                                            options: [.sortedKeys]) {
                    let b64D = dadosD.base64EncodedString()
                    if let sigD = binding.assinar(Data(b64D.utf8)),
                       let desafio = try? await api.desafio(deviceId: deviceID,
                                                            playerId: jogador,
                                                            corpoB64: b64D,
                                                            sig: sigD.base64EncodedString()) {
                        let url = URL(fileURLWithPath: caminho)
                        if let medida = try? Hashing.faixa(url,
                                                           offset: Int64(desafio.offset),
                                                           length: desafio.length) {
                            let corpoR = ["desafio_id": desafio.desafioId,
                                          "device_id": deviceID,
                                          "sha256": medida.hex,
                                          "ts": String(Int(Date().timeIntervalSince1970))]
                            if let dadosR = try? JSONSerialization.data(withJSONObject: corpoR,
                                                                        options: [.sortedKeys]) {
                                let b64R = dadosR.base64EncodedString()
                                if let sigR = binding.assinar(Data(b64R.utf8)) {
                                    _ = try? await api.responderDesafio(
                                        desafioId: desafio.desafioId,
                                        deviceId: deviceID,
                                        sha256: medida.hex,
                                        corpoB64: b64R,
                                        sig: sigR.base64EncodedString()
                                    )
                                }
                            }
                        }
                    }
                }
            }

''' + alvo
    t = t.replace(alvo, bloco, 1)
p.write_text(t, encoding="utf-8")

print("ok: cliente v6.16")
