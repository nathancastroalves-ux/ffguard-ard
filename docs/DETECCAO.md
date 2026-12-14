# Detecção — probe → método → peso → falso-positivo

`peso` é a probabilidade de o probe, sozinho, indicar trapaça. O motor combina por
noisy-OR: `confidence = 1 − Π(1 − wᵢ)`. Ban exige **≥ 0,85** e **≥ 2 métodos
independentes**. Abaixo disso: fila manual (≥ 0,50) ou liberado.

**Os números vivem fora do repositório público**: `scoring.py` carrega
`FFGUARD_PESOS` → `server/data/pesos.json` → `server/data/pesos.example.json`. O repo
pode ser público (CI grátis) sem entregar a calibração real. A tabela abaixo é o
template documentado.

"Método" é a técnica de medição, não a camada. `cdhash`, `hash_arquivo` e `range` são
três métodos distintos dentro da Camada A — um IPA modado dispara os três.

| probe_id | camada | método | peso | falso-positivo conhecido |
|---|---|---|---|---|
| `team_divergente` | A | cdhash | 1,00 | nulo — team Garena é fixo |
| `cdhash_divergente` | A | cdhash | 1,00 | nulo em OB coberta pelo manifesto |
| `hash_arquivo_divergente` | A | arquivo | 1,00 | OB nova antes do cron |
| `tamanho_divergente` | A | arquivo | 0,90 | idem |
| `range_divergente` | A | range | 1,00 | idem |
| `range_curto` | A | range | 0,90 | idem (arquivo menor que o oficial) |
| `sc_info_ausente` | A | bundle | 1,00 | instalação fora da App Store |
| `bundle_ausente` | A | bundle | 0,60 | app não instalado / sandbox negou |
| `guard_resignado` | A | assinatura | 1,00 | republicação do nosso app |
| `uuid_divergente` | A | macho_uuid | 0,95 | thinned IPA de outro modelo (raro) |
| `cryptid_divergente` | A | macho_cryptid | 0,90 | build sem FairPlay (raro) |
| `cryptid_unity_divergente` | A | macho_cryptid_unity | 0,90 | UnityFramework decriptado/re-assinado |
| `codedirectory_ausente` | A | assinatura | 0,80 | binário sem assinatura embutida |
| `versao_divergente` | A | versão | 0,60 | OB recém-lançada, cron ainda não rodou |
| `versao_antiga` | A | versao_rollout | 0,60 | rollout escalonado; 72 h de graça |
| `rtt_tunel_alto` | D | rtt_tunel | 0,20 | VPS longe ou rede móvel ruim |
| `fork_escapou` | B | kernel | 0,95 | jailbreak real; `fork` é fato de kernel. **Bane sozinho em risco alto** |
| `hide_jailbreak_suspeito` | B | kernel | 0,85 | `fork()` OK com `/var/jb` ausente/vazio — Hide Jailbreak |
| `app_hookado` | B | dyld_proprio | 0,80 | Choicy desativado no próprio anticheat |
| `var_jb_presente` | B | fs | 0,80 | diretório decoy vazio (não conta) |
| `dylib_injetada` | B | dyld | 1,00 | tweak de acessibilidade legítimo é raro |
| `debugger_ptraced` | B | sysctl | 1,00 | Xcode anexado (não é o caso do jogador) |
| `porta_27042` | B | socket | 0,35 | `--persist-mode` não abre porta; sozinha não bane |
| `frida_export` | B | frida_export | 0,95 | 2 de 3 símbolos do Gum exportados |
| `frida_thread` | B | frida_thread | 0,95 | threads `gum-js-loop` / `gmain` |
| `scheme_jb_2mais` | B | url | 0,30 | esquemas registrados por apps comuns |
| `prologo_divergente` | B | bytes | 0,30 | iOS novo sem baseline aprendida ainda |
| `texto_gravavel` | B | bytes_prot | 0,35 | hooker restaura RX depois de patchar |
| `texto_rwx` | B | regiões | 0,30 | JIT de WebView (não usado neste app) |
| `imagem_fora_sistema` | B | dyld | 0,25 | repack embute framework fora do bundle |
| `imagem_fora_cruzada` | B | dyld_cruzado | 0,85 | só dispara junto de `cryptid` ou `/var/jb` |
| `imagem_uuid_desconhecida` | B | dyld_uuid | 0,25 | iOS atualizado antes da baseline |
| `ambiente_emulador` | C | env | 0,90 | TestFlight em Mac (não é o caso) |
| `hw_incoerente` | C | hw | 0,50 | modelo novo fora da allowlist |
| `tela_capturada` | C | ui | 0,35 | AirPlay de espectador |
| `acessibilidade_ativa` | C | ui | 0,25 | usuário real com AssistiveTouch |
| `app_blocklist` | C | inventário | 0,45 | app de VPN/proxy legítimo instalado |
| `binding_ausente` | E | identidade | 0,50 | reinstalação do app |
| `assinatura_invalida` | E | assinatura | 1,00 | nulo |
| `attest_invalida` | E | attestation | 1,00 | ambiente sem entitlement Apple |
| `destino_privado` | D | socket | 1,00 | jogo real não fala com RFC1918 |
| `sni_fora_allowlist` | D | tls | 0,20 | CDN nova fora da lista de sufixos |
| `porta_fora_padrao` | D | socket | 0,30 | UDP 10000–13010 é a faixa do jogo |
| `alpn_divergente` | D | tls | 0,30 | negociação rara do edge |
| `ja4_divergente` | D | tls | 0,40 | baseline aprendida com amostra pequena |
| `rtt_fora_perfil` | D | rede | 0,15 | Wi-Fi ruim |
| `tunel_caido_em_partida` | D | liveness | 0,85 | queda real de operadora |
| `fluxo_ff_ausente` | D | liveness_ff | 0,80 | Zeek sem evento nenhum (vira indeterminado) |
| `saida_fora_do_tunel` | D | rota | 0,70 | perfil instalado pela metade / v6 vazando |
| `quic_sem_classificacao` | D | quic | 0,25 | navegador com QUIC/ECH |
| `ip6_mudou` | D | rota_v6 | 0,35 | troca de operadora no meio da partida |
| `ocr_modifier` | C | ocr | 0,80 | print com texto de outro app (legenda, chat) |
| `destino_desconhecido` | D | destino | 0,15 | CDN nova fora da allowlist |
| `dns_bypass` | D | dns_bypass | 0,85 | resolver alternativo legítimo (raro com perfil instalado) |
| `doh_publico` | D | doh | 0,20 | navegador do jogador; ruído para este jogo |
| `device_reincidente` | E | grafo | 0,60 | aparelho vendido/reutilizado por outra pessoa |
| `perfil_compartilhado` | E | grafo_perfil | 0,70 | PSK dividida entre dois aparelhos |
| `uid_divergente` | E | ocr_uid | 0,80 | número de 6–12 dígitos lido por engano no print |
| `device_fp_duplicado` | E | grafo_fp | 0,40 | dois iPhones do mesmo modelo e iOS |

