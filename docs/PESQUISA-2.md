# Pesquisa 2 — como os melhores anti-cheat realmente funcionam

Fontes lidas em 13/12/2026 (fetch direto; o buscador estava sem endpoint):

- Riot Vanguard — https://www.riotgames.com/en/DevRel/vanguard
- BattlEye — https://www.battleye.com/
- Tencent ACE — https://www.tencentcloud.com/products/ace
- Apple DeviceCheck / App Attest —
  https://developer.apple.com/documentation/devicecheck/validating-apps-that-connect-to-your-server
- Project Zero (estado 2026) — https://projectzero.google/
- kfd — https://github.com/felix-pb/kfd
- TrollStore — https://github.com/opa334/TrollStore
- TrollFools — https://github.com/Lessica/TrollFools
- Dopamine — https://ellekit.space/dopamine/
- palera1n — https://github.com/palera1n/palera1n
- pymobiledevice3 — https://github.com/doronz88/pymobiledevice3

## 1. O que os grandes fazem que nós ainda não fazemos

| prática | quem faz | tradução para o nosso caso |
|---|---|---|
| varredura dinâmica controlada pelo backend | BattlEye ("entirely dynamic on-the-fly scanning… controlled and altered by the backend") | servidor manda o plano de amostragem por partida: quais offsets, quando, quantas vezes — não o cliente |
| módulos de detecção por comportamento + assinatura | BattlEye, ACE | catálogo de heurísticas versionado no servidor, não só pesos |
| anti-debug e anti-tamper de código | ACE | csops/P_TRACED por heartbeat + hash do __TEXT em memória (camada 1) |
| anti-VM/emulador | ACE | ampliar `emulador` para Corellium/Mac virtualizado e "app iOS em Mac Apple Silicon" |
| detecção de speed changer | ACE | duração de partida × relógio do servidor × timestamps do replay |
| proteção de recursos (assets) | ACE | hash amostrado de `Data/` e bundles do Unity, não só do executável |
| atestação de app | Apple App Attest (DeviceCheck) | identidade criptográfica do app — só com conta paga; hoje temos Secure Enclave + cdhash |
| ban global/backend autoritativo | BattlEye | já é nosso desenho: servidor decide, cliente só mede |
| resposta rápida a 0-day | Riot/BattlEye | kill switch + sombra + canário por coorte (v6.17) |
| telemetria de gameplay | todos | precisão, HS%, reação, duração, padrão de W.O. — **não temos** |

## 2. O que o Project Zero 2026 muda

O blog de 2026 mostra descoberta de vulnerabilidade acelerada por LLM (BigSleep ×
Fuzzilli) e política de divulgação mais curta. Consequência prática: o intervalo entre
"exploit público" e "aparelho comprometido" encurta. Um anti-cheat móvel precisa de:

1. mitigação no servidor em horas (kill switch/sombra já temos);
2. detecção que não dependa de assinatura de exploit (comportamento + integridade);
3. telemetria para achar o próximo vetor sem novo binário.

## 3. Novas ideias concretas para o Moon Guard

1. **Plano de amostragem do servidor (BattlEye-style).** Hoje o start manda 53 faixas
   fixas. Passar a mandar um plano por partida: 24 faixas aleatórias + cadência de
   desafio no heartbeat (a cada N batimentos) e offsets sorteados. Custo: baixo.
2. **Canário por coorte.** Peso novo vale para 5% das partidas por 48 h; mede FP real
   antes de valer para todos.
3. **Métrica por probe.** Contar bans por probe, reversões de apelação e tempo até
   reversão. Probe com reversão > 5% cai para sombra automaticamente (regra escrita).
4. **Integridade de recursos do Unity.** Amostrar 20 faixas de `Data/` e dos assets;
   mod menu de textura/ESP costuma alterar arquivo, não só código.
5. **Duração × relógio.** Comparar `match/start` e `match/end` com timestamps do
   replay; divergência > 3% é speed changer (ACE detecta exatamente isso).
6. **P_TRACED no heartbeat.** Anti-debug contínuo, não só no preflight.
7. **Anti-VM ampliado.** `emulador` cobre Corellium, iOS virtualizado em Mac e
   "iPhone cloud" — três assinaturas diferentes.
8. **Modo Developer detectado por comportamento.** pymobiledevice3 usa serviços de
   desenvolvedor; se o aparelho responde a DDI/services, guard registra
   `devmode_ativo` (campo informativo, não punitivo).
9. **Telemetria de gameplay.** O único sinal restante contra kfd/memória e hardware
   externo: precisão, HS%, tempo de reação, dispersão de mira, taxa de W.O. repetido,
   oponente repetido, IP compartilhado.
10. **Atestação real.** App Attest quando houver conta paga; até lá, Secure Enclave +
    cdhash + desafio de offset é o que existe.
11. **Caso de prova com timeline visual.** Hoje o caso tem JSONL; falta um HTML
    autocontido com a linha do tempo e os top-3 probes para o árbitro.
12. **Resposta automática a panic.** Camada 2 que panicou fica desligada por device e
    por faixa de iOS, com registro em auditoria.

## 4. O que continua impossível (e por quê)

- ler memória do FF sem canal (sandbox) — camada 1 depende de entitlement/TrollStore/kfd;
- câmera apontada para a tela e segunda pessoa — só comportamento e gravação;
- HID que não passa pelo GameController — só correlação de input;
- atestação de hardware sem conta paga.

## 5. Próximos três patches sugeridos

- **v6.18** — plano de amostragem do servidor + desafio no heartbeat + P_TRACED
  contínuo + duração × relógio (itens 1, 5, 6).
- **v6.19** — canário por coorte + métrica por probe + auto-sombra por reversão
  (itens 2, 3), com painel de FP.
- **v6.20** — integridade de recursos do Unity + anti-VM ampliado + HTML do caso
  (itens 4, 7, 11).
