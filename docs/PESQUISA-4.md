# Pesquisa 4 — o que a literatura e os grandes fazem (13/12/2026)

## Fontes novas

- AntiCheatPT — transformer em gameplay de CS2 (89,17% acc, AUC 93,36):
  https://arxiv.org/abs/2508.06348
- YAACS — detecção server-side de aimbot com LSTM (88,6% acc, **FPR 0,97%**):
  https://arxiv.org/abs/2607.04336
- Synopticon — detecção por consenso (voto de clientes/árbitros), privacy-preserving:
  https://arxiv.org/abs/2511.10992
- Vision-based cheat detection — detecta overlay/ESP no frame buffer com DNN:
  https://arxiv.org/abs/2103.10031
- Dataset 2026 de cheats de rede (flow disruption) + aimbot/wallhack:
  https://arxiv.org/abs/2606.06013
- Play Integrity API verdicts (app/device/account + requestHash):
  https://developer.android.com/google/play/integrity/verdicts

## 1. Cinco lições que mudam o nosso desenho

### 1.1 Veredito em três baldes (Play Integrity)

O padrão de mercado separa: **integridade do app**, **integridade do dispositivo** e
**integridade da conta**, com um hash do pedido para anti-replay. Nosso `/verdict` hoje
devolve estado + confidence + probes. Formalizar três baldes deixa o árbitro e a
apelação mais legíveis e permite banir por combinação certa (app limpo + device sujo).

### 1.2 Aimbot se detecta no servidor, com sequência

YAACS mostra que features de tempo (velocidade de mira, distância ao alvo, cadência)
com LSTM batem árvore de decisão em **FPR** (0,97% vs 2,68%). Consequência: telemetria
de resultado por partida (precisão, HS%, tempo de reação, dispersão) vale mais que
qualquer probe novo de arquivo. Você pediu para não fazer telemetria ainda; fica
registrado como o próximo ganho grande.

### 1.3 Overlay/ESP se detecta no frame

O paper de visão captura o frame buffer e treina DNN para achar overlay ilícito, com
confidence analysis e robustez adversarial (IBP). No nosso caso: ReplayKit já grava;
amostrar 1 frame a cada N segundos e rodar detector leve no servidor fecha ESP/aimbot
desenhado por cima — inclusive o que não toca o arquivo.

### 1.4 Consenso reduz falso positivo

Synopticon: cliente sinaliza, servidor agrega votos. Tradução: quando dois árbitros
marcam a mesma partida como suspeita, o peso sobe; quando um jogador recorre e ganha,
o probe cai para sombra (já implementamos auto-sombra). Falta o voto explícito do
árbitro e o consenso entre partidas do mesmo jogador.

### 1.5 Dataset próprio é ativo

Os papers só existem porque há dataset rotulado. Nosso T9B (30 partidas limpas) é o
começo; precisamos de partidas rotuladas como "limpo" e "banido confirmado" para medir
FPR real e calibrar — sem isso, peso é opinião.

## 2. O que já cobrimos e o que a literatura sugere acrescentar

| prática | nós | falta |
|---|---|---|
| integridade de app/binário | cdhash, faixas, Unity, Data/ | — |
| integridade de device | jailbreak, VM, devmode, RWX, container | atestação real (App Attest pago) |
| integridade de conta | grafo de device, concorrência, reincidência | consenso entre partidas (histórico) |
| anti-replay | nonce, preflight, desafio de offset | hash do pedido no veredito (padrão Play Integrity) |
| comportamento | nada | telemetria + LSTM (gated) |
| overlay/ESP | print do lobby com OCR | frames da partida + detector |
| falso positivo | sombra, coorte, auto-sombra | painel de FPR por probe (já existe endpoint) |

## 3. Próximos patches sugeridos (sem VPS)

- **v6.24 — veredito em três baldes + hash do pedido.** `app`, `device`, `account`
  com estado e confidence próprios; `request_hash` no corpo assinado; painel mostra os
  três. Barato e melhora auditoria/apelação.
- **v6.25 — consenso do árbitro.** voto explícito no painel (suspeito/limpo), agregação
  por jogador e por probe; alimenta auto-sombra e fila manual.
- **v6.26 — frames da partida.** amostragem de 1 frame/N s do ReplayKit, hash e
  upload; servidor guarda no caso de prova. Detector de overlay vem depois, com
  dataset rotulado.

Telemetria de gameplay continua fora por decisão sua; quando quiser, o alvo é o desenho
do YAACS (FPR < 1%).