## Amostragem (v6.4)

Nada de amostra velha: `/match/start` e `/match/end` exigem coleta feita agora, com o
app em foreground, e rejeitam com `409 amostra_velha` acima de 10 s. O início conta 3 s
entre coletar e liberar. O fim **reamostra** e vale como autoridade final: a transição
de tela só conta se cair em [criado_em, encerrado_em].

## Higiene do aparelho (v6.6)

Sinais de **quando o cenário foi montado**, não do que ele faz. Nenhum bane sozinho.

| probe | método | peso | fonte |
|---|---|---|---|
| `boot_recente` | higiene_boot | 0,25 | **só** com uptime < 10 min **e** túnel < 5 min |
| `boot_recente_contexto` | higiene_boot_ctx | 0,10 | 10–60 min; nunca agrega |
| `relogio_alterado` | higiene_relogio | 0,45 | \|relógio do aparelho − servidor\| > 60 s (heartbeat assinado) |
| `usb_host_ncm` | higiene_usb_ncm | 0,50 | interface `en*` com endereço link-local |
| `usb_host_confiavel` | higiene_usb_conf | 0,75 | interface `anpi*` (host pareado, RemoteXPC) |
| `usb_pc_conectado` | higiene_usb | 0,50 | derivado: OR dos dois acima |
| `ff_instalado_ha_min` | higiene_bundle | 0,45 | bundle do FF < 1440 min |
| `ff_reinstalado` | higiene_reinstalado | 0,65 | creationDate atual > first_seen no Keychain |
| `ac_recem_instalado` | higiene_anticheat | 0,35 | container do guard < 30 min; peso 0 na carência |
| `replay_ausente` | higiene_replay | 0,30 | `/match/end` sem `replay_id` |
| `replay_repetido` | higiene_replay_id | 0,50 | mesmo `replay_id` de partida anterior |
| `higiene_suja` | higiene_agregada | 0,40 | (boot E USB) OU (relógio E periférico) OU FF reinstalado OU guard reinstalado |

