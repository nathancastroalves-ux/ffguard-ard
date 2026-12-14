# Moon Guard — anti-cheat iOS para org de apostado em Free Fire

Custo total: R$ 0. Tudo software livre, tier grátis e o VPS do cliente.
O Moon Guard **não bane do jogo** — bane da org, dispara webhook no Discord e marca W.O.
automático para o oponente.

## Como funciona em uma frase

O jogador instala um perfil no Safari (ícone na home + túnel IKEv2 obrigatório), joga,
e o servidor no VPS julga com base no que mediu dentro do aparelho (hash do binário,
jailbreak, ambiente) e no que viu fora dele (destino, SNI, JA4, portas).

## Instalação em 10 passos

### 1. VPS base
```bash
ssh root@SEU_VPS
apt update && apt -y upgrade
timedatectl set-timezone America/Sao_Paulo
```
O VPS precisa ficar na **mesma região do servidor de jogo** (Brasil → São Paulo).
Cada 20 ms de túnel aparecem no ping do jogador; o app mede o RTT e marca
`rtt_tunel_alto` acima de 250 ms. Zeek e forwarding disputam CPU: reserve um núcleo
para a captura e acompanhe `capture_loss`.

### 2. Provisionar
```bash
git clone https://SEU_GIT/ffguard.git /opt/ffguard
cd /opt/ffguard/vps
DOMINIO=ffguard.suaorg.com DNS_DOMINIO=dns.suaorg.com bash provision.sh
```
Instala strongSwan, nftables, unbound, Caddy, Zeek+JA4, Python 3.11 e as unidades
systemd. Abre 443/tcp, 500/udp, 4500/udp no firewall do provedor.

### 3. Servidor
```bash
cd /opt/ffguard/server
python3 -m venv .venv && .venv/bin/pip install -r requirements.txt
cp config.example.env /etc/ffguard.env   # edite token, admin, webhook padrão
# pesos reais fora do repo público (o template público fica em data/pesos.example.json)
python3 tools/exportar_pesos.py && mv /etc/ffguard/pesos.example.json /etc/ffguard/pesos.json 2>/dev/null || true
systemctl enable --now ffguard
curl -s localhost:8088/api/saude
```

### 4. DNS DoT + TLS
O `provision.sh` sobe `unbound` com DoT em `:853` e o Caddy em `:443`. O certificado
do Caddy é copiado para o unbound por timer (`ffguard-certs.timer`). O domínio precisa
de registro **AAAA** — sem IPv6 público o teste de vazamento do túnel fica cego.
Confirme:
```bash
kdig +tls @127.0.0.1 -p 853 freefiremobile.com   # DoT respondendo
dig +short AAAA ffguard.suaorg.com               # v6 do domínio
curl -s https://ffguard.suaorg.com/api/saude
```

### 5. Jogadores e chaves
```bash
cd /opt/ffguard/vps
python3 gen_players.py --jogadores jogadores.csv   # nome,id,discord_webhook
python3 gen_nft.py                                  # contadores por VIP
./reload.sh
```
Cada jogador ganha UUID, VIP fixo `10.66.x.y`, UID de Free Fire e PSK única. A PSK
não tem TTL no strongSwan: rotação é operacional — rode `gen_players.py` de novo e
`revogar.sh <player_id>` para cortar quem saiu.

RTT: agende `vps/medir_rtt.sh` a cada 5 min no cron do VPS. Ele mede o ping do
servidor até o VIP (o app não serve: o iOS suspende em background) e publica em
`/api/rtt`.

### 6. Perfis
```bash
cd /opt/ffguard/profile
python3 make_icon.py                                  # gera icon-180.png
python3 gen_profile.py --jogadores /opt/ffguard/vps/jogadores.csv \
        --url https://ffguard.suaorg.com \
        --vps SEU_IP --dns dns.suaorg.com \
        --saida /srv/ffguard/pwa/perfis
```
Cada `.mobileconfig` tem Web Clip + IKEv2 (PSK daquele jogador) + DoT e é servido em
`https://ffguard.suaorg.com/perfis/<uuid>.mobileconfig` com o content-type que o
Safari exige. O índice de instalação fica em `/perfis/index.html`.

