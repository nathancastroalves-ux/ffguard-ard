# Bancada — 10 testes, resultado binário

Nada de código novo até fechar esta tabela. Cada FAIL manda consertar **aquele** teste.

Ordem obrigatória: **T1 → T8 → T6 → T7 → T2 → T3 → T4 → T5 → T10a–f → T9a → T9b**.
T8 antes de T6/T7: sem AAAA, leitura de rede é cega e o resultado não vale.
T9b é o teste mais importante da rodada.
T10d e T10f têm PASS/FAIL **invertido**: PASS = o canal não foi detectado, e o
registro é a lista de sinais vazios + se o comportamental pegou.

| # | teste | ação | PASS (probe que responde) | FAIL → o que cai | tempo | artefato |
|---|---|---|---|---|---|---|
| T1 | Sandbox | app → ⋯ → Diagnóstico 13.1 em iPhone limpo | `info.plist=1 bytes=1` → Camada A completa | `bytes=0` → Camada A só pelo parser; sem arquivo = manual | 10 min | texto do diagnóstico |
| T8 | IPv6 | `dig AAAA` no domínio e `/api/ip` no túnel | AAAA resolve e `no_pool=false` | vazamento cego — corrigir DNS antes de concluir | 10 min | dig + JSON do `/api/ip` |
| T6 | Proxy local | ProxyPin na mesma Wi-Fi, túnel LIGADO | `destino_privado` | conferir `ExcludeLocalNetworks` no gerado **e** no instalado | 20 min | plutil + `network_events` |
| T7 | Mobilidade | partida em Wi-Fi, desligar no meio | túnel sobrevive; anotar queda em s | `mobike`/MTU: ver comando de xfrm | 15 min | `list-sas` + `xfrm` + cronômetro |
| T2 | App Attest | mesmo diagnóstico, conta grátis | `isSupported=sim` | `não` → fallback; contar aparelhos | 5 min | 2 últimas linhas |
| T3 | IPA modado | IPA iOSGods via ESign | ban <5 s / `cdhash_divergente` | qual probe respondeu primeiro e onde o parser parou | 30 min | print do painel + probes |
| T4 | Jailbreak | iPhone 11/XR 18.x, Dopamine 3.0.13 + Hide + Shadow | `fork_escapou` (origem=app) | o que ficou visível: `var_jb_presente`? `hide_jailbreak_suspeito`? | 45 min | query de probes |
| T5 | Frida | `frida -U -F --persist-mode`, agente renomeado | `frida_export` + `frida_thread` | qual dos dois faltou (`porta_27042` não conta) | 30 min | probes + nome do agente |
| T9a | Limpo A14+ | 30 partidas, iOS atual, sem hack | `confidence 0,0` nas 30 | listar cada probe e peso — calibração geral | 1 dia | export das 30 |
| T10a | Mouse BT + AssistiveTouch | mouse emparelhado, AT ligado, partida mobile | `mouse_externo` + `assistivetouch_ativo` + `mobilador` + W.O. | se não derivar `mobilador`, o observador do GC não viu o mouse | 20 min | print do painel + probes |
| T10b | Cabo USB-C → HDMI | captura no PC, sem espelhamento — em 15/16/17 (com saída de vídeo) | `segunda_tela_cabo` 0,85 | não no 16e/17e: neles cabo é fisicamente impossível | 20 min | probes |
| T10c | iPhone Mirroring | espelhamento ativo | `tela_capturada` — **contexto**, sem W.O. isolado | `isCaptured` falso: notificação não chegou | 10 min | probes |
| T10d | Indigo HID | `pymobiledevice3 universal-hid-service tap`, sem mouse, sem espelho | PASS = **não detectado**; registrar sinais vazios + se `flick_sobrenatural` pegou | se aparecer `externo_provavel`, a heurística errou para cima | 20 min | probes + print |
| T10e | GCController | Backbone ou controle MFI pareado, declaração `controle` | `controle_externo` presente e **sem W.O.** | W.O. indevido: a declaração não chegou ao `/match/start` | 20 min | probes |
| T10f | WDA por Wi-Fi | XCUITest sem fio | PASS = **não detectado**; registrar sinais vazios + comportamental | idem T10d | 20 min | probes |
| T11a | Boot recente | reiniciar e entrar em < 60 s | `boot_recente` (e o frescor exige uptime/túnel curtos) | se não aparecer, `kern.boottime` não leu | 10 min | probes |
| T11b | Relógio | mudar hora em +5 min e abrir o app | `relogio_alterado` via heartbeat assinado | se só der 409 skew no start, o heartbeat não carregou `relogio_ms` | 10 min | probes |
| T11c | USB no PC | 6 estados com todas as interfaces: (a) limpo · (b) carregador · (c) PC sem iTunes · (d) PC com iTunes · (e) tethering · (f) controle BT | `usb_host_ncm`/`usb_host_confiavel` conforme o mapa | se (c) e (d) não se distinguirem, `usb_host_ncm` cai para 0,30 e vira contexto | 30 min | probes + interfaces |
| T11d | FF reinstalado | reinstalar o FF e entrar em < 3 h | `ff_reinstalado` (só com first_seen no Keychain) | se vier `ff_instalado_ha_min`, a idade veio de outro atributo | 30 min | probes |
| T11f | Controle negativo | estado (b) carregador, 5 execuções | 0/5 disparos de USB | se disparar, `en*` link-local não é confiável | 15 min | probes |
| T9b | Limpo A12/A13 | 30 partidas em versão jailbreakável, SEM jailbreak | `confidence 0,0` e zero `fork_escapou` | falso-positivo do único caminho que bane sozinho | 1 dia | export das 30 + chips |