P3: `device_id` e `first_seen_bundle` vivem no **Keychain** (`AfterFirstUnlock`), então
sobrevivem à desinstalação. Sem registro anterior, `ff_reinstalado` é indeterminado com
peso 0 — quem carrega é `ac_recem_instalado`.

P4: em tier mobile, `higiene_suja` só vira W.O. se houver periférico **fora da lista
permitida** do tier. Tudo dentro da lista → fila manual.

P5: carregador burro não dispara: host precisa de `modeswitch 0x52`. `anpi*` indica host
pareado; `en*` com link-local indica NCM.

P6 — mapa de bancada do USB (T11c), com **todas** as interfaces por estado:

| estado | `en*` link-local | `anpi*` | espera |
|---|---|---|---|
| (a) limpo | não | não | 0 disparos |
| (b) carregador | não | não | 0 disparos (T11f negativo) |
| (c) USB em PC sem iTunes | sim | não | `usb_host_ncm` |
| (d) USB em PC com iTunes | sim | **sim** | `usb_host_ncm` + `usb_host_confiavel` |
| (e) USB tethering (iPhone dá rede) | sim | não | `usb_host_ncm` (falso positivo conhecido) |
| (f) controle Bluetooth | não | não | 0 disparos |

Se (c) e (d) não se distinguirem na bancada, `usb_host_ncm` cai para **0,30** e vira
contexto. Estado (e) é falso positivo declarado: registrar no DETECCAO após o T11c.

P7: carência de rollout — nas primeiras **48 h** de parque, `ac_recem_instalado` tem peso
0 e `higiene_suja` não entra na fila manual automática (`FFGUARD_CARENCIA_H`).

P8: o relatório assinado devolve a **tabela de pesos inteira** (`tabela_pesos`), os
limiares e o total de probes — não só os cinco campos da verificação. **A6:** isso é
público de propósito: o jogador precisa poder auditar com o que foi julgado, e o valor
está na evidência, não no segredo da tabela.

**B2 — cobertura por lado (v6.10):**

| lado | probes | com teste de bancada | sem teste |
|---|---|---|---|
| cliente (app) | 60 | 37 | 23 |
| servidor | 31 | 9 | 22 |
| total | 91 | 46 | 45 |

O `/verdict` devolve `cobertura.por_teste` e `cobertura.sem_teste` por probe. O lado
cliente cresce com T4/T5/T10/T11; o lado servidor depende de tráfego real (T3/T6/T7/T8)
e de replay (T9). Nenhum teste novo foi inventado para maquiar o número.

**B7 — realidade dos 7 dias (perfil grátis):**

