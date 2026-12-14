"""v6.18 — heartbeat periódico em partida e desafio recorrente."""
from pathlib import Path

p = Path(__file__).resolve().parent.parent.parent / "ios/GuardFF/Core/GuardModel.swift"
t = p.read_text(encoding="utf-8")

inicio = t.find("            let corpoHB = [")
fim = t.find("            guard heartbeat.tunel else {")
assert inicio != -1 and fim != -1

bloco = t[inicio:fim]
t = t[:inicio] + "            let heartbeat = try await enviarHeartbeat()\n\n" + t[fim:]

metodo = '''
    /// v6.18 — heartbeat reutilizável: pré-partida e loop de partida.
    private func enviarHeartbeat() async throws -> HeartbeatResp {
        let corpoHB = [
            "device_id": deviceID,
            "player_id": jogador,
            "ts": Int(Date().timeIntervalSince1970),
        ] as [String: Any]
        let dadosHB = try JSONSerialization.data(withJSONObject: corpoHB)
        let b64HB = dadosHB.base64EncodedString()
        guard let sigHB = binding.assinar(Data(b64HB.utf8)) else {
            throw APIErro.transporte("não consegui assinar o heartbeat")
        }
        return try await api.heartbeat(HeartbeatReq(
            deviceId: deviceID,
            playerId: jogador.isEmpty ? nil : jogador,
            fp: fatos.fp,
            modelo: fatos.modelo,
            origem: "app",
            rttMs: nil,
            corpoB64: b64HB,
            sig: sigHB.base64EncodedString(),
            relogioMs: Int(Date().timeIntervalSince1970 * 1000),
            assinaturaHorasRestantes: perfilHoras,
            guardCdhash: fatos.guardCdhash,
            traced: Jailbreak.depuradorPresente()
        ))
    }

    private func iniciarHeartbeatDePartida() {
        timerHeartbeat?.invalidate()
        timerHeartbeat = Timer.scheduledTimer(withTimeInterval: 25, repeats: true) { [weak self] _ in
            guard let self else { return }
            Task {
                if let resposta = try? await self.enviarHeartbeat(), resposta.desafio == true {
                    await self.cumprirDesafio()
                }
            }
        }
    }
'''
t = t.replace("    private var inicioPartida: Date?", "    private var inicioPartida: Date?\n    private var timerHeartbeat: Timer?")
# insere o método antes de cumprirDesafio
t = t.replace("    /// v6.18 — desafio de offset", metodo + "\n    /// v6.18 — desafio de offset", 1)

# inicia/para o loop
if "iniciarHeartbeatDePartida()" not in t.split("private func iniciarHeartbeatDePartida")[0]:
    t = t.replace("            inicioPartida = Date()", "            inicioPartida = Date()\n            iniciarHeartbeatDePartida()")
    t = t.replace("        partidaAtual = nil\n", "        partidaAtual = nil\n        timerHeartbeat?.invalidate()\n        timerHeartbeat = nil\n")

p.write_text(t, encoding="utf-8")
print("ok: heartbeat de partida")
