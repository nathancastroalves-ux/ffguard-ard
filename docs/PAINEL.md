# Painel do árbitro (estética Moonward)

Rota: **`/admin/painel`** (HTTP Basic com `FFGUARD_ADMIN_USER` / `FFGUARD_ADMIN_PASS`).
`/admin` serve o mesmo arquivo. Design: fundo `#060709`, painéis `#0c0d10`, bordas
`#1c1e25`, acento ciano `#7fd4f5`, Archivo (marca) + JetBrains Mono (dados).

## Seções

| aba | o que mostra | API |
|---|---|---|
| Visão geral | partidas abertas, bans, taxa de reversão, probes em sombra, aberturas T12, bundles | `/admin/api/*` |
| Partidas | id, jogador, device, estado, decisão, confidence, criado | `/admin/api/partidas` |
| Admissão | partidas abertas com link para `/ref/painel/{id}` | `/admin/api/partidas` |
| Probes | peso, sombra, ativo, coorte, bans, reversões, taxa de FP | `/admin/api/probes` + `/admin/api/metricas` |
| T12 | aberturas enviadas pelo app | `/admin/api/t12` |
| Auditoria | usuário, ação, alvo, IP, hora | `/admin/api/auditoria` |
| Configuração | catálogo de bundles proibidos, adicionar/remover | `/admin/api/bundles` |

Atualiza sozinho a cada 15 s; botão **Atualizar** força. Se aparecer "falha de
conexão/autenticação", o navegador não mandou o Basic Auth (faça login de novo).

## Rodar local

```bash
cd server
FFGUARD_ADMIN_PASS=teste FFGUARD_DB=/tmp/ff.db uvicorn app:app --port 8088
# abra http://127.0.0.1:8088/admin/painel  (admin / teste)
```

Sem `FFGUARD_ADMIN_PASS`, o admin responde 503 (desativado) — é intencional.

## Consenso do árbitro (v6.25)

Na aba **Admissão**, cada partida aberta tem os botões **suspeito** e **limpo**. O
navegador pergunta o nome do árbitro; dois nomes distintos formam consenso.
Consenso suspeito injeta consenso_arbitro (0,60) na partida; consenso limpo não
desfaz ban (W.O. é final).
