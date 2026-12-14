# Pesquisa 3 — novidades 13/12/2026

## Fontes

- iOS Guide (estado de jailbreak por modelo): https://ios.cfw.guide/get-started/select-iphone/
- LiveContainer (executa app sem instalar + injeta tweaks):
  https://github.com/LiveContainer/LiveContainer e
  https://livecontainer.github.io/docs/guides/tweaks
- Coruna, exploit kit iOS com 23 vulnerabilidades (Google TAG, mar/2026):
  https://cloud.google.com/blog/topics/threat-intelligence/coruna-powerful-ios-exploit-kit
- Dopamine / palera1n / TrollStore / TrollFools / kfd: como antes.

## 1. Estado real por chip (correção importante)

| aparelho | chip | último iOS com jailbreak |
|---|---|---|
| iPhone 15/15 Pro | A16/A17 | 17.3.1 |
| iPhone 14 | A15 | 17.3.1 |
| iPhone 13 | A15 | 17.3.1 |
| iPhone 12 | A14 | 17.3.1 |
| iPhone SE 2 / 11 / XR? | A13 (SE2, 11) | **26.0.1** |
| iPhone XR / XS | A12 | **18.7.1** |

O nosso `risco_alto` estava generoso com A12 em 26.0.x. **Corrigido na v6.22:** A12 para
em 18.7.1; 26.0.x é só A13. Isso muda a admissão de A12 em iOS 26 para "risco baixo" —
e o T12/T1 medem em cima do número certo.

## 2. LiveContainer — injeção sem instalar

- Roda o app **dentro** do host (não é emulador): patcheia o Mach-O do convidado
  (`MH_EXECUTE` → `MH_DYLIB`), injeta `TweakLoader.dylib`, carrega ElleKit e tweaks.
- Não precisa instalar o FF: `LSApplicationWorkspace` não lista o bundle.
- Containers de convidados **não são sandboxed** entre si.
- Com JIT (StikDebug), pula codesign por completo.

Consequência para nós: o FF roda, o processo existe, mas o bundle não está instalado.
O guard via `AppLookup` diria "não localizado" e cairia em indeterminado — o que é
honesto, mas não é detecção. **v6.22 adicionou:**
`container_alternativo` (0,85) quando o pid do FF existe e o bundle não está instalado;
`livecontainer_instalado` (0,80) por bundle id (`com.kdt.livecontainer`).

## 3. Coruna — 23 vulnerabilidades em um kit

Kit de exploit iOS com 23 falhas encadeadas, usado por múltiplos atores (TAG, 2026).
Leitura defensiva: assume-se que **existe** cadeia pública/privada capaz de kernel r/w
em versões recentes. Por isso a arquitetura certa não é "detectar o exploit", é:

1. servidor autoritativo (já é);
2. kill switch/sombra em horas (já é);
3. telemetria e comportamento (ainda não);
4. integridade de arquivo/asset (já é) + memória onde há canal (T12).

## 4. JIT e debug remoto

- StikDebug habilita JIT via serviço de desenvolvedor (pareamento), sem jailbreak.
- JIT + LiveContainer = tweaks dinâmicos sem IPA reinjetado.
- Detecção possível: pareamento/Developer Mode (`devmode_ativo`, informativo), processo
  sem bundle (v6.22), `image_fora_sistema` no nosso processo, P_TRACED contínuo.

## 5. Hardware

- XIM Matrix/KMBox: o iPhone vê HID de mouse/teclado; `GCMouse`/`GCKeyboard` pegam
  parte, mas adaptador que emula toque não aparece.
- Continua B1/B2: câmera/segunda pessoa e HID fora do stack.

## 6. O que ainda falta (ordem)

1. **T1 + T12 na bancada** — sem números, peso é chute.
2. `devmode_ativo` informativo por partida (Developer Mode/pareamento), sem punir sozinho.
3. Detecção de JIT no processo do FF (região `VM_PROT_EXECUTE|WRITE`) — camada 1.
4. Índice de bundles proibidos versionado no servidor (LiveContainer, iGameGod, TrollStore,
   ESIGN/Feather/Scarlet) com atualização sem deploy.
5. Telemetria de gameplay (você pediu para não fazer agora).
6. VPS/pinning (depois).