- 3 apps simultâneos por aparelho;
- 7 dias por assinatura;
- 10 App IDs por janela de 7 dias;
- auto-refresh quebrado no iOS 26.4;
- refresh exige **LocalDevVPN e IKEv2 juntos**;
- refresh **sempre fora de janela de partida** — assinatura renovando no meio derruba
  o túnel e a partida vira `sem_amostra_final`;
- conta paga é upgrade opcional, nunca requisito do produto.

**P7 — `perfil_vencendo` (0,15, contexto puro):** lê `embedded.mobileprovision` e
extrai `ExpirationDate`. Dispara com **< 12 h** (banner amarelo no app com < 48 h;
painel do árbitro fica vermelho com < 2 h e bloqueia a admissão desde o preflight).
Build da App Store não tem perfil: o probe vira ausência, sem log de erro. Guard
expirando na partida → `sem_amostra_final`, nunca W.O.


**A4 — baseline de cdhash:** o build de diagnóstico tem cdhash próprio (é outro
binário, com `DiagT1`) e **não serve de baseline**. A baseline é só do build que entra
em partida. Reassinar o guard com conta gratuita **não altera o cdhash do Free Fire** —
o que muda é o nosso, e é por isso que a comparação de cdhash do alvo continua válida.

**A5 — cobertura:** o `/verdict` devolve `cobertura.por_teste` e `cobertura.sem_teste`.
Probe sem teste de bancada aparece nomeado ali; nenhum teste novo foi criado neste
patch, só o buraco exposto.

**S2 — túnel medido no aparelho:** `TunnelMonitor` lê `getifaddrs` e procura interface
`utun*` com endereço IPv4/IPv6 atribuído. Nenhuma chamada a `NEVPNManager`. O estado
do túnel é o que a UI mostra; a autoridade continua sendo o servidor.

**S3 — sandbox em iOS 26:** o T1 roda primeiro em A12/A13 ≤ 18.7.1 e depois em iOS 26.
Enquanto o de iOS 26 não passar, o probe de sandbox fica bloqueado nessa versão e o
tier inteiro dela vai para fila manual — sem W.O. por sandbox.

**v6.14 — ameaças extras:** `unity_sha256` (hash do UnityFramework comparado ao
manifesto, deriva `unity_divergente` 0,90), `unity_ausente` 0,55,
`cheat_app_instalado` 0,80, `trollstore_presente` 0,70. TLS pinning opcional por
`FFGuardPins` (SPKI base64). Mapa em `docs/AMEACAS.md`.

**v6.15 — introspecção (classe nova, peso 0 até o T12):**

| camada | custo | o que faz |
|---|---|---|
| 0 | zero | `csops` CDHASH/PIDOFFSET/ENTITLEMENTS, `proc_pidinfo` LISTFDS/REGIONPATHINFO/TBSDINFO |
| 1 | uma chamada | `task_for_pid`; se KERN_SUCCESS, relê 16 KB do `__TEXT` em RAM e compara com o disco |
| 2 | opt-in | DarkSword/ClearSword por faixa de iOS, offsets fora do repo; falha/panic tira a camada, nunca bloqueia admissão |

Se `csops(CDHASH)` funciona, ele é a fonte primária e o parser Mach-O vira fallback;
divergência entre csops e disco é `patch_em_disco` (0,80). `memoria_patchada` é 0,95 e
bane sozinho **depois** do T12. `capacidade_memoria` por partida:
`impossivel | csops | trollstore | kfd | darksword | jb`; `origem_guard`:
`appstore | sideload | trollstore`.






## Paridade publicada (v6.6)

Comparativo de **posicionamento**, não auditoria: não revertemos os binários dos
concorrentes. O que está na coluna deles vem de material público e pode mudar por
versão; `—` significa que não encontramos afirmação pública, não que não exista.

