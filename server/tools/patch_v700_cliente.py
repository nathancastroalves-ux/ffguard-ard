"""v7.0 — cliente: iniciar FF, keep-alive, botão INICIAR e marca do install."""
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent.parent

# StartReq
p = RAIZ / "ios/GuardFF/Net/APIClient.swift"
t = p.read_text(encoding="utf-8")
if "viaGuard" not in t:
    t = t.replace("    let capacidadeMemoria: String\n    let origemGuard: String",
                  "    let capacidadeMemoria: String\n    let origemGuard: String\n    let viaGuard: Bool")
    t = t.replace('        case origemGuard = "origem_guard"',
                  '        case origemGuard = "origem_guard"\n        case viaGuard = "via_guard"')
p.write_text(t, encoding="utf-8")

# GuardModel: abre FF, keep-alive, encerra
p = RAIZ / "ios/GuardFF/Core/GuardModel.swift"
t = p.read_text(encoding="utf-8")
if "AbrirApp.abrirFreeFire" not in t:
    t = t.replace("                origemGuard: fatos.origemGuard,",
                  "                origemGuard: fatos.origemGuard,\n                viaGuard: true,")
    t = t.replace("            partidaAtual = inicio.matchId\n            inicioPartida = Date()",
                  "            partidaAtual = inicio.matchId\n"
                  "            inicioPartida = Date()\n"
                  "            _ = AbrirApp.abrirFreeFire()\n"
                  "            KeepAlive.compartilhado.iniciar()")
    t = t.replace("        timerHeartbeat?.invalidate()\n        timerHeartbeat = nil",
                  "        timerHeartbeat?.invalidate()\n        timerHeartbeat = nil\n"
                  "        KeepAlive.compartilhado.parar()")
p.write_text(t, encoding="utf-8")

# GuardView: botão INICIAR + legenda
p = RAIZ / "ios/GuardFF/UI/GuardView.swift"
t = p.read_text(encoding="utf-8")
t = t.replace('Text(modelo.enviando ? "ENVIANDO…" : "ENTRAR NA FILA")',
              'Text(modelo.enviando ? "ENVIANDO…" : "INICIAR")')
if "abre o Free Fire" not in t:
    t = t.replace("        .disabled(!modelo.podeEntrar)\n    }",
                  "        .disabled(!modelo.podeEntrar)\n"
                  "    }\n\n"
                  "    private var legendaIniciar: some View {\n"
                  "        Text(\"abre o Free Fire · fica em segundo plano · não feche, senão é W.O.\")\n"
                  "            .font(.custom(\"JetBrains Mono\", size: 8))\n"
                  "            .foregroundStyle(Paleta.fraco2)\n"
                  "            .multilineTextAlignment(.center)\n"
                  "            .frame(maxWidth: .infinity)\n"
                  "    }", 1)
    t = t.replace("            botaoPrincipal\n            if let resultado",
                  "            botaoPrincipal\n            legendaIniciar\n            if let resultado")
p.write_text(t, encoding="utf-8")

# instalação: marca
for nome in ("install/template.html", "install/index.html"):
    p = RAIZ / nome
    if not p.exists():
        continue
    t = p.read_text(encoding="utf-8")
    t = t.replace('<div class="brand">GUARD<span> FF</span></div>',
                  '<div class="brand">MOON<span> GUARD</span></div>')
    p.write_text(t, encoding="utf-8")

print("ok: cliente iniciar/keepalive")
