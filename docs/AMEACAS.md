# Mapa de ameaças — injeção de hack no Free Fire (iOS)

Pesquisa defensiva: o objetivo é enumerar superfícies de injeção para fechar buracos no
Moon Guard. Nada aqui é receita de uso; é catálogo de mecanismo → versão → probe.

Fontes consultadas (13/12/2026): [Frida iOS](https://frida.re/docs/ios/),
[Dopamine](https://ellekit.space/dopamine/), [TrollStore](https://github.com/opa334/TrollStore),
[TrollFools](https://github.com/Lessica/TrollFools), [kfd](https://github.com/felix-pb/kfd),
[iOS Guide](https://ios.cfw.guide/installing-trollstore/).

## 1. Injeção dentro do processo do jogo

| # | mecanismo | como funciona | versões iOS | nosso probe | buraco |
|---|---|---|---|---|---|
| A1 | tweak dylib em jailbreak | Dopamine rootless + ElleKit/Substrate injeta dylib no app | A8–A13: 15.0–18.7.1 e 26.0–26.0.1; A14–A17/M1–M2: 15.0–17.3.1 | `fork_escapou`, `/var/jb`, `dylib_injetada`, `hide_jailbreak_suspeito`, `scheme_jb` | jailbreak "escondido" e memória pura |
| A2 | TrollStore + TrollFools / Patched-TS-App | CoreTrust multi-signer assina IPA com entitlements; TrollFools injeta dylib **in-place** em app da App Store (insert_dylib + ChOma) | 14.0b2–16.6.1, 16.7 RC, 17.0 | cdhash, `text_sha`, 53 faixas | binário modificado é pego; app **em memória** não |
| A3 | IPA repack (mod menu iOSGods/ESIGN/Scarlet/Sideloadly + dylib) | reassina o FF com aimbot/ESP embutido | qualquer (cert revogado/enterprise) | cdhash ≠ baseline, `range_divergente` | só funciona se o baseline existir para aquela versão |
| A4 | Frida | `frida-server` (JB) ou gadget embutido no IPA; hook em funções, unpin de TLS, esconde probes | 13+ | `frida_export`, `frida_thread`, `porta_27042` | gadget renomeado, sem porta, via pipe |
| A5 | LLDB / debugserver | attach com `get-task-allow` (JB ou TrollStore) | 14+ | `p_traced` | attach que limpa `P_TRACED` |
| A6 | editor de memória | iGameGod (TrollStore), iGG, GameGuardian-like: lê/escreve memória do FF (aimbot/ESP/velocidade) | 14–17 | nenhum | **crítico**: não há leitura de memória runtime |
| A7 | kfd (kernel r/w sem JB) | PUAF (physpuppet ≤16.4, smith ≤16.5.1, landa ≤17.0) → KRKW; patch em memória, esconde artefatos | 15–17 | indireto | **crítico**: sem `/var/jb`, sem fork, assinatura intacta |
| A8 | MacDirtyCow | CVE-2022-46689, escrita COW em arquivos do sistema | 15.0–16.1.2 | cdhash/faixas | não cobre memória |
| A9 | PPL bypass (Fugu15-like) | quebra amfid/launchd, habilita unsigned code | 15.0–15.4.1 A12+ | jailbreak probes | raro hoje |
| A10 | exploit chain WebKit (Coruna/Pegasus) | spyware, não cheat de partida | amplo | — | fora de escopo |

## 2. Fora do processo (não toca o FF)

| # | mecanismo | nosso probe | buraco |
|---|---|---|---|
| B1 | segundo aparelho/câmera apontada para a tela, aim assist humano | — | **não detectável por software** |
| B2 | HID externo: KMBox, Pico, Arduino (mouse/teclado BT) | `mouse_externo`, `teclado_externo` (GCMouse/GCKeyboard) | HID que não passa pelo GameController |
| B3 | controle com macro (back paddles) | `controle_externo` | macros internas do controle |
| B4 | HDMI/capture card/AirPlay para PC | `segunda_tela`, `segunda_tela_cabo`, `segunda_tela_airplay`, `tela_capturada` | capture card que não cria `UIScreen` |
| B5 | acessibilidade/automação (Switch Control, Voice Control) | `switch_control`, `assistivetouch_ativo` | automação via atalhos |
| B6 | stream remoto (jogar no PC) | `sem_saida_video` + `tela_capturada` | latência só |
| B7 | boosting (outra pessoa joga) | grafo de device, `uid_divergente` | parcial |

## 3. Rede e servidor

| # | mecanismo | nosso probe | buraco |
|---|---|---|---|
| C1 | desligar túnel, VPN própria, DoH | `tunel_caido_em_partida`, `saida_fora_do_tunel`, `doh_publico`, `dns_bypass` | — |
| C2 | MITM do nosso API (JB) | — | **sem TLS pinning**: pode falsear heartbeat |
| C3 | replay de amostra/assinatura | frescor de 300 s, preflight de uso único, nonce | — |
| C4 | emulador/Corellium | `emulador`, GPU/Metal | paravirtualização boa |

## 4. Jogo (Unity / IL2CPP)

| # | mecanismo | nosso probe | buraco |
|---|---|---|---|
| D1 | patch do `UnityFramework.framework` (il2cpp) | `cryptid_unity` só | **sem faixas no UnityFramework** |
| D2 | dump de metadata il2cpp → offsets → patch em memória | — | depende de A6/A7 |
| D3 | patch do executável principal | cdhash, `text_sha`, 53 faixas | — |
| D4 | reassinatura | cdhash ≠ cron | precisa baseline por versão |

## 5. Linha do tempo (mais recente → mais antigo)

- **2026 — iOS 26**: Dopamine só em A12/A13, 26.0–26.0.1. 26.4+ sem JB público.
- **2025 — iOS 18**: Dopamine em A12/A13 até 18.7.1; A14+ nada.
- **2024 — iOS 17**: Dopamine A12–A17 até 17.3.1; TrollStore morre em 17.0.
- **2023 — 16.x**: kfd (KRKW sem JB), TrollStore até 16.6.1, MacDirtyCow até 16.1.2.
- **2022 — 15.x**: Fugu15 (15.0–15.4.1), palera1n (A11-), TrollStore.
- **2021 — 14.x**: checkra1n/unc0ver/Taurine; checkm8 é bootrom (A5–A11), permanente.

## 6. Cobertura real hoje

| camada | cobre | não cobre |
|---|---|---|
| integridade de arquivo | A2, A3, D3 | A6, A7, D2 |
| jailbreak | A1, A8, A9 | A7 (kfd puro) |
| instrumentação | A4, A5 | gadget furtivo |
| periféricos | B2–B4, B6 | B1, HID fora do GameController |
| rede | C1, C3 | C2 (MITM) |
| comportamento | nada | A6, A7, B7 |

## 7. O que falta — priorizado

**P0 (barato, fecha buraco grande)**

1. **Faixas no `UnityFramework.framework`**: mesmo esquema de 53 faixas do executável
   principal. Hoje um patch de il2cpp passa.
2. **Memória × disco**: ler páginas do `__TEXT` em runtime (`mach_vm_read_overwrite`) e
   comparar com o hash do arquivo. Pega inline hook e patch em memória sem tocar arquivo.
3. **TLS pinning + HMAC do corpo**: sem isso, um JB faz MITM no nosso API e mente probes.
4. **Allowlist de imagens dyld**: qualquer dylib fora da lista oficial = suspeito.
5. **Detecção de TrollStore/iGameGod**: bundle instalado, `apple-magnifier`, apps com
   entitlements de debug.

**P1**

6. Regiões `mach_vm_region` com `VM_PROT_EXECUTE|WRITE` (JIT/dylib dinâmica).
7. Integridade das páginas de metadata il2cpp em runtime.
8. Amostragem de telemetria de gameplay (precisão/HS%) para anomalia estatística.
9. Análise de frame do ReplayKit (overlay/ESP desenhado por cima).

**P2 (caro)**

10. App Attest (conta paga) — atestação de verdade.
11. Entropia/latência de toque como biometria de input.
12. Hardware externo de atestação.

## 8. Limites declarados

B1 (câmera/segunda pessoa), HID que não passa pelo stack do GameController e kfd com
patch 100% em memória **não** têm sinal de software confiável hoje. Para esses, a defesa
é comportamento + gravação obrigatória + árbitro — como já está no REGULAMENTO.

## 9. v6.14 — o que foi bloqueado

| ameaça | probe novo | peso |
|---|---|---|
| patch do `UnityFramework` (il2cpp/aimbot) | `unity_sha256` medido e comparado ao manifesto; deriva `unity_divergente` | 0,90 (solo com risco alto) |
| UnityFramework ausente/ilegível | `unity_ausente` | 0,55 |
| iGameGod/TrollStore instalados | `cheat_app_instalado` | 0,80 |
| TrollStore via `apple-magnifier` | `trollstore_presente` | 0,70 |
| MITM do nosso API | `Pinning` (SPKI em `FFGuardPins`, ativa quando preenchido) | — |

**Novo vetor confirmado na pesquisa:** `pymobiledevice3` (iOS 17+, e controle de tela
no iOS 27+) permite espelhar e **controlar** o iPhone de um PC Windows/Linux. O hack
roda no PC (CV aimbot) e o toque volta por serviço de desenvolvedor. Sinal possível:
`tela_capturada`/`UIScreen.isCaptured`, USB pareado (`usb_host_confiavel`) e Developer
Mode — nenhum é conclusivo. Continua como B1/B2 na prática: PC + captura + HID.

**iGameGod "jailed"** (não-JB) exige IPA reinjetado com overlay — binário muda, então
`cdhash`/`unity_divergente` pegam. A versão JB mexe em memória: buraco declarado.


## 10. Atualização v6.16

- **palera1n / checkm8** (A8–A11, iOS 15+): bootrom, permanente; independe de versão.
  Contra: `fork_escapou`, `/var/jb`, entitlements, cdhash.
- **TrollStore** morre em 17.0 (CoreTrust multi-signer); **TrollFools** injeta dylib até
  ali. Acima de 17.0 o caminho é IPA reassinado (cdhash/unity pegam) ou kfd (memória).
- **Dopamine**: A8–A13 até 18.7.1 e 26.0–26.0.1; A14–A17 só até 17.3.1.
- **kfd**: physpuppet ≤16.4, smith ≤16.5.1, landa ≤17.0. KRKW sem jailbreak.
- **pymobiledevice3**: espelha e controla iPhone de PC (iOS 17+; toque no 27+). Vetor
  B1/B2: PC + captura + HID; sinal só por `tela_capturada`/USB/Developer Mode.
- **MDM/supervisão**: perfil de configuração pode instalar app e VPN; não injeta no FF,
  mas controla rede — coberto por `saida_fora_do_tunel`/`doh_publico`.
- **JIT/entitlements**: TrollStore permite entitlements que o App Store nega; sem
  `CS_PLATFORMIZED` não injeta em processo de sistema — o alvo é o FF, não o guard.

### Novos controles v6.16

- desafio de offset: prova que o app lê o arquivo do jogo **agora**, não um hash colado;
- cdhash do guard no heartbeat: hook no guard deixa de ser invisível;
- concorrência de conta: duas partidas simultâneas bloqueiam admissão.