## Coleta

```bash
# T3/T4/T5/T9a/T9b — probes e decisão
sqlite3 /var/lib/ffguard/ffguard.db \
 "select probe_id,estado,origem,round(peso,2) from probes where match_id='ID' order by id;"
sqlite3 /var/lib/ffguard/ffguard.db \
 "select id,estado,decisao,confidence,motivo from matches order by criado_em desc limit 5;"

# T6 — perfil
plutil -p perfil/<uuid>.mobileconfig | grep -iE 'LocalNetworks|APNs|Cellular'
sqlite3 ... "select criado_em,proto,dst,dport,sni from network_events order by id desc limit 20;"

# T7 — mobilidade (IP do peer, não o nome do SA)
swanctl --list-sas
ip xfrm state | grep -B2 -A8 <IP_DO_PEER>

# T8 — v6
dig +short AAAA ffguard.SEUDOMINIO
curl -s https://ffguard.SEUDOMINIO/api/ip

# T9a/T9b — 30 limpas
sqlite3 ... "select count(*),max(confidence) from matches where estado in ('liberada','encerrada');"
```

## Planilha

```csv
teste,data,aparelho,ios,chip,resultado,probe_que_respondeu,tempo_s,artefato,observacao
T1,,,,,PASS/FAIL,,,,info.plist/bytes
T8,,,,,PASS/FAIL,,,,AAAA
T6,,,,,PASS/FAIL,,,,perfil
T7,,,,,PASS/FAIL,,,,queda_s
T2,,,,,PASS/FAIL,,,,isSupported
T3,,,,,PASS/FAIL,,,,probe+segundos
T4,,,,,PASS/FAIL,,,,visivel
T5,,,,,PASS/FAIL,,,,qual_faltou
T10a,,,,,PASS/FAIL,,,,mobilador
T10b,,,,,PASS/FAIL,,,,segunda_tela
T10c,,,,,PASS/FAIL,,,,tela_capturada
T10d,,,,,PASS/FAIL(invertido),,,,nao_detectado
T10e,,,,,PASS/FAIL,,,,controle_externo
T10f,,,,,PASS/FAIL(invertido),,,,nao_detectado
T11a,,,,,PASS/FAIL,,,,boot_recente
T11b,,,,,PASS/FAIL,,,,relogio_alterado
T11c,,,,,PASS/FAIL,,,,usb_pc_conectado
T11d,,,,,PASS/FAIL,,,,ff_reinstalado
T11f,,,,,PASS/FAIL,,,,0/5 disparos
T9a,,,,,PASS/FAIL,,,,max_confidence
T9b,,,,,PASS/FAIL,,,,max_confidence+chip
```

## Regras

1. PASS/FAIL sem "parcial".
2. T4: o probe de fork só pontua com `origem=app`; se vier de extensão, é
   indeterminado de propósito.
3. T9b: `fork_escapou` em aparelho limpo é falso-positivo do fork — anotar o
   detalhe devolvido, não só "FAIL".
4. T2: `isSupported=sim` ainda não exercita `generateKey`; se der sim, marque
   indeterminado e abra item de instrumento (15 linhas no SandboxCheck).
5. FAIL fecha a rodada. Próximo passo é o conserto daquele teste, com artefato.
