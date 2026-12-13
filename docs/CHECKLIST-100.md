# Checklist para 100%

100% = os 8 critérios de aceite do edital passando, cada um com evidência registrada.
Código entregue: 71 arquivos. O que falta é bancada, não arquitetura.

## O que só dj pode fornecer

| item | por quê | sem isso |
|---|---|---|
| Mac com Xcode 16 | compilar, assinar e instalar o app | app Swift não existe em binário; perfis e PWA continuam funcionando |
| iPhone iOS 18+ | critérios 1, 2, 4, 6 | nada de banimento por device é provado |
| iPhone A12/A13 (XS/XR/11/SE2) | critério 3 (`fork_escapou`) | Dopamine 3.0 cobre A12/A13 em iOS 16.6–18.7.1 e 26.0–26.0.1; A14+ só até 17.3.1 — o probe se prova no chip onde o jailbreak existe |
| Domínio + DNS | TLS do Caddy, DoT, perfis | sem HTTPS válido o Safari não instala o perfil |
| Apple ID para `ipatool` | hash oficial da OB | **sem manifesto toda partida vira fila manual** |
| Webhooks do Discord | notificação de ban | ban acontece, aviso não sai |

## Fase 0 — decisões (2 h)

1. Definir `FFGUARD_POOL` (padrão `10.66.0.0/16`) e reservar `10.66.255.1` para DNS.
2. Criar os registros DNS: `A ffguard.SEUDOMINIO → IPv4` e
   **`AAAA ffguard.SEUDOMINIO → IPv6`** (sem AAAA o teste de vazamento v6 é cego),
   mais `A dns.SEUDOMINIO → IPv4`.
3. Criar um webhook Discord por jogador (ou um único global em `/etc/ffguard.env`).
4. Definir o árbitro: login do painel e janela de contestação (48 h no regulamento).
5. Lista de jogadores em `vps/jogadores.csv` (`nome,id,discord_webhook`, id = uuid4).

## Fase 1 — VPS (3 h)

```bash
bash /opt/ffguard/vps/provision.sh
bash /opt/ffguard/vps/gen_players.py --jogadores jogadores.csv
python3 /opt/ffguard/vps/gen_nft.py && bash /opt/ffguard/vps/reload.sh
```

Evidência a guardar:
- `curl -s https://ffguard.SEUDOMINIO/api/saude` → `{"ok":true,...}`
- `kdig +tls @127.0.0.1 -p 853 freefiremobile.com` → resposta
- `swanctl --list-sas` → vazio ainda (nenhum perfil instalado)
- `nft list counters inet ffguard_counters` → um contador por jogador

## Fase 2 — perfil + PWA (1 h)

```bash
python3 /opt/ffguard/profile/make_icon.py
python3 /opt/ffguard/profile/gen_profile.py \
  --jogadores /opt/ffguard/vps/jogadores.csv \
  --url https://ffguard.SEUDOMINIO --vps IP --dns dns.SEUDOMINIO \
  --saida /srv/ffguard/pwa/perfis
```

No iPhone limpo: Safari → `https://…/perfis/<uuid>.mobileconfig` → Ajustes → instalar
→ conferir ícone na home, "Todas as redes" ligado, VPN conectada sem tocar em nada.

**Teste de vazamento IPv6 (obrigatório):** dentro do túnel, abra
`https://ffguard.SEUDOMINIO/api/ip` e confira `familia` e `no_pool`. `familia=v4`
com `no_pool=false` é o esperado; `familia=v6` com `no_pool=true` significa que o v6
está fora do túnel e todas as regras de rede ficam cegas. No VPS:
`ip -6 addr show xfrm0` e `nft list table inet ffguard | grep -A3 forward`.

**Teste de mobilidade:** no meio de uma partida, desligue o Wi-Fi e deixe o 4G
assumir. O túnel precisa sobreviver (MOBIKE + DPD 20 s). Se cair, o MTU 1400 ou o
`mobike` não chegaram ao forte — confira com `ip xfrm state` e com o teste real, não
com `swanctl --list-sas` (ele não mostra nenhum dos dois).

**Portal cativo:** em Wi-Fi de hotel/aeroporto o DoT do perfil não passa e o app marca
`portal_cativo` (crítico, sem ban). Instrução ao jogador: autenticar o portal no Safari
ou jogar no 4G. O gate de Zeek e o matchmaking continuam fechados até a API responder.

## Fase 3 — app iOS (4 h)

```bash
cd ios && xcodegen generate && open GuardFF.xcodeproj
```

