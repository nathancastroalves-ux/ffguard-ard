# Regulamento — Apostado Free Fire (Moon Guard)

Vigência: a partir da instalação. Toda partida mediada aceita estas regras ao entrar
na fila.

## 1. Elegibilidade

1.1. iOS 18.0 ou superior, aparelho físico. Simulador, Mac (PlayCover/Catalyst) e
Android não entram na fila.

1.2. O app Moon Guard precisa estar instalado pelo perfil oficial da org, com o túnel
ativo. Sem túnel não há matchmaking — a partida não começa, não é W.O. e não gera
cobrança.

1.3. Um jogador, um aparelho por partida. Troca de aparelho no meio da partida exige
nova attestation e autorização do árbitro.

## 2. Obrigações do jogador

2.1. Manter o "modo guarda" ligado do início ao fim da partida.

2.2. Não usar jailbreak, Frida, injetor de tweak, proxy local (ProxyPin, Shadowrocket,
Quantumult, Surge, Loon), Mod Menu, IPA modificado, ESign, Gbox, Sideloadly. TrollStore
é vetor residual (não suporta iOS 18): continua proibido, mas não é o caminho de
detecção principal.

2.3. Enviar print do lobby quando solicitado. Print ausente em disputa = presunção
contrária a quem não enviou, com direito a contestação.

2.4. Não compartilhar a PSK do perfil. PSK é pessoal; tráfego de dois aparelhos com a
mesma identidade é tratado como uso compartilhado.

2.5. **Conta é pessoal.** Jogar com a conta de outra pessoa, ou deixar outra pessoa
jogar pela sua, é boosting: o UID do lobby precisa ser o UID cadastrado para o
jogador. Divergência confirmada tem o mesmo peso de trapaça (W.O. e sanção da
seção 4).

2.6. **Risco por chip.** Aparelhos A12/A13 (iPhone XS/XR/11/SE2) em iOS 16.6–18.7.1
ou 26.0–26.0.1 são jailbreakáveis hoje: quem joga nessa faixa aceita risco maior e
`fork_escapou` bane **sem segunda opinião** — `fork()` funcionando é fato de kernel,
não heurística. A12/A13 fora da faixa e A14+ em iOS 18.1+ seguem exigindo dois
métodos independentes.

## 3. Veredito

3.1. O servidor pontua, o árbitro decide. O jogador nunca decide nada.

3.2. `confidence ≥ 0,85` com pelo menos dois métodos independentes ⇒ **ban automático**
e W.O. para o oponente, com motivo publicado no Discord.

3.3. `0,50 ≤ confidence < 0,85` ⇒ partida **congelada**: segue jogando, mas o resultado
fica retido até o árbitro liberar. O prêmio não é pago antes da liberação.

3.4. `confidence < 0,50` ⇒ partida liberada e paga normalmente.

3.5. Medição impossível nunca vira "limpo". Vira `indeterminado` e vai para a fila
manual.

## 3-A. Modalidade e declaração (ajuda externa)

3-A.1. No ato da aposta o jogador declara a modalidade: **mobile**, **mobilador**
(periférico externo declarado) ou **PC-remoto** (captura com visão declarada).

3-A.2. Partida **mobile puro**: qualquer sinal de captura ou HID externo
(`externo_provavel`) fecha **W.O. declarado** para o oponente. Mobilador e aimbot por
captura são banidos.

3-A.3. Partida **aberto**: `externo_provavel` só registra; vale a declaração. Mobilador
é permitido; aimbot por captura com visão é permitido apenas se declarado.

3-A.4. Declarou mobile e o servidor viu `mobilador` ou `aimbot_por_cabo` →
`declaracao_falsa`, mesma sanção da seção 4.

3-A.5. Câmera física apontada para a tela não é detectável por software. A org apura
por comportamento e, quando houver, watermark forense no vídeo obrigatório.

3-A.6. AssistiveTouch legítimo (acessibilidade) não é trapaça por si: vira indício só
quando combinado com mouse externo ou com o cursor no print do lobby.

## 3-B. Fechamento por política (v6.4)

3-B.1. A declaração de modalidade é **obrigatória e assinada** no ato da aposta, com a
chave do aparelho: `mobile`, `mobilador`, `controle` ou `pc-remoto`.

3-B.2. **Tier mobile**: a declaração `mobile puro` é toque só. Mouse, teclado, segunda
tela ou **controle não declarado** fecham **W.O. declarado**. Quem declarou `controle`
joga normal — controle é comum (Backbone) e a declaração é o que separa.

3-B.2.a. Fechamento automático: partida sem reamostragem final fecha por 25 min de
duração ou 3 min sem heartbeat, com estado `sem_amostra_final`. Esse estado é
**manual**: não gera W.O. nem ban; o árbitro decide com a evidência disponível.

3-B.3. **Tier aberto**: permitido, mas só o declarado. Classe diferente da declaração
vira `declaracao_falsa`, com a sanção da seção 4.