| classe | KellerSS | tiziSS | Ocean | Moon Guard |
|---|---|---|---|---|
| integridade do binário do jogo | — | — | — | cdhash + ranges + cryptid + UUID |
| jailbreak (fork/Hide) | — | sim (documentado) | — | fork + hide + dyld |
| Frida (exports/threads) | — | — | — | sim |
| captura/HID externo | — | — | — | mouse, controle, segunda tela, contexto de captura |
| rede no servidor (JA4, v6, fluxo) | — | — | — | sim |
| higiene do aparelho | — | — | — | boot, relógio, USB, reinstalação, replay |
| evidência assinada com TTL | — | — | — | zip + link HMAC 7 dias |

Nossa vantagem não é um probe secreto: é a soma de rede fora do aparelho + integridade
do alvo + política de tier declarada e assinada.

## Risco por chip (v6.2) — chip E versão

Referência de campo: **Dopamine 3.0.13 (03/11/2026)**. A matriz abaixo é revisada
**mensalmente**; versão nova de jailbreak entra por patch de dados, não de código.

`risco_alto` = chip conhecido E uma das condições:
- A12–A17 ou M1/M2 com iOS ≤ 17.3.1;
- A12/A13 com iOS ≤ 18.7.1 **ou** iOS 26.0 / 26.0.1;
- chip desconhecido (erra para o lado seguro, com log `chip_desconhecido`).

A12/A13 recebe iOS 26: a faixa 26.0–26.0.1 é estreita, mas é **risco corrente**, não
legado. Fora das condições: exigência de dois métodos.

| chip | família (machine) | faixa de risco alto |
|---|---|---|
| A12 | iPhone11,x · iPad8,x · iPad11,1/3/6/7 | ≤17.3.1 · ≤18.7.1 · 26.0–26.0.1 |
| A13 | iPhone12,x · iPad11,2/4/8 · iPad12,1/2 | ≤17.3.1 · ≤18.7.1 · 26.0–26.0.1 |
| A14 | iPhone13,x · iPad13,18/19 | ≤17.3.1 |
| A15 | iPhone14,x · iPad14,1/2 | ≤17.3.1 |
| A16 | iPhone15,x · iPad14,3–14,6 | ≤17.3.1 |
| A17 | iPhone16,x | ≤17.3.1 |
| A18/A19 | iPhone17,x · iPhone18,x | nenhuma |

**Sinal único, não dois métodos:** `fork_escapou` e `hide_jailbreak_suspeito` são a
mesma evidência de kernel (o Hide esconde bootstrap, não `fork()`), então compartilham
o método `kernel` e nunca contam como independência. O ban solo em risco alto herda o
falso-positivo do `fork` — é por isso que T9b existe na bancada.



## Ajuda externa — captura e HID (v6.3)

Nenhum probe desta classe bane sozinho. O peso alto é da **classe derivada**, e a
decisão é do tier declarado na aposta.

| probe | método | peso | fonte |
|---|---|---|---|
| `mouse_externo` | periferico_mouse | 0,85 | GCMouse |
| `teclado_externo` | periferico_teclado | 0,60 | GCKeyboard |
| `controle_externo` | periferico_controle | 0,70 | GCController |
| `controle_e_mouse` | periferico_controle_mouse | 0,75 | derivado: controle + mouse |
| `tela_capturada` | periferico_captura | 0,70 | isCaptured — **contexto, nunca W.O. sozinha** |
| `segunda_tela` | periferico_tela2_bruta | 0,30 | contexto bruto do UIScreen |
| `segunda_tela_cabo` | periferico_cabo_video | 0,85 | 15/16/17 com saída de vídeo (exceto 16e/17e) |
| `segunda_tela_airplay` | periferico_airplay | 0,40 | 16e/17e: cabo fisicamente impossível |
| `assistivetouch_ativo` | periferico_at | 0,45 | contexto; só vira mobilador com mouse |
| `switch_control` | periferico_switch | 0,20 | contexto |
| `carga_na_partida` | periferico_carga | 0,15 | batteryState |
| `devmode_ligado` | periferico_devmode | 0,25 | só quando o marcador existe |
| `externo_provavel` | periferico_classe | 0,60 | derivado: qualquer periférico |
| `mobilador` | periferico_mobilador | 0,90 | mouse + AssistiveTouch |
| `mobilador_print` | periferico_mobilador_print | 0,95 | cursor no print (quando houver) |
| `aimbot_por_cabo` | periferico_cabo | 0,90 | segunda tela + mouse sem captura |
| `hid_indigo_suspeito` | periferico_hid | 0,60 | devmode_incerto + carga + sem periférico + flick |
| `declaracao_falsa` | declaracao | 0,85 | declarou mobile, servidor viu classe |
| `tela_mudou_na_partida` | periferico_transicao | 0,65 | transição dentro de [criado_em, encerrado_em] |
| `flick_sobrenatural` | comportamental | 0,85 | replay: desvio <1,5° e aquisição <120 ms em 3+ |