### 7. PWA
```bash
cp -r /opt/ffguard/pwa/* /srv/ffguard/pwa/
curl -sI https://ffguard.suaorg.com/manifest.webmanifest
```
O jogador abre a URL no Safari → "Instalar app" → baixa o perfil → ícone na home.

### 8. App nativo (tier alto, opcional)
```bash
brew install xcodegen            # no Mac
cd ios && xcodegen generate && open GuardFF.xcodeproj
```
Assine com time pessoal (grátis), instale via SideStore. O túnel nunca depende dele.

Em aparelho com jailbreak, configure o **Choicy** para o app do anticheat com
"disable tweak injection". Sem isso, qualquer tweak injetado no nosso próprio dyld
falsifica todos os probes — e o app acusa `app_hookado` (0,80) justamente por isso.

### 9. Cron de hashes
Mantenha o repositório **público**: no GitHub, runner macOS é grátis e ilimitado em
repo público (em privado, macOS consome 10x dos 2.000 min). O `ci.yml` compila o app
no simulador e roda os testes a cada push.

No GitHub: configure os secrets `APPLE_ID`, `APPLE_PASSWORD`, `FFGUARD_TOKEN`,
`FFGUARD_URL` e habilite `.github/workflows/manifest.yml`. Roda a cada 30 min.
Alternativa local (recomendada por causa do 2FA): `cron/run.sh` no VPS com `crontab -e`.

### 10. Calibração
Jogue 30 partidas com aparelho limpo antes de abrir fila com dinheiro. Nenhuma deve
passar de `confidence 0,0`. Depois rode a matriz de `docs/TESTES.md`.

## Estrutura

```
ffguard/
├── profile/   gerador de .mobileconfig (Web Clip + IKEv2 + DoH), PSK por jogador
├── pwa/       site, manifest, service worker, ícone 180x180
├── ios/       app SwiftUI (camadas A, B, C) — projeto XcodeGen
├── server/    FastAPI, motor de pontuação, webhook, painel, schema SQL
├── vps/       strongSwan, nftables, unbound, Caddy, Zeek, systemd
├── cron/      extração de cdhash/__TEXT/ranges por OB (ipatool + Actions)
└── docs/      ARQUITETURA, DETECCAO, REGULAMENTO, TESTES, PENDENCIAS
```

## Endpoints

| método | rota | função |
|---|---|---|
| POST | `/api/registrar` | registra device + chave P-256 |
| POST | `/api/heartbeat` | presença e estado do túnel (por IP de origem) |
| POST | `/api/match/start` | nonce + ranges da OB em vigor |
| POST | `/api/verdict` | corpo assinado, pontua e decide |
| POST | `/api/print` | print do lobby |
| POST | `/api/appeal` | contestação |
| POST | `/api/manifest` | cron publica OB nova (token) |
| POST | `/api/net/event` | Zeek injeta evento de rede (token) |
| GET | `/api/ip` | IP e família que o servidor vê (teste de vazamento v6) |
| GET | `/api/evidencia/{id}?k=&e=` | pacote zip do ban, link HMAC com TTL de 7 dias |
| GET | `/admin` | painel do árbitro |

## Licenças (todas R$ 0)

strongSwan (GPLv2) · Zeek (BSD-3) · ja4 plugin (BSD-3) · unbound (BSD-3) ·
Caddy (Apache-2.0) · FastAPI (MIT) · Uvicorn (BSD-3) · cryptography (Apache-2.0/BSD) ·
SQLite (domínio público) · ipatool (MIT) · XcodeGen (MIT) · IOSSecuritySuite (MIT,
referência de base).

## Aviso operacional

O primeiro passo é o teste de sandbox de `docs/PENDENCIAS.md` §1, em device físico.
Se o iOS negar leitura do bundle de terceiro, a Camada A degrada e a defesa fica na
rede — está documentado, não escondido.
