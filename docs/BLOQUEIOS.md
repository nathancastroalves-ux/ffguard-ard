# O que o Moon Guard bloqueia hoje e o que falta (13/12/2026)

## Matriz ataque → bloqueio

| # | técnica de injeção/abuso | estado | como |
|---|---|---|---|
| 1 | tweak dylib em jailbreak (ElleKit/Substrate) | **bloqueia** | `fork_escapou`, `/var/jb`, `dylib_injetada`, imagens do dyld |
| 2 | TrollStore/TrollFools (≤17.0, patch de arquivo) | **bloqueia** | cdhash, faixas, Unity, `Data/` |
| 3 | IPA reassinado (iOSGods/ESIGN/Feather/Scarlet) | **bloqueia** | cdhash ≠ cron + faixas |
| 4 | LiveContainer/TweakLoader (app sem instalar) | **bloqueia** | processo vivo sem bundle instalado + bundle id |
| 5 | Frida (server/gadget) | **bloqueia parcial** | exports, thread, porta 27042; gadget furtivo escapa |
| 6 | LLDB/debugserver | **bloqueia parcial** | P_TRACED no heartbeat; breakpoint não é olhado |
| 7 | iGameGod/iGG em memória (JB) | **não** | sem canal; T12 mede |
| 8 | kfd (KRKW sem JB) | **parcial** | camada 1 onde `task_for_pid` funciona; T12 |
| 9 | MacDirtyCow | **bloqueia** | arquivo + RASP |
| 10 | Fugu15/PPL bypass | **bloqueia** | probes de JB |
| 11 | Coruna (cadeia de 23 vulns) | **não** | kernel; só comportamento/gravação |
| 12 | HID externo (KMBox/XIM) | **parcial** | GCMouse/GCKeyboard; toque emulado escapa |
| 13 | câmera apontada/segunda pessoa | **não** | sem sinal de software |
| 14 | captura de tela/AirPlay | **parcial** | UIScreen/capturada |
| 15 | speed changer | **bloqueia parcial** | duração × relógio (3%) |
| 16 | MITM do nosso API | **parcial** | pinning implementado, desligado até cert |
| 17 | replay de amostra/veredito | **bloqueia** | nonce, preflight, desafio de offset |
| 18 | boosting/colusão | **parcial** | concorrência, grafo de device, votos |
| 19 | JIT/região RWX no FF | **parcial** | varredura RWX na camada 1 |
| 20 | emulador/Corellium | **parcial** | `vm_assinatura` |

## Pesquisa nova (13/12/2026)

**iOS Security Suite** (open source, referência OWASP MASVS v8) lista detecções que
ainda não temos:

- **runtime hook detector** — verifica se o IMP de um método/seletor mudou em relação
  ao esperado, com whitelist de dyld;
- **MSHook detector** — compara o prólogo da função com o esperado;
- **breakpoint detector** — procura instrução de breakpoint (BRK) em função crítica;
- **watchpoint detector**;
- **denySymbolHook** — trava hook de símbolo Swift;
- **Lockdown Mode detector** — informativo;
- **file integrity** — hash de Mach-O, mobileprovision e bundle id (já temos cdhash).

Fonte: https://github.com/securing/IOSSecuritySuite

**Frida** segue evoluindo (releases 17.x) com gadget cada vez mais discreto e Stalker
melhor; nosso `frida_export`/`thread`/porta 27042 pega o padrão, não o gadget
renomeado. Mitigação: RASP do guard + verificação de IMP/prólogo + comportamento.

**Apple Lockdown Mode** reduz superfície de exploit; detectar e tratar como contexto
(usuário convicto), não como suspeito.

## O que falta, em ordem

1. **v7.1 — RASP de hook**: verificar IMP de métodos críticos (DeviceBinding, Coletor,
   GuardModel.entrarNaFila), prólogo de funções Swift (mangled), varredura de BRK no
   nosso `__TEXT`, e `denySymbolHook` onde possível. Tudo local, sem aparelho.
2. **v7.2 — anti-hook + breakpoint no FF** onde houver canal (camada 1 do T12).
3. **v7.3 — telemetria de gameplay** (gated por decisão do dj): único caminho para
   kfd/Coruna/HID/câmera.
4. **v7.4 — obfuscação**: strip já feito; falta strings e nomes de símbolos
   (`-Xlinker -x`/obfuscator), e mover segredos para o servidor.
5. **v7.5 — App Attest** (conta paga) para atestação criptográfica.
6. **v7.6 — pinning real** com o certificado do VPS.

## Números de hoje

110 probes · 42 testes de motor · 13 cenários de API · CI 3 jobs verde · IPA 1.3.0.
T1/T12 continuam sendo o que separa "pronto" de "provado".