W.O. no tier mobile exige **periférico**: mouse, teclado, controle ou segunda tela.
`tela_capturada` sozinha não fecha nada — gravação de partida é permitida e anunciada.

Hardware: **16e (iPhone17,5) e 17e (iPhone18,x) não têm saída de vídeo** — neles cabo
é fisicamente impossível e segunda tela só pode ser AirPlay, por isso o peso cai para
0,40. Nos aparelhos com saída (15/16/17, exceto os dois acima), segunda tela é
`segunda_tela_cabo` 0,85 e habilita `aimbot_por_cabo`.

`flick_sobrenatural` fica como **contexto manual** nas duas primeiras semanas ou até
30 partidas medidas: o pro também produz flick curto e sem ROC não há limiar
defensável. Depois disso, vira gatilho.

Fallback de fechamento: partida sem `/match/end` fecha por 25 min de duração ou 3 min
sem heartbeat, como `sem_amostra_final` — **manual, nunca W.O. automático**.

Macro onboard de mouse e de controle **não é detectável**: o HID chega como toque
legítimo. Só comportamento pega.

## Regras que nunca banem sozinhas

`versao_divergente`, `sni_fora_allowlist`, `alpn_divergente`, `ja4_divergente`,
`rtt_fora_perfil`, `acessibilidade_ativa`, `app_blocklist`, `scheme_jb_2mais`,
`prologo_divergente`, `tela_capturada`, **`porta_27042`**, **`texto_gravavel`**,
**`texto_rwx`**, **`imagem_fora_sistema`**, **`imagem_uuid_desconhecida`**,
**`quic_sem_classificacao`** e **`doh_publico`** têm peso baixo de
propósito. `imagem_fora_sistema` só ganha força pela regra cruzada
`imagem_fora_cruzada`, que exige `cryptid_divergente` ou `var_jb_presente` no mesmo
relatório — imagem anômala isolada é contornável por repack.

`fluxo_ff_ausente` tem um caso próprio: **sem nenhum evento de rede**, ele vira
`indeterminado` (crítico) em vez de suspeito. Zeek fora do ar não é prova de cheat,
é ausência de visão — e ausência de visão vai para a fila manual.

## Dessincronia de versão (OB nova)

O cron grava o manifesto da OB. Se o jogador estiver numa OB que o manifesto ainda não
cobre, o servidor marca `versao_divergente` (0,60) + `indeterminado` nos hashes — a
partida cai na fila manual, nunca em ban. Janela normal: 30–90 min depois do lançamento.

## O que a Camada A não prova

Hash do binário principal não cobre bundle de recursos, `UnityFramework` nem arquivos
de dados patcheados em runtime. Por isso a Camada D (rede) é obrigatória: um mod que
só troca asset em memória continua com hash de arquivo idêntico, mas o destino do
socket ou o JA4 entregam.