Risco real: o Swift nunca foi compilado (host Windows). Pontos mais prováveis de
ajuste, em ordem: constantes `SecCSFlags`, ponte `NSObject.perform` do
`LSApplicationWorkspace`, e o `Task.detached` devolvendo tipos não-`Sendable`
(hoje é warning em Swift 5.9; vira erro se mudar para Swift 6).

Assinar com time pessoal e instalar via SideStore. Aviso: validade de 7 dias; o
túnel e a PWA não dependem do app.

## Fase 4 — 13.1 no aparelho (30 min) — **gate**

App → menu `⋯` → **Diagnóstico 13.1** → copiar o texto.

- `VEREDITO: CAMINHO B CONFIRMADO` → Camada A completa, segue.
- `VEREDITO: CAMINHO B DEGRADADO` → Camada A vira indeterminada; decidir entre
  operar só com rede (D + E) ou partir para perfil de desenvolvimento.

## Fase 5 — manifesto da OB (2 h) — **gate**

Sem `manifesto_completo: true`, toda partida cai em `em_checagem`. Antes de abrir a
fila, gere também a **baseline de UUIDs** com um aparelho limpo (build com
`FFGuardBaselineToken` no Info.plist): sem ela o probe `imagem_uuid_indisponivel`
manda todas as partidas para a mão do árbitro.

```bash
export FF_VERSAO=OB55 FFGUARD_URL=https://ffguard.SEUDOMINIO FFGUARD_TOKEN=...
bash /opt/ffguard/cron/run.sh
curl -s https://ffguard.SEUDOMINIO/api/saude | jq .manifesto_completo   # true
```

O 2FA da Apple é o gargalo: `ipatool` no CI perde a sessão; no VPS ela persiste.

## Fase 6 — os quatro banimentos (4 h)

| teste | fixture | evidência |
|---|---|---|
| IPA modado | Free Fire de ESign/Gbox/Sideloadly | `banido`, `cdhash_divergente`, < 5 s, embed no Discord |
| jailbreak | iPhone A12/A13 + Dopamine 3.0 + Shadow (Hide Jailbreak ligado) | `fork_escapou` + `hide_jailbreak_suspeito`; bane sozinho nesse chip |
| Frida | `frida -U -f com.dts.freefireth` | `porta_27042` + `dylib_injetada` |
| proxy | ProxyPin ativo, jogo em rede | `destino_privado` |

Cada um: print do painel mostrando probes + linha em `probes` no SQLite.

## Fase 7 — JA4 e SNI (2 h + 50 conexões)

1. `zkg install zeek-ja4` e carregar `vps/zeek/ja4.zeek`.
2. Jogar 50 conexões em sessões liberadas → `ja4_baseline` chega a 50.
3. Revisar `conn.log` real e completar `sni_sufixos` em `server/data/rede.json`.

## Fase 8 — calibração (7 dias de uso)

30 partidas com aparelho limpo: `SELECT MAX(confidence) FROM matches` deve ser `0.0`.
Se algum probe fraco disparar, ajustar peso em `server/scoring.py` e registrar em
`docs/DETECCAO.md`. Sem essa fase não se abre fila com dinheiro.

## Fase 9 — operação (1 dia)

Publicar `docs/REGULAMENTO.md`, treinar o árbitro no painel, definir quem responde
contestação, e rodar um W.O. de teste com valor simbólico.

## Riscos e mitigação

| risco | prob. | impacto | mitigação |
|---|---|---|---|
| erros de compilação no Xcode | alta | 2–6 h de ajuste | já isolado por arquivo; nada exótico |
| perfil não supervisionado recusar Web Clip/VPN | média | perfil via Apple Configurator | grátis, exige Mac |
| sandbox negar bundle de terceiro | média | Camada A degradada | Fase 4 decide antes de investir |
| `ipatool` e 2FA no CI | alta | manifesto velho | `cron/run.sh` no VPS |
| PSK não casar no IKEv2 | média | túnel não sobe | PSK ASCII de 32 chars nos dois lados, já assim |
| SideStore expira em 7 dias | certa | app sai do ar semanalmente | túnel/PWA seguem; reagendar reinstalação |
| falso-positivo em OB nova | média | jogador em fila manual | manifesto por versão + histórico; nunca bane sem 2 métodos |

## Critério de encerramento

Os 8 critérios com evidência anexada, `confidence` máxima 0,0 nas 30 partidas limpas,
e custo conferido em R$ 0. Só então o produto está 100%.
