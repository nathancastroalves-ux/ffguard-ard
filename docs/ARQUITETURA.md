# Arquitetura — Moon Guard

Três planos, uma fonte de verdade.

```
 iPhone do jogador                      VPS do cliente (Debian 12)
 ┌──────────────────────────┐          ┌───────────────────────────────────────────┐
 │ Safari → .mobileconfig   │          │ strongSwan (IKEv2, PSK única/jogador)      │
 │  ├ WebClip "Moon Guard"    │  IKEv2   │   └ VIP fixo 10.66.x.y por jogador         │
 │  ├ IKEv2 OnDemand+All    │─────────▶│ xfrm0 (if_id 2) ── tcpdump ── Zeek + JA4   │
 │  └ DNS over TLS          │          │ nftables (counter por VIP)                 │
 │                          │          │ unbound (DoT 853) ← Caddy (Let's Encrypt)   │
 │ PWA (home screen)        │  HTTPS   │ FastAPI :8088                              │
 │  └ heartbeat/print/fila  │─────────▶│   ├ scoring (noisy-OR, 2 métodos)          │
 │                          │          │   ├ SQLite WAL                             │
 │ App Swift (tier alto)    │  HTTPS   │   ├ webhook Discord + W.O.                 │
 │  └ camadas A, B, C       │─────────▶│   └ painel admin                           │
 └──────────────────────────┘          └───────────────────────────────────────────┘
```

## Por que a rede fica no servidor

Hookar o iPhone não alcança o que roda fora dele. `fork()`, `SecStaticCode`, dyld e
`LSApplicationWorkspace` vivem no userspace e podem ser interceptados por tweak de
jailbreak. JA4, destino do socket, SNI e contagem de bytes vivem no VPS — para falsear
isso o cheat precisa comprometer o servidor, o que já é outra classe de ataque.

## Decisão de túnel (conflito resolvido)

O edital pedia `com.apple.vpn.managed` IKEv2 **e** WireGuard (`wg0`). São túneis
mutuamente exclusivos e nenhum perfil iOS instala WireGuard nativo sem app. Resolução:

- **Caminho primário (todos os tiers):** IKEv2/strongSwan. É nativo, aceita
  `OnDemandEnabled` incondicional, `IncludeAllNetworks` (kill switch) e PSK única por
  jogador — tudo dentro do mesmo `.mobileconfig`, sem app.
- **Caminho alternativo (tier alto, app Swift instalado):** WireGuard opcional, arquivo
  `vps/wg0.conf.example`. O app fala com o servidor por HTTPS; o túnel continua sendo o
  IKEv2 do perfil, então a Camada D é idêntica.

Um jogador nunca tem os dois túneis ao mesmo tempo.

## Fluxo de uma partida

1. PWA (ou app) faz `POST /api/heartbeat` a cada 10 s.
2. Servidor vê o IP de origem. Dentro de `10.66.0.0/16` ⇒ `tunel=1`.
3. `POST /api/match/start` exige heartbeat com túnel nos últimos 45 s e devolve
   `nonce` + 12 ranges do manifesto da OB em vigor.
4. Cliente mede (camadas A/B/C), lê os ranges do binário e assina o corpo com chave
   P-256 do Secure Enclave.
5. `POST /api/verdict`: servidor confere assinatura, nonce, hash de arquivo, ranges,
   versão, binding e attestation; roda o motor de pontuação; decide.
6. `banido` ⇒ Discord + W.O. na hora. `em_checagem` ⇒ partida segue, árbitro decide,
   e eventos de rede do Zeek podem escalar para ban automático até o fim.
7. `POST /api/appeal` abre contestação; carteira travada até o desfecho.

## Dados que o cliente nunca decide

O cliente só devolve medições assinadas. `confidence`, `decisao`, W.O. e o texto do
embed nascem no servidor. Um cliente modificado pode mentir nas medições — por isso o
servidor recalcula tudo que dá (hash de arquivo, ranges, versão, IP, JA4) e trata
medição ausente como `indeterminado`, nunca como limpo.