**O `h` do manifesto não é usado para banir.** Ele é SHA-256 do `__TEXT`
*decriptado*, e no disco o `__TEXT` está cifrado pelo FairPlay. Sem chave de
decriptação não existe como recalculá-lo no aparelho, então a prova de arquivo é
cdhash + ranges; `h` fica no manifesto só para auditoria do lado do servidor.
`cryptid` é checado no executável **e** no `UnityFramework` — repack costuma trocar
só o framework.

## Probes de `indeterminado` — não pontuam, travam a liberação

Medição impossível nunca vira "limpo". Estes probes valem `0` e, sozinhos, forçam
`em_checagem`:

| probe | quando aparece | por que não pontua |
|---|---|---|
| `hash_indisponivel` | cliente não leu o binário do Free Fire | o sandbox pode negar; culpar o jogador aqui seria falso-positivo em massa |
| `binario_ilegivel` | arquivo existe mas `FileHandle` falhou | idem |
| `assinatura_ilegivel` | `SecStaticCode` recusou o bundle de terceiro | idem |
| `manifest_incompleto` | manifesto sem `sha256` medido | culpa do cron, não do jogador |
| `manifest_desconhecido` | versão instalada sem manifesto | janela de OB nova |
| `versao_nova` | instalada acima do manifesto | OB nova; nunca banir por cdhash de versão futura |
| `imagem_uuid_indisponivel` | sem baseline de UUID para (iOS, versão) | baseline não foi gerada em aparelho limpo |
| `uid_desconhecido` | jogador sem UID cadastrado | vínculo de conta não verificável |
| `portal_cativo` | túnel ativo e API inacessível | portal de hotel/aeroporto bloqueando o DoT |
| `manifest_ausente` | nenhum manifesto no banco | instalação mal feita |
| `binding_ausente` | Secure Enclave não criou a chave | aparelho sem SEP ou Keychain travado |
| `attest_indisponivel` | App Attest sem raiz Apple | opcional por desenho |

## Estado `ok` — probe medido e limpo

`ok` só é gravado quando a medição aconteceu e passou. Ausência de probe não é `ok`;
é ausência. O cliente nunca reporta `ok` para algo que não mediu.


**v6.16 — prova de leitura e integridade do guard:**

| mecanismo | como funciona | probe |
|---|---|---|
| desafio de offset | servidor sorteia uma das 53 faixas do manifesto; app devolve sha256 assinado e o servidor compara com o manifesto | `desafio_divergente` (0,95) — pré-partida não abre sem desafio respondido |
| integridade do guard | app envia o cdhash do próprio binário no heartbeat; servidor compara com `FFGUARD_GUARD_CDHASHES` | `guard_alterado` (0,90) — bloqueia admissão |
| concorrência | mesmo jogador em duas partidas abertas | 409 `concorrente` (desligável em teste por `FFGUARD_CONCORRENCIA=0`) |

**v6.17 — governança de peso:** probe_config permite sombra (peso 0 sem remover o
probe), desligar e reajustar qualquer probe no servidor, sem deploy. Toda mudança e
toda suspensão viram linha em uditoria (usuário, ação, alvo, IP, hora). Preflight
recusa dois aparelhos com heartbeat recente do mesmo jogador.

**v6.19 — experimento controlado:** cada probe pode ter coorte (0–100%): só pontua no
bucket sorteado do match_id. Métrica por probe (bans × reversões) e auto-sombra acima de
5% de reversão com pelo menos 5 bans.

**v6.20 — recursos e VM:** 
ecursos_sha256 (amostra de 40 arquivos de Data/),

ecursos_divergentes 0,85, m_assinatura 0,80 e caso de prova em HTML para o árbitro.

**v6.23 — sinais novos:** devmode_ativo (0,05, informativo), f_regiao_rwx (0,75,
só na camada 1) e undle_proibido (0,80) alimentado por GET /api/bundles — catálogo
versionado no servidor, sem depender de deploy do app.
