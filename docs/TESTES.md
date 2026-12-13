# Testes — matriz de aceite

Legenda: **A** = automático no CI/host, **D** = precisa de device físico + Mac,
**V** = precisa de VPS.

## 0. Pré-condições

```
V  Debian 12, IP público, domínio apontado
V  root no VPS, portas 500/4500/udp e 443/tcp livres
D  Mac com Xcode 16, iPhone iOS 18+, cabo
D  iPhone limpo (sem jailbreak, sem perfil instalado antes)
```

## 1. Matriz

| # | Cenário | Entrada | Esperado | Tipo |
|---|---|---|---|---|
| 1 | Instalação virgem | Safari → site → "Instalar app" | ícone na home em < 60 s, abre em tela cheia, túnel sobe sozinho | D |
| 2 | Kill switch | desligar Wi-Fi, religar | túnel reconecta sem ação; `OnDemand` dispara | D |
| 3 | Sem túnel | remover perfil | `POST /api/match/start` recusa com `sem_tunel` | V |
| 4 | IPA modado (ESign) | instalar FF modado, entrar na fila | `banido` em < 5 s, motivo `cdhash_divergente` + `hash_arquivo_divergente` | D |
| 5 | IPA com hash forjado | patch no binário preservando cdhash | `range_divergente` | D |
| 6 | Dopamine + Shadow | jailbreak, esconder `/var/jb` | `fork_escapou` | D |
| 7 | Frida anexado | `frida -U -f com.dts.freefireth` (e `--persist-mode`) | `frida_export` (2 de 3 símbolos) + `frida_thread` | D |
| 8 | ProxyPin ligado | proxy local ativo, jogo em rede | `destino_privado` | D |
| 9 | Aparelho limpo, 30 partidas | jogar 30x | `confidence = 0` em todas, zero W.O. | D |
| 10 | Jailbreak + proxy | os dois | ban imediato, ≥ 3 métodos | D |
| 11 | OB nova | manifest anterior | `em_checagem`, nunca ban | V |
| 12 | Túnel cai no meio | `ifdown` | `tunel_caido_em_partida` após 60 s | V |
| 13 | Replay de veredito | reenviar corpo assinado | `409 nonce_usado` | A |
| 14 | Forjar assinatura | trocar `body_b64` | `401 assinatura` | A |
| 15 | Webhook | ban | embed no Discord em < 3 s com hash do relatório | A |
| 16 | W.O. | ban | `matches.wo = 1`, estado `encerrada` | A |
| 17 | Contestação | `POST /api/appeal` | 201, carteira travada | A |
| 18 | Zeek/JA4 | `curl` dentro do túnel | evento em `network_events` com JA4 | V |
| 19 | nftables counter | tráfego do VIP | contador sobe por jogador | V |
| 20 | DoH | `dig @127.0.0.1` no VPS | resolve via unbound | V |
| 21 | UUID do Mach-O | IPA thinned de outro modelo | `uuid_divergente` | D |
| 22 | Binário decriptado | IPA crackeado (cryptid 0) | `cryptid_divergente` | D |
| 23 | Frida `--persist-mode` | sem porta aberta | `frida_export` + `frida_thread` | D |
| 24 | Pacote de evidência | ban | zip com probes, ranges, rede, capturas e link HMAC | A |
| 25 | Revogação | `vps/revogar.sh <id>` | PSK removida, sessão caída, device sem chave | V |
| 26 | IPv6 barrado | `curl -6 https://ffguard/api/ip` dentro do túnel | `familia=v6` e `no_pool=false`; se `true`, vazou | D |
| 27 | Jogo fora do túnel | FF no 4G, app no Wi-Fi | `fluxo_ff_ausente` após 120 s | D |
| 28 | QUIC | navegador com QUIC dentro do túnel | `quic_sem_classificacao`, nunca ban sozinho | V |
| 29 | Idempotência | reenviar o mesmo veredito | 200 com a mesma decisão; corpo diferente → 409 | A |
| 30 | Rate limit | 130 requisições em 60 s | `429` a partir da 121ª | A |
| 31 | AAAA público | `dig AAAA ffguard.SEU.com` | resposta v6; `/api/ip` mostra `familia` coerente | V |
| 32 | Proxy na mesma Wi-Fi | ProxyPin local, túnel ligado | `destino_privado` (exige `ExcludeLocalNetworks: 0`) | D |
| 33 | Mesmo perfil em 2 iPhones | instalar o mesmo `.mobileconfig` | `uniqueids=yes` derruba a 1ª sessão + `perfil_compartilhado` | D |
| 34 | OB nova | instalar build acima do manifesto | `versao_nova`, fila manual, nunca ban | D |
| 35 | Gate do Zeek | `systemctl stop zeek-ffguard` | `/match/start` responde 503 em até 60 s | V |
| 36 | Baseline de UUID | `/api/baseline/imagens` com token | sem baseline → `imagem_uuid_indisponivel` (manual) | A |
| 37 | Mobilidade Wi-Fi → 4G | desligar Wi-Fi no meio da partida | túnel sobrevive (MOBIKE), partida continua | D |
| 38 | `versao_antiga` | instalar build anterior ao manifesto | `versao_antiga` em graça por 72 h, manual; sem ban | D |
| 39 | RTT do túnel | heartbeat com `rtt_ms` acima de 250 | `rtt_tunel_alto`, nunca ban sozinho | A |
| 40 | Print forjado | enviar imagem antiga / largura 800 | OCR ignorado, `ocr` vazio na resposta | A |
| 41 | Sem app na fila | heartbeat sem assinatura e depois `/match/start` | 409 `sem_app` / `heartbeat_recente` | A |
| 42 | UID divergente | print de lobby com UID de outra conta | `uid_divergente` (0,80) | D |
| 43 | Portal cativo | Wi-Fi de hotel com portal | `portal_cativo`, sem ban; app orienta 4G | D |
| 44 | RTT no servidor | `vps/medir_rtt.sh` com RTT > 250 ms | `rtt_tunel_alto`, nunca ban sozinho | V |
| 45 | Versão antiga fora da graça | manifesto com 80 h e build anterior | `versao_antiga` suspeito, banível com 2º método | D |
| 46 | A12/A13 + Hide Jailbreak | Dopamine 3.0, Shadow escondendo `/var/jb` | `fork_escapou` bane sozinho | D |
| 47 | A14+ com fork anômalo | simulação em A15 | exige segundo método, não bane isolado | D |
| 48 | Panic no iOS 26 | Dopamine < 3.0.10 | panic não vira probe de cheat | D |

## 2. Scripts automatizados (A)

```bash
# motor de pontuação e regras de rede — sem rede, sem VPS
python3 server/tests/test_motor.py

# API ponta a ponta com device sintético (P-256 local, banco temporário)
python3 server/tests/test_api.py
```

`test_motor.py` cobre limiar, independência de método e as regras de rede.
`test_api.py` cobre registro, túnel por IP, manifesto, veredito limpo, replay de nonce,
binário modado com W.O., assinatura forjada, contestação e escalada por rede.

## 3. Teste do bloco 13.1 (o primeiro a rodar, obrigatório)

Ver `docs/PENDENCIAS.md` → seção "Validação de sandbox". Roda em device antes de
qualquer outra coisa. Se falhar, a Camada A já está no modo B (leitura direta de
arquivo), que é o que o código entrega por padrão.

## 4. Critério de saída

Todos os 20 passam, R$ 0 gasto, e 30 partidas limpas sem falso-positivo. Só então a
org abre fila com dinheiro real.