3-B.4. Captura de tela e gravação da própria partida são permitidas e anunciadas — não
são trapaça. `tela_capturada` sozinha nunca fecha W.O.

3-B.5. Auditoria: **1 em cada 10 partidas de tier aberto** exige gravação de tela
inteira, enviada em até 2 h. Sem gravação no prazo, a partida é revisada; reincidência
gera W.O. retroativo.

3-B.6. Câmera física apontada para a tela, HID Indigo e WDA por Wi-Fi não geram sinal
de software. Nesses casos a apuração é por comportamento e pela gravação da 3-B.5.

3-B.7. **Higiene do aparelho.** Aparelho recém-ligado não pune sozinho: o jogador
precisa entrar com o aparelho ligado há **≥ 10 min** ou com o túnel estável há
**≥ 5 min**. Relógio alterado em mais de **60 s**, jogo recém-reinstalado ou guard
recém-instalado levam a partida para a fila manual; só viram W.O. quando há periférico
fora da lista permitida do tier.

3-B.8. **Replay.** O fim de partida deve trazer identificador de replay. Sem replay, a
partida é registrada como `replay_ausente` e revisada; replay repetido entre partidas é
`replay_repetido`.

3-B.9. **Assinatura do app (perfil grátis).** O guard instalado por conta gratuita tem
assinatura de **7 dias**, com até 3 apps simultâneos e 10 App IDs por janela. Renove
**sempre fora de janela de partida**: se a assinatura expirar durante o jogo, a partida
é registrada como `sem_amostra_final` e vai para o árbitro, sem W.O. automático. Conta
paga é upgrade opcional do jogador, não requisito.

3-B.10. **Leitura de memória.** Depende do canal disponível no aparelho. Onde o canal
existe — entitlements de plataforma, TrollStore, kfd ou camada opt-in — o guard relê o
`__TEXT` do jogo em memória e compara com o disco; divergência é `memoria_patchada`
(0,95, ban solo). Onde o canal não existe, valem gravação obrigatória, revisão de replay
e anomalia estatística no servidor. Nenhuma camada bloqueia admissão: falhou, segue.

## 4. Sanções

| ocorrência | sanção |
|---|---|
| 1ª | derrota por W.O., devolução do valor apostado ao oponente, 7 dias fora da fila |
| 2ª | W.O., devolução, 30 dias fora |
| 3ª | banimento permanente da org, sem devolução |

Reincidência é contada por jogador, não por aparelho. Aparelho novo não zera histórico.

## 5. Contestação

5.1. Janela de **48 h** a partir da publicação do veredito.

5.2. A contestação abre com `POST /api/appeal`, com o hash do relatório assinado que o
app exibe na tela "Relatório". Sem o hash a contestação não é aceita.

5.3. A carteira do jogador fica travada durante a janela. Após o desfecho, libera ou
executa a sanção.

5.4. A decisão do árbitro é final na org. O relatório técnico completo (probes,
hashes, eventos de rede, assinaturas) é entregue ao jogador que contestar.

## 6. W.O.

6.1. W.O. é automático e imediato no ban. O oponente recebe o valor do prêmio e o
registro fica em `matches.estado = 'encerrada'`, `wo = 1`.

6.2. Queda de túnel por mais de 60 s durante a partida congela a partida e marca
`tunel_caido_em_partida`; se o jogador não restabelecer em 5 min, W.O..

6.3. W.O. por falha técnica comprovada do servidor é revertido e a partida é reaberta.

## 7. Privacidade

7.1. O Moon Guard coleta: identificador do aparelho, hash do binário do Free Fire,
versão do iOS, modelo, lista de bundle IDs instalados, estado do túnel e metadados de
rede (destino, SNI, JA4, portas, bytes). Não coleta conteúdo de conversa, fotos nem
teclado.

7.2. Retenção: 90 dias para relatórios de partida; 12 meses para bans.

7.3. Print de lobby é armazenado no servidor da org e usado apenas em disputa.

## 8. Limites técnicos declarados

8.1. Aimbot por câmera externa + HID não é detectável por software. A org mitiga com
gravação obrigatória e estatística de aquisição de alvo, e reserva-se o direito de
julgar por vídeo.

8.2. Cloud phone Android disfarçado é recusado pela exigência de iOS + binding de
aparelho.

8.3. O Moon Guard não bane da conta do jogo. Ele bane da org.

3-B.11. **Partida aberta pelo Moon Guard.** O jogador inicia a partida pelo guard; o
guard abre o Free Fire e permanece em segundo plano. Fechar o guard durante a partida
é **W.O. imediato** (`wo_guard_fechado`), sem segunda instância e sem reabertura. Em
iOS, o guard usa modo de áudio em segundo plano para continuar vivo; se o sistema
encerrar o app, o servidor aplica a mesma regra.
