"""Reaplica a seção 16 (v6.10) em PENDENCIAS sem tocar em encoding."""
from pathlib import Path

P = Path(__file__).resolve().parent.parent.parent / "docs" / "PENDENCIAS.md"
t = P.read_text(encoding="utf-8")

alvo = "| B2 | registrado em DETECCAO: 37 dos 90 probes"
linhas = t.splitlines()
for i, linha in enumerate(linhas):
    if linha.startswith(alvo):
        linhas[i] = ("| B2 | DETECCAO com cobertura por lado: cliente 60 probes "
                     "(37 testados, 23 sem) e servidor 31 (9 testados, 22 sem) |")
        break

texto = "\n".join(linhas).rstrip() + "\n\n" + """## 16. v6.10 — destravar o CI

| item | estado |
|---|---|
| F1 | `MotorApple` saiu do pacote: está em `ios/GuardFF/MotorApple/` como fonte do app; `Package.swift` só tem Motor + MotorTests |
| F2 | `motor-windows` em `windows-2022`, toolchain por winget e `swift.exe` descoberto em `$env:SystemDrive\\Library`; sem action de terceiro |
| F3 | `Package.swift` com `swiftLanguageVersions: [.v5]` |
| F4 | 8 testes em `swift-testing`: cdhash 20→40, faixas determinísticas, marco idempotente, perfil passado/futuro/ausente/ilegível, chip/risco, versão |
| F5 | `needs` removido: `motor-windows` e `ios` correm em paralelo |
| F6 | `workflow_dispatch` presente |
| F7 | `gate.sh --ci` pula o passo local sem Swift e segue |
| F8 | `.gitignore` com `*.bundle`, `.build/`, `DerivedData/`, `*.xcodeproj`, `*.ipa` |
| F9 | `PerfilApple` devolve `.semPerfil` / `.ilegivel` / `.expiracao`; fora do intervalo é indeterminado |
| F10 | cobertura separada por lado no DETECCAO: cliente 60 (37/23), servidor 31 (9/22) |

**Push:** continua sem remote e sem credencial neste ambiente. Commit pronto e bundle
em `ffguard.bundle`; o push precisa do token.
"""
P.write_text(texto, encoding="utf-8")

ruins = sum(texto.count(x) for x in
            ["Ã©", "Ã£", "Ã§", "Ã¡", "Ã³", "Ãº", "Ã­", "Ãª", "Ã´", "Ãµ", "â€"])
print("mojibake=", ruins)
print("secoes=", [l for l in texto.splitlines() if l.startswith("## 1")])
