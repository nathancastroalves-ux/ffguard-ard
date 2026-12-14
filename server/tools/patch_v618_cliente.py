"""v6.18 — cliente: traced no heartbeat, desafio em partida, duração."""
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent.parent

# HeartbeatResp
p = RAIZ / "ios/GuardFF/Core/Probe.swift"
t = p.read_text(encoding="utf-8")
if "let desafio: Bool?" not in t:
    t = t.replace("    let partida: String?\n}", "    let partida: String?\n    let desafio: Bool?\n}")
p.write_text(t, encoding="utf-8")

# HeartbeatReq + FimReq
p = RAIZ / "ios/GuardFF/Net/APIClient.swift"
t = p.read_text(encoding="utf-8")
if "let traced: Bool?" not in t:
    t = t.replace("    let guardCdhash: String?\n",
                  "    let guardCdhash: String?\n    let traced: Bool?\n")
    t = t.replace('        case guardCdhash = "guard_cdhash"',
                  '        case guardCdhash = "guard_cdhash"\n        case traced')
if "duracaoMs" not in t:
    t = t.replace("    let perfilExpirado: Bool\n",
                  "    let perfilExpirado: Bool\n    let duracaoMs: Int?\n")
    t = t.replace('        case perfilExpirado = "perfil_expirado"',
                  '        case perfilExpirado = "perfil_expirado"\n        case duracaoMs = "duracao_ms"')
p.write_text(t, encoding="utf-8")

# GuardModel
p = RAIZ / "ios/GuardFF/Core/GuardModel.swift"
t = p.read_text(encoding="utf-8")

if "inicioPartida" not in t:
    t = t.replace("    private var observadorTunel: AnyCancellable?",
                  "    private var observadorTunel: AnyCancellable?\n    private var inicioPartida: Date?")

t = t.replace("                guardCdhash: fatos.guardCdhash\n",
              "                guardCdhash: fatos.guardCdhash,\n                traced: Jailbreak.depuradorPresente()\n")

t = t.replace("                devmodeIncerto: fatos.devmodeIncerto,\n                perfilExpirado:",
              "                devmodeIncerto: fatos.devmodeIncerto,\n                duracaoMs: inicioPartida.map { Int(Date().timeIntervalSince($0) * 1000) },\n                perfilExpirado:")

# extrai o bloco inline do desafio para um método
inicio = t.find("            // v6.16: desafio de offset")
fim = t.find("            // G1: pré-partida assinada")
if inicio != -1 and fim != -1 and "private func cumprirDesafio" not in t:
    bloco = t[inicio:fim]
    t = t[:inicio] + "            await cumprirDesafio()\n\n" + t[fim:]
    metodo = '''
    /// v6.18 — desafio de offset: também é chamado no meio da partida pelo heartbeat.
    private func cumprirDesafio() async {
''' + bloco.replace("            // v6.16: desafio de offset — o servidor escolhe uma faixa e eu provo leitura.\n", "") + '''
    }
'''
    t = t.rstrip() + "\n" + metodo

# agenda o desafio quando o servidor pedir
if "heartbeat.desafio == true" not in t:
    t = t.replace("            if heartbeat.tunel {",
                  "            if heartbeat.desafio == true {\n                await cumprirDesafio()\n            }\n"
                  "            if heartbeat.tunel {")

# marca o início da partida
if "inicioPartida = Date()" not in t:
    t = t.replace("            partidaAtual = inicio.matchId", "            partidaAtual = inicio.matchId\n            inicioPartida = Date()")

p.write_text(t, encoding="utf-8")
print("ok: cliente v6.18")
