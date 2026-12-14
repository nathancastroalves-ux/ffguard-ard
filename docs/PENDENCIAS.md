# Pendências e dados assumidos

Tudo que não foi provado em bancada está aqui. Cada item diz o que foi assumido, por
quê, e como fechar.

## 1. Validação de sandbox (bloco 13.1) — BLOQUEANTE DE CAMPO

Nada aqui foi rodado em device físico: este host é Windows, sem Xcode e sem iPhone.
O código está no caminho **B** (leitura direta de arquivo), que é o único que não
depende de `SecStaticCode` funcionar fora do próprio bundle.

Teste exato a rodar no primeiro device (cole em `GuardFF/App/SandboxCheck.swift`,
chame de um botão temporário e leia o `print`):

```swift
import Foundation
import Security

func sandboxCheck() {
    // 1. o bundle do Free Fire é visível?
    guard let cls: AnyClass = NSClassFromString("LSApplicationWorkspace"),
          let m = class_getClassMethod(cls, NSSelectorFromString("defaultWorkspace"))
    else { print("A: LSApplicationWorkspace ausente"); return }
    typealias Fn = @convention(c) (AnyClass, Selector) -> AnyObject
    let ws = unsafeBitCast(method_getImplementation(m),
                           to: Fn.self)(cls, NSSelectorFromString("defaultWorkspace"))
    guard let apps = (ws as? NSObject)?
        .perform(NSSelectorFromString("allInstalledApplications"))?
        .takeUnretainedValue() as? [NSObject] else { print("A: allInstalledApplications falhou"); return }

    for app in apps {
        guard let bid = (app as? NSObject)?.value(forKey: "applicationIdentifier") as? String,
              bid.hasPrefix("com.dts.") else { continue }
        let url = ((app as? NSObject)?.value(forKey: "bundleURL") as? URL)
            ?? URL(fileURLWithPath: "?")
        print("A: bundle", bid, url.path)

        // 2. leitura do Info.plist de app de terceiro
        let plist = url.appendingPathComponent("Info.plist")
        let okPlist = (try? Data(contentsOf: plist)) != nil
        // 3. leitura de bytes do executável
        let exe = url.appendingPathComponent("Free Fire")
        let okExe = (try? Data(contentsOf: exe, options: .mappedIfSafe)) != nil
        // 4. SecStaticCode fora do próprio bundle
        var code: SecStaticCode?
        let st = SecStaticCodeCreateWithPath(url as CFURL, [], &code)
        print("A: info.plist=\(okPlist) bytes=\(okExe) secstatic=\(st)")

        if let code, st == errSecSuccess {
            var info: CFDictionary?
            let r = SecCodeCopySigningInformation(
                code, SecCSFlags(rawValue: UInt32(kSecCSSigningInformation)), &info)
            print("A: signing=\(r) keys=\((info as? [String: Any])?.keys.sorted() ?? [])")
        }
    }
}
```

**Dois caminhos possíveis**

| resultado | caminho | consequência |
|---|---|---|
| `info.plist=1 bytes=1` | **B confirmado** | Camada A roda completa: hash de arquivo, ranges, `SC_Info`, versão. `SecStaticCode` fica como reforço quando responder. |
| `bytes=0` (sandbox nega) | **B degradado** | App não consegue medir o Free Fire. Camada A vira `indeterminado` para todos (nunca "limpo") e a defesa passa a ser 100% Camadas D + E + inventário. Neste caso a org opera com `confidence` mais baixo e fila manual mais larga — e o app precisa de entitlement de leitura ou de build com perfil de desenvolvimento. |

Se cair no caminho degradado, o fallback documentado é: o jogador instala também o
perfil de diagnóstico que roda um atalho (App Shortcut) e devolve o hash, ou a org
aceita operar só com rede. O produto **não** se apresenta como banidor de IPA nesse
cenário.

## 2. Assumido sem prova

| item | assumido | como fechar |
|---|---|---|
| Template `com.apple.webClip.managed` aceito em perfil não supervisionado | instala com aviso "não verificado" | testar instalação em iOS 18 virgem; se recusar, o perfil vira supervisionado via Apple Configurator (grátis, exige Mac) |
| Chave `IncludeAllNetworks` no nível do payload VPN | aceita em iOS 14+ | instalar e conferir "Todas as redes" no perfil; se o campo for ignorado, o kill switch fica só no `OnDemandRules` |
| `Icon` em base64 dentro do web clip | renderiza | instalar e conferir o ícone na home |
| `DNSProtocol: HTTPS` com `ServerURL` | **trocado por DoT** — `DNSProtocol: TLS` + `ServerName` + `ServerAddresses`, porta 853 | o unbound do VPS sobe DoT nativo com certificado do Caddy; DoH exigiria um shim HTTP que a Debian 12 não traz no unbound 1.17 |
| App Attest com conta grátis | **não disponível** — entitlement `com.apple.developer.devicecheck.appattest-environment` exige conta Apple Developer paga. O verificador existe em `server/appattest.py` com raiz em `server/certs/` (vazia de propósito), e o veredito só o usa se o app enviar o blob | produto usa binding P-256 no Secure Enclave como identidade primária; com conta paga, coloque a raiz e passe a enviar `attest` |
| Cron no GitHub Actions com 2FA da Apple | `ipatool auth login` no CI exige código de 2FA; o secret `APPLE_2FA` expira em minutos | rode `cron/run.sh` no VPS, onde o `ipatool` mantém sessão de keychain, e use o Actions só como espelho |
| JA4 do Free Fire limpo | não coletado ainda | `ja4_baseline` nasce vazia; o servidor só compara depois de `ja4_aprendizado_n = 50` amostras. Antes disso a regra `ja4_divergente` nunca dispara |
| Ranges e `__TEXT` | os offsets do manifesto são deslocamentos de **arquivo** na fatia arm64, calculados pelo `cron/extract.py` a partir do segmento `__TEXT` | o cliente lê `FileHandle` no offset cru, sem ABI de VM; `text_fileoff` vai no manifesto para auditoria |
| SNI allowlist | lista por sufixo, incompleta por natureza | revisar com o `conn.log` real das 30 partidas de calibração; qualquer host novo entra em `server/data/rede.json` |
| Hashes de referência do edital (OB55) | tratados como verdade de campo | o cron substitui por hash medido do IPA oficial; o primeiro `POST /api/manifest` sobrescreve o manifesto semente |
| `fork()` em app sandbox | retorna `-1`/EPERM em iOS limpo | o probe só marca suspeito quando retorna `> 0`; em dúvida marca `indeterminado` |
| Porta 27042 | Frida padrão | se o jogador usar porta alternativa, o probe de dylib pega |

## 3. Limites declarados (não são falhas)

1. Aimbot por câmera externa + HID: invisível por software. Mitigação: `tela_capturada`,
   gravação obrigatória, estatística de headshot/tempo de aquisição.
2. Cloud phone Android: recusado por exigir iOS + binding de aparelho.
3. Jailbreak com bypass que esconde `fork` e dyld: pega pela Camada D se o cheat abrir
   socket; se o cheat for 100% on-device e sem rede, nenhum sistema de userspace pega.
4. `getDisplayMedia` no Safari iOS só a partir do 27; no 18 a captura é ReplayKit no app
   e print manual na PWA.
5. Sandbox pode negar leitura do bundle alheio — ver seção 1.

## 4. O que este repositório não entrega

- Binário compilado do app iOS (exige Mac + Xcode; o projeto XcodeGen está pronto).
- Certificado TLS: Caddy emite sozinho no primeiro start.
- IPA do Free Fire: o cron baixa com `ipatool` usando o Apple ID da org.
- Conta Apple paga: não é necessária para nada do que está aqui, exceto o item 2 de
  App Attest.
- DeviceCheck com 2 bits: exige chave `.p8` do portal. Sem ela o produto usa binding
  P-256 + grafo de aparelho + fingerprint de hardware.

## 5. Armadilhas do edital v2 — como cada uma foi tratada

| # | armadilha | resposta no código |
|---|---|---|
| 1 | runner macOS grátis só em repo público; privado consome 10x | `ci.yml` usa `macos-14` e o README diz para manter o repo público; o job Python roda em `ubuntu-latest` |
| 2 | TrollStore não suporta iOS 18 (máx. 17.0) | tratado como vetor residual em `Inventory` e no regulamento, não como detecção principal |
| 3 | App Attest e DeviceCheck provavelmente falham em conta grátis | `SandboxCheck` mede `DCAppAttestService.isSupported` no device; fallback de binding + grafo + fingerprint sempre ativo |
| 4 | porta 27042 é a camada mais fraca (`--persist-mode` não abre porta) | peso caiu de 0,90 para 0,35; Frida agora é pega por `frida_export` (2 de 3 símbolos) e `frida_thread` |
| 5 | `__TEXT` gravável é sinal fraco | peso caiu de 1,00 para 0,35; nunca bane sozinho |
| 6 | DoH público é ruído para este jogo | `dns_bypass` ficou só UDP:53 (0,85); DoH virou `doh_publico` (0,20) |
| 7 | imagem anômala isolada é contornável por repack | peso 0,25; a força vem da regra cruzada `imagem_fora_cruzada` (0,85) com `cryptid` ou `/var/jb` |
| 8 | validar só o próprio app não protege | a Camada A mira o bundle do Free Fire e ganhou parser Mach-O próprio (`cryptid`, `LC_UUID`, cdhash) que não depende do Security |
| 9 | cdhash é sempre 20 bytes; `kSecCodeInfoDigestSHA256` não é cdhash | cliente trunca em 40 hex; manifesto do cron grava `cdhash_sha1` de 20 bytes; nenhum digest de 32 bytes entra na comparação |
| 10 | `dlsym` em imagem carregada exige `RTLD_NOLOAD` | `fridaPorExport` usa `RTLD_NOW | RTLD_NOLOAD`; sem isso a contagem de imagens infla e o probe vira ruído |
| 11 | IPv6 não coberto = regras de rede mortas | pool `fd66::/64`, child com `::/0`, nat66 no nftables, forwarding v6 no sysctl e probe `saida_fora_do_tunel` medido pelo `/api/ip` |
| 12 | sem `fluxo_ff_ausente`, jogo no aparelho B passa | heartbeat checa fluxo do FF nos últimos 120 s; sem evento nenhum o probe vira indeterminado |
| 13 | QUIC/UDP 443 e ECH apagam o SNI | `quic_sem_classificacao` (0,25) marca como suspeito, nunca limpo |
| 14 | repo público entrega os pesos | `scoring.py` carrega `FFGUARD_PESOS` → `data/pesos.json` → `data/pesos.example.json`; o privado é gitignored |
| 15 | `device_fp_duplicado` colide por modelo; link precisa de TTL | entropia inclui mems e disco e o peso é 0,40; o link de evidência carrega `exp` com HMAC e expira em 7 dias |
| 16 | `ExcludeLocalNetworks` é 1 por padrão e cega o proxy local | perfil gera `ExcludeLocalNetworks: 0` e `ExcludeAPNs: 0`; sem isso a regra `destino_privado` nunca vê 192.168.x |
| 17 | sem AAAA público, o teste de vazamento v6 é cego | deploy exige registro AAAA do domínio da API; `/api/ip` devolve `familia` e `no_pool` |
| 18 | baseline de UUID aprendida em campo envenena | baseline é chaveada por (build iOS, versão do app) e só entra por `/api/baseline/imagens` com token, gerada em aparelho limpo |
| 19 | OB nova troca cdhash de todos | `versao_nova` (instalada > manifesto) vira indeterminado crítico: fila manual, nunca ban |
| 20 | `pesos.json` corrompido derruba o boot | `carregar()` valida schema e cai no `pesos.example.json`; se o exemplo também estiver quebrado, usa piso neutro e nada bane |
| 21 | Zeek parado não pode degradar calado | `zeek_ingest` pinga `/api/net/saude` a cada 30 s; sem ping por 60 s, `/match/start` responde 503 |
| 22 | `uniqueids=yes` explícito, senão o mesmo perfil roda em dois aparelhos | `vps/strongswan-charon.conf` instala `charon { uniqueids = yes }`; o servidor ainda marca `perfil_compartilhado` se dois device_id aparecerem com o mesmo jogador |
| 23 | `ExcludeCellularServices` e `ExcludeAPNs` explícitos | perfil grava `ExcludeCellularServices: 1` e `ExcludeAPNs: 0` — VoLTE/Wi-Fi Calling não abre rota paralela |
| 24 | sem `mobike`/MTU a partida cai no 4G | swanctl com `mobike = yes`, `dpd_delay = 20s` e `mtu = 1400` no child |
| 25 | VPS longe destrói o ping | app mede o RTT do `/api/ip` e envia no heartbeat; acima de `FFGUARD_RTT_MAX` (250 ms) marca `rtt_tunel_alto`; deploy exige VPS em São Paulo |
| 26 | `versao_antiga` no rollout escalonado | probe com 72 h de graça contadas do manifesto; depois vira suspeito, mas segue fila manual porque `manifest_desconhecido` é crítico |
| 27 | `h` é SHA-256 do `__TEXT` **decriptado** | não comparamos `h`: no disco o texto é cifrado. A prova de arquivo é cdhash + ranges; `h` fica registrado no manifesto só para auditoria |
| 28 | print/OCR é forjável | `/api/print` exige device registrado, `capturado_em` < 10 min, largura ≥ 1000 px e termos em pt-BR e inglês; sem isso o OCR não pontua |
| 29 | Zeek precisa de folga de CPU | `FFGUARD_MANUTENCAO=1` libera o gate durante update; recomendação operacional: núcleo dedicado e alarme de drop no `capture_loss` |
| 30 | `/api/print` e zip precisam de teto | print limitado a 12 MB; pacote de evidência para de anexar capturas ao passar de 25 MB; prints com mais de 7 dias são descartados no boot |
| 31 | `versao_antiga` depois da graça tem que banir | passadas as 72 h, o probe vira suspeito e o crítico `manifest_desconhecido` deixa de ser gravado para esse caso — a versão antiga volta a pontuar normalmente e pode fechar ban com um segundo método |
| 32 | RTT sai do servidor, não do app | `/api/rtt` recebe a medida do `vps/medir_rtt.sh` (ping pelo VIP); o campo do heartbeat fica só como telemetria e não pontua |
| 33 | `swanctl --list-sas` não mostra mobike nem MTU | verificação real: `ip xfrm state` (propostas) e teste de mobilidade Wi-Fi→4G; documentado no CHECKLIST |
| 34 | sem heartbeat assinado recente, túnel sozinho deixa entrar | `/match/start` exige heartbeat `origem=app`, `assinado=1` e menos de 30 s; senão 409 `sem_app` |
| 35 | sem vínculo de UID, conta trocada passa | OCR do UID no print do lobby comparado com `players.uid_freefire`; divergência → `uid_divergente` (0,80); jogador sem UID → `uid_desconhecido` (crítico) |
| 36 | `IncludeAllNetworks` + DoT quebra portal cativo | app detecta túnel ativo + API inacessível e marca `portal_cativo` (crítico); README instrui autenticar o portal ou usar 4G |
| 37 | allowlist de destino envelhece | destino TCP sem SNI fora das portas conhecidas vira `destino_desconhecido` (0,15), com revisão semanal registrada no DETECCAO |
| 38 | propostas IKEv2 fixas e PSK com validade | swanctl com `aes256gcm16-prfsha384-ecp384` fixo; rotação de PSK por `gen_players.py` + `revogar.sh` (strongSwan não tem TTL de segredo) |
| 39 | perfil precisa do content-type certo | Caddy serve `/perfis/*.mobileconfig` como `application/x-apple-aspen-config` |
| 40 | contestação tem que fechar antes do TTL da evidência | janela de 48 h no regulamento contra TTL de 7 dias do link HMAC |

Além disso, `cryptid` e `LC_UUID` do alvo entram no manifesto do cron: binário
decriptado ou com UUID diferente do oficial agora é comparação direta, não heurística.

**Pendente declarado:** o desafio de range cobre hoje o executável do Free Fire.
Ranges no `UnityFramework` (seção 5 da v6) exigem coluna `alvo` em `range_hashes`
(o schema já tem), emissão dupla no `/match/start` e leitura do segundo arquivo no
app; o `cryptid` do framework já é checado, então a lacuna é de profundidade, não de
ponto cego. Registrado aqui em vez de escondido.

## 6. Correção de premissa — jailbreak (v6.1)

A premissa "não existe jailbreak público para iOS 18 nem 26" estava **errada** e foi
substituída: Dopamine 3.0 (ago/2026) suporta **A12/A13 em iOS 16.6–18.7.1 e
26.0–26.0.1**; A14–A17 só até 17.3.1. Consequência no produto:

- risco passa a ser classificado **por chip**, não por versão (`risco_alto()` em
  `app.py`, gravado em `matches.risco_alto`);
- em A12/A13 de faixa jailbreakável, `fork_escapou` (0,95) e
  `hide_jailbreak_suspeito` (0,85) banem **sozinhos**;
- nos demais chips a regra de dois métodos continua;
- `hide_jailbreak_suspeito` existe porque Hide Jailbreak esconde bootstrap e dyld,
  não esconde `fork()`;
- iOS 26: Frida só estabiliza com Dopamine ≥ 3.0.10 (correção do hookd). Panic do
  jogo antes disso **não é sinal de cheat** — é instabilidade do jailbreak;
- o aparelho de bancada para o critério 3 é A12/A13, não A14+.

Impacto operacional: a org precisa aceitar que A12/A13 são risco assumido e que o
regulamento §2.6 declara isso ao jogador.

## 7. v6.2 — chip completo, origem do probe e sinal único

| item | o que mudou |
|---|---|
| `familia_chip` | tabela explícita iPhone + iPad (exata para iPad11,x/12,x/13,18-19/14,x), prefixo para iPhone11-18 e iPad8; `Mac*` → família M; resto → `desconhecido`, que assume risco alto e loga `chip_desconhecido` |
| `risco_alto` | por chip **e** versão: A12–A17/M com ≤17.3.1; A12/A13 com ≤18.7.1 ou 26.0–26.0.1; desconhecido = True |
| sinal único | `hide_jailbreak_suspeito` passou ao método `kernel`: fork e hide nunca somam independência. O ban solo herda o FP do fork (T9b mede isso) |
| origem do probe | app envia `origem=app` em todo probe; fork/hide com origem ≠ app viram `indeterminado` e a origem fica gravada na coluna `origem` do probe |
| `app_hookado` | 0,80 quando o dyld do próprio anticheat carrega ellekit/substitute/libhooker; README instrui Choicy |
| bancada | ordem T1→T8→T6→T7→T2→T3→T4→T5→T9a→T9b; mobilidade por `ip xfrm state \\| grep -B2 -A8 <IP_DO_PEER>` |

## 8. v6.3 — ajuda externa (captura + HID)

| item | estado |
|---|---|
| probes de periférico | GCMouse, GCKeyboard, UIScreen.screens, isCaptured, AssistiveTouch, Switch Control, carga — todos no app, família `periferico_externo` |
| classes derivadas | `externo_provavel` (OR), `mobilador` (mouse+AT), `aimbot_por_cabo` (tela2+mouse sem captura), `hid_indigo_suspeito` (devmode+carga sem periférico), `declaracao_falsa`, `tela_mudou_na_partida`; derivadas só no servidor (`perifericos.py`) |
| tier | `matches.tier` (`mobile`/`aberto`) e `matches.declaracao` (`mobile`/`mobilador`/`pc`); mobile + externo = W.O. declarado, aberto = registro |
| observadores | captura, conexão/desconexão de tela e screenshot com timestamp; evento dentro da janela da partida vira `tela_mudou_na_partida` |
| cursor no print | **pendente de instrumento**: o servidor aceita `cursor_print` e sobe `mobilador` para 0,95, mas o app ainda não detecta o cursor circular (Vision não tem detector de círculo pronto); hoje o campo vai `false` |
| Developer Mode | **melhor esforço**: a Apple não expõe API; o app só afirma quando um marcador conhecido existe, e ausência não vira probe |
| T10d | esperado passar despercebido; canal HID sem periférico só cai por comportamento (`flick_sobrenatural`, alimentado por `/api/comportamental`) |
| câmera física | limite declarado no regulamento §3-A.5: nenhum sinal de software |

## 9. Canais invisíveis (declarados, não escondidos)

Dois canais não geram **nenhum** sinal de software no aparelho:

1. **Indigo HID** (`pymobiledevice3 universal-hid-service`): o toque chega como HID
   legítimo do sistema. Sem Developer Mode observável (a Apple não expõe API) e sem
   periférico pareado, só sobra comportamento.
2. **WDA / XCUITest por Wi-Fi**: o teste automatizado toca na tela por rede, sem
   periférico e sem processo no aparelho. Nenhum probe de userspace vê.

Para os dois: a única defesa é `flick_sobrenatural` (métricas de replay) e auditoria
manual. O regulamento §3-B.5 autoriza exigir gravação de tela inteira nesses casos,
com 2 h de prazo.

`devmode_incerto` é **heurística de segunda ordem**, não detecção: sem API pública, o
app só afirma quando um marcador existe; a ausência vira o booleano no corpo e só pesa
quando combinada com carga, nenhum periférico e flick.

## 10. v6.5 — hardware, fallback e calibração de flick

| item | estado |
|---|---|
| peso por hardware | `segunda_tela_cabo` 0,85 (15/16/17 com saída de vídeo) e `segunda_tela_airplay` 0,40 (16e/17e, onde cabo é fisicamente impossível); `segunda_tela` bruta caiu para 0,30 como contexto |
| fallback de fechamento | 25 min de partida ou 3 min sem heartbeat → `sem_amostra_final`, carteira travada, **nunca W.O.**; roda no heartbeat e no start |
| skew de relógio | `recebido_em` gravado no match; `|amostra_ts − recebido_em| > 60 s` → 409 `skew`; a janela de 10 s é medida contra o recebimento |
| flick como gatilho | só depois de 30 partidas medidas (`flick_liberado()`); antes disso o probe entra como indeterminado e o `/api/comportamental` devolve `gatilho=false` |
| controle em tier mobile | W.O. só quando a declaração é `mobile`; declarou `controle`, joga normal (Backbone é comum) |

## 11. v6.6 — higiene do aparelho

| item | estado |
|---|---|
| probes de higiene | boot (`kern.boottime`), USB (en5/en6 via `getifaddrs`), idade do bundle do FF, idade do container do guard, replay ausente/repetido |
| agregação | `higiene_suja` = (boot E USB) OU (relógio E periférico) OU FF reinstalado OU guard reinstalado; em mobile é **manual** (indeterminado crítico), com classe externa vira W.O. |
| frescor | `boot_recente` só pesa com uptime < 10 min **e** túnel < 5 min; fora disso o probe vira indeterminado |
| relógio | detectado pelo heartbeat assinado (`relogio_ms` contra o servidor, > 120 s), não pela amostra — a janela de 10 s continua rígida. Sem essa separação, o 409 `skew` engoliria o T11b |
| linha do tempo | `primeiro_heartbeat`, `boot_start_min`, `boot_end_min`, `bundle_idade_min`, `ac_idade_min` gravados no match |
| T11c | **risco real**: se `en5/en6` não aparecerem no iOS 26, cair para carga + devmode e registrar o resultado no DETECCAO |
| comparativo | tabela de paridade em DETECCAO é posicionamento, não auditoria; `—` = sem afirmação pública, não ausência |

## 12. v6.7 — conserto mínimo (8 itens, nenhum probe novo de classe)

| item | o que ficou |
|---|---|
| P1 | `boot_recente` só com uptime < 10 min **e** túnel < 5 min; `boot_recente_contexto` 0,10 para 10–60 min, nunca agrega |
| P2 | 409 só acima de **300 s**; `relogio_alterado` > 60 s com peso 0,45 e partida seguindo; `recebido_em` é carimbado pelo servidor |
| P3 | `device_id` e `first_seen_bundle` no Keychain (`AfterFirstUnlock`); `ff_reinstalado` só quando creationDate atual > first_seen; sem registro → indeterminado peso 0 |
| P4 | W.O. por higiene só com periférico **fora** da lista permitida do tier; dentro da lista → manual |
| P5 | `usb_host_ncm` 0,50 (en* link-local) e `usb_host_confiavel` 0,75 (anpi*); `usb_pc_conectado` é OR derivado |
| P6 | mapa de 6 estados no DETECCAO e T11f negativo; se (c) e (d) não se distinguirem, `usb_host_ncm` cai para 0,30 |
| P7 | carência de 48 h (`FFGUARD_CARENCIA_H`): `ac_recem_instalado` peso 0 e `higiene_suja` fora da fila automática |
| P8 | `/verdict` ecoa `tabela_pesos`, `limiares` e `pesos_total` |

## 13. T1 e T9B — instrumentos de bancada

**T1** (`ios/GuardFF/UI/DiagnosticoT1.swift`, flag `DiagT1` no Info.plist, rota
`POST /diag/t1`): 12 etapas, JSONL por linha com `step, ts_ms, status, valor, errno,
dur_us, obs`, arquivo em Documents e envio assinado. Falhas nomeadas: `errSecCSUnsigned`
(-67062), EPERM na leitura, `codeLimit > filesize`, cdhash do passo 8 diferente do
passo 5, faixas com hash de página zerada.
Critério: 12/12 PASS, 53/53 faixas, 0 zeradas, < 2000 ms, cdhash estável em 5
reinícios e idêntico ao do cron no mesmo build.

**T9B** (`docs/T9B.csv`): planilha vazia com cabeçalho para 30 partidas limpas em
A12/A13 ≤ 18.7.1. Critério decidido antes do resultado:
`≤ 2/30` fork solto; `3–5/30` fork 0,95 com segundo probe; `≥ 6/30` fork sai de
`SOZINHOS_RISCO_ALTO` e vira contexto.

## 14. v6.8 — conserto mínimo e portão de compilação

| item | estado |
|---|---|
| A1 | `first_seen_version` no Keychain e em `devices`; creationDate avançou + versão igual → `ff_reinstalado` 0,65; versão diferente → update silencioso, sem probe; sem registro → indeterminado peso 0 |
| A2 | carência virou data de corte global (`FFGUARD_CARENCIA_ATE`), não idade por dispositivo; enquanto ativa, `ac_recem_instalado` peso 0 e `higiene_suja` fora da fila automática |
| A3 | `/diag/t1` exige `X-Diag-Token` igual a `FFGUARD_DIAG_TOKEN`; sem token → 401; rate limit 30/min por IP |
| A4 | registrado: build de diagnóstico tem cdhash próprio e não serve de baseline; reassinar o guard não altera o cdhash do FF |
| A5 | `/verdict` separa `cobertura.por_teste` e `cobertura.sem_teste` |
| A6 | registrado: `tabela_pesos` no `/verdict` é pública de propósito |

**Portão de compilação: NÃO FECHADO.** Job `ios` reescrito (macos-15, build device,
`xcodebuild test`, archive + IPA não assinado como artifact) e alvo `GuardFFTests`
criado, mas sem execução: este host não tem git/gh/Xcode/Swift e o repo não tem remote.
Critério do patch não é satisfeito por "compile 0" do Python. Nenhuma bancada pode
começar antes do link verde.

## 15. v6.9 — pacote SwiftPM, P7 e o portão que não fechou

| item | estado |
|---|---|
| B1 | `ac_recem_instalado` agora mede `first_seen_guard` no Keychain (primeiro contato do device_id); sem registro → indeterminado peso 0 e grava o marco |
| B2 | DETECCAO com cobertura por lado: cliente 60 probes (37 testados, 23 sem) e servidor 31 (9 testados, 22 sem) |
| B3 | pacote criado em `ios/` com `Sources/Motor` (puro: modelos, chip/risco, versão, faixas, protocolos) e `Sources/MotorApple` (Keychain, CryptoKit, sysctl/ifaddrs, mobileprovision); app depende de `Motor` + `MotorApple`; 6 testes em `Tests/MotorTests` |
| B4 | **NÃO EXECUTADO.** `winget install Swift.Toolchain` ficou 15 min parado sem progresso (processo winget vivo, CPU 0, sem pacote baixado) e foi cancelado. Sem toolchain, não há `swift build`/`swift test` local para colar |
| B5 | `project.yml` com GuardFF + GuardFFTests e scheme; `.xcodeproj` no `.gitignore`; job `ios` roda `brew install xcodegen` antes do build |
| B6 | `ci.yml` com `motor-windows` (windows-2025, MaxDesiatov/swift-windows-action, `swift test --package-path ios`) e `ios` com `needs: motor-windows`; nenhum dos dois executado |
| B7 | registrado no DETECCAO e no REGULAMENTO §3-B.9: 3 apps, 7 dias, 10 App IDs, auto-refresh quebrado no 26.4, LocalDevVPN + IKEv2, refresh fora da partida, conta paga opcional |
| P7 | `perfil_vencendo` 0,15 no app via MotorApple (`embedded.mobileprovision`), banner amarelo < 72 h, probe < 48 h, ausência sem log; `/match/end` com `perfil_expirado` fecha `sem_amostra_final` |

**Desvio consciente do B3:** os 37 testes não migraram para Swift. Eles testam o motor
de pontuação e as regras de rede, que rodam no servidor em Python; mover para Swift
seria reescrever o scorer, não o motor do app. O pacote cobre o lado cliente com 6
testes. Se a intenção era mover o scorer também, é decisão de arquitetura a tomar
antes do próximo patch.

## 16. v6.10 — destravar o CI

| item | estado |
|---|---|
| F1 | `MotorApple` saiu do pacote: está em `ios/GuardFF/MotorApple/` como fonte do app; `Package.swift` só tem Motor + MotorTests |
| F2 | `motor-windows` em `windows-2022`, toolchain por winget e `swift.exe` descoberto em `$env:SystemDrive\Library`; sem action de terceiro |
| F3 | `Package.swift` com `swiftLanguageVersions: [.v5]` |
| F4 | 8 testes em `swift-testing`: cdhash 20→40, faixas determinísticas, marco idempotente, perfil passado/futuro/ausente/ilegível, chip/risco, versão |
| F5 | `needs` removido: `motor-windows` e `ios` correm em paralelo |
| F6 | `workflow_dispatch` presente |
| F7 | `gate.sh --ci` pula o passo local sem Swift e segue |
| F8 | `.gitignore` com `*.bundle`, `.build/`, `DerivedData/`, `*.xcodeproj`, `*.ipa` |
| F9 | `PerfilApple` devolve `.semPerfil` / `.ilegivel` / `.expiracao`; fora do intervalo é indeterminado |
| F10 | cobertura separada por lado no DETECCAO: cliente 60 (37/23), servidor 31 (9/22) |

**Push:** continua sem remote e sem credencial neste ambiente. Commit pronto e bundle
em `ffguard.bundle`; o push precisa do token.

## 17. v6.11 — admissão, painel e validade

| item | estado |
|---|---|
| G1 | `POST /match/preflight` assinado; exige heartbeat de túnel ≤ 10 s, heartbeat assinado pelo app, versão igual ao manifesto e assinatura > 2 h; devolve `preflight_id` de 5 min. `/match/start` exige preflight válido, de uso único, do mesmo jogador e aparelho, e **revalida** heartbeat/versão no start |
| G2 | `GET /ref/painel/<match_id>` (admin) com uma linha por jogador, verde/vermelho, motivo, e botão de start desabilitado enquanto houver vermelho; sem W.O. ali |
| G3 | heartbeat parado > 90 s **antes do minuto 3** → `reinicio_obrigatorio`, estado `cancelada`, sem W.O. e sem manual; depois do minuto 3 → `sem_amostra_final` |
| G4 | validade subiu para o servidor: heartbeat manda `assinatura_horas_restantes`; painel fica vermelho < 2 h; banner do app < 48 h; probe `perfil_vencendo` só < 12 h |
| G5 | `motor-windows` tenta winget `--version 6.3.2` e cai para a corrente em caso de falha, registrando no log |
| G6 | teste no simulador com `name=iPhone 16,OS=latest` e passo `-showdestinations` em caso de falha; genérico só em build e archive |

**B4 fechado:** `swift test --package-path ios` roda no Windows com Swift 6.4.3 e
passa 9/9 (swift-testing). Não é mais bloqueio.

## 18. v6.12 — antes do push

| item | estado |
|---|---|
| H0 | `.gitattributes` com `* text=auto` + `*.sh eol=lf`; `core.autocrlf=false` e `core.longpaths=true`; hook `pre-push` roda `swift test` |
| H1 | `motor-windows` fixa winget `--version 6.4.3`, `--disable-interactivity`, fallback para a corrente com log |
| H2 | teste por UDID lido do `simctl` (`-destination "id=$UDID"`); archive confere `Payload/GuardFF.app/` com `unzip -l` antes do upload |
| H3 | `timeout-minutes: 25` nos três jobs; `permissions: contents: read` no topo |
| H4 | `actions/cache` na pasta do Swift, chave por versão |
| H5 | 4x4: um lado banido → outro lado W.O.; dois lados → `anulada_dois_lados`, manual, sem W.O. |
| H6 | reincidência em tabela no REGULAMENTO §4: 1ª 7 dias, 2ª 30 dias, 3ª permanente |
| H7 | W.O. automático é final; árbitro suspende até 10 min com motivo escrito (`/admin/api/partida/{id}/suspender`) |
| H8 | caso de prova: JSONL gzip + sha256 + linha do tempo + top-3 probes; `/caso/<id>?k=`; retenção 90 dias; webhook leva `caso_id`, top-3 e link |

**Push:** feito. `https://github.com/nathancastroalves-ux/moonguard` (público).

**CI verde (13/12/2026):** run
https://github.com/nathancastroalves-ux/moonguard/actions/runs/49173127044
com os três jobs em success e artifact `moonguard-unsigned-ipa` (589.102 bytes,
sha256 `d228f16b…b6bc55a`). Portão de compilação FECHADO.

## 19. v6.13 — T1 de 13 passos e o runtime

| item | estado |
|---|---|
| S1 | `docs/T1.md` reescrito: 13 passos, sem `SecStaticCode`, aceitação congelada; parser Mach-O próprio e cron Python independente |
| S2 | `TunnelMonitor` por `getifaddrs` (`utun*`), zero chamadas a `NEVPNManager` |
| S3 | `docs/T1-ios26.md`: segunda execução em iOS 26; falhou → sandbox bloqueado naquela versão e tier em fila manual |
| S4 | upload do JSONL vira `SKIP` quando a rede/endpoint falha; arquivo fica em Documents |
| S5 | `setup-swift` 6.4.3 no job do motor |
| S6 | confirmado: `server/data/pesos.json` está no `.gitignore` e **não** está no repo; só `pesos.example.json` |
| S7 | Sideloadly 0.60.0: sha256 `1cce6847671dc...72acfeb1` (64 hex em `docs/T1.md`), origem `https://sideloadly.io/SideloadlySetup64.exe` |
| S8 | `docs/T1.md` avisa que `perfil_vencendo` (0,15, contexto) não é falha do T1 |

## 20. Pesquisa de ameaças (v6.13.1)

Mapa completo em `docs/AMEACAS.md`: 10 mecanismos de injeção no processo, 7 fora dele,
4 de rede e 4 do jogo, com versões iOS e o probe que cobre cada um.

**Buracos confirmados, em ordem de custo/benefício:**

1. `UnityFramework.framework` sem faixas — patch de il2cpp passa hoje.
2. Nenhuma comparação memória × disco — iGameGod/kfd patcham em memória e a assinatura
   do arquivo continua intacta.
3. Sem TLS pinning — MITM do nosso API pode falsear heartbeat/probes.
4. Sem allowlist de imagens dyld — dylib injetada por TrollFools não aparece.
5. Sem detecção de TrollStore/iGameGod.

Limites assumidos: câmera/segunda pessoa, HID fora do GameController e patch 100% em
memória não têm sinal de software confiável; para esses vale comportamento + gravação.

## 21. v6.14 — fechando os P0

| item | estado |
|---|---|
| UnityFramework | `unity_sha256` medido no app e comparado ao `unityframework_sha256` do manifesto; deriva `unity_divergente` (0,90, solo com risco alto) e `unity_ausente` (0,55) |
| TrollStore/iGameGod | `cheat_app_instalado` (0,80) por bundle id e `trollstore_presente` (0,70) por `apple-magnifier` |
| TLS pinning | `Pinning` com SPKI base64 em `FFGuardPins`; ativa só quando preenchido |
| Memória × disco do FF | **impossível** de dentro do sandbox: sem task_for_pid/kernel r/w o app não lê a memória do FF. Declarado como limite; file hash cobre patch em disco |
| dyld allowlist | já existia em `OwnIntegrity` (`imagem_fora_sistema`, `app_hookado`) |

Pesquisa nova registrada: `pymobiledevice3` espelha e controla iPhone de PC (iOS 17+;
toque no iOS 27+), iGameGod jailed exige IPA reinjetado, iGameGod JB é memória pura.

## 22. v6.15 — introspecção e matriz de capacidade

| item | estado |
|---|---|
| Q1 | REGULAMENTO §3-B.10 reescrito: leitura de memória depende do canal; onde existe, relê `__TEXT` e compara com disco; onde não, gravação + replay + estatística |
| Q2 | classe `introspecao` em `ios/GuardFF/Probes/Introspecao.swift`: camada 0 (csops/proc_pidinfo), camada 1 (task_for_pid + 16 KB), camada 2 (opt-in, offsets fora do repo). Falha de camada nunca bloqueia |
| Q3 | `origem_guard` detectado por entitlement `platform-application` (trollstore), mobileprovision (sideload) ou ausência (appstore) |
| Q4 | `server/data/darksword.json` gitignored; falha/panic tira a camada 2; panic antes do minuto 3 cai no G3 |
| Q5 | `docs/T12.md` com faixas A–D, calls, errno, 30 aberturas e pesos **0** até medir |
| Q6 | `capacidade_memoria` na partida e no caso de prova |

Nenhum peso novo até o T12 fechar: os probes de introspecção são gravados e não pontuam.








## 23. v6.16 — prova de leitura, guard e concorrência

| item | estado |
|---|---|
| desafio de offset | `POST /api/desafio` sorteia faixa do manifesto; `POST /api/desafio/responder` compara sha256; preflight exige desafio respondido em 5 min |
| integridade do guard | `guard_cdhash` no heartbeat; preflight bloqueia se `FFGUARD_GUARD_CDHASHES` estiver setado e o hash não bater |
| concorrência | `/match/start` recusa jogador já em partida aberta (`concorrente`) |
| testes | API 13/13 com desafio no helper; motor 40/40 |
| pesquisa | palera1n (checkm8 A8–A11, iOS 15+), TrollStore ≤17.0, Dopamine A12/A13 ≤18.7.1 e 26.0.x; pymobiledevice3 controla tela de PC |

Pendente de bancada: T12 (introspecção) e T1 (13 passos) seguem na fila; pesos novos de
introspecção continuam 0.

## 24. v6.17 — sombra, kill switch, auditoria e aparelho

| item | estado |
|---|---|
| modo sombra | probe_config no banco: sombra=1 remove o probe do mapa de pesos sem deploy; tivo=0 desliga de vez |
| kill switch | POST /admin/api/probes/{id} com {sombra, ativo, peso}; leitura em GET /admin/api/probes |
| auditoria | tabela uditoria + _auditar(); suspensão e mudança de probe já registram usuário, ação, alvo, IP e hora; leitura em GET /admin/api/auditoria |
| aparelho concorrente | preflight recusa quando o mesmo jogador tem heartbeat de dois device_id em 120 s; peso parelho_concorrente 0,75 para uso futuro |
| testes | motor 42/42 (sombra e kill switch cobertos), API 13/13 |

## 25. Pesquisa 2 — práticas de BattlEye/ACE/Vanguard e o que adotar

Registro completo em docs/PESQUISA-2.md. Destaques:

- BattlEye: varredura dinâmica controlada pelo backend → adotar plano de amostragem por
  partida e cadência de desafio no heartbeat.
- ACE: anti-debug, anti-VM, speed changer, proteção de recursos → P_TRACED contínuo,
  duração × relógio, integridade de assets do Unity.
- Project Zero 2026: descoberta acelerada por LLM encurta o ciclo de 0-day → kill
  switch/sombra já existentes e telemetria de gameplay passam a ser obrigatórios.
- Continua impossível: memória sem canal (sandbox), câmera/segunda pessoa, HID fora do
  GameController e atestação sem conta paga.

Próximo: v6.18 (amostragem do servidor, desafio no heartbeat, P_TRACED contínuo,
duração × relógio).

## 26. v6.19 — canário, métrica por probe e auto-sombra

| item | estado |
|---|---|
| coorte canário | probe_config.coorte (0–100); o bucket vem de sha256(match_id) % 100; probe só pontua no percentual escolhido |
| métrica por probe | GET /admin/api/metricas: bans distintos, reversões de apelação aceitas e taxa por probe |
| auto-sombra | POST /admin/api/appeal/{id} com estado ceita recalcula a taxa; probe com ≥5 bans e reversão >5% cai para sombra e vai para auditoria |
| testes | motor 42/42, API 13/13 |

## 27. v6.20 — recursos, VM e caso em HTML

| item | estado |
|---|---|
| recursos do Unity | app amostra até 40 arquivos de Data/ (nome + tamanho LE + 4 KB) e manda 
ecursos_sha256; cron faz o mesmo hash a partir do IPA; divergência → 
ecursos_divergentes 0,85 |
| anti-VM | m_assinatura (0,80): kern.hv_vmm_present, hw.model virtual/VMware/QEMU, corelliumd |
| caso em HTML | GET /caso/<id>/ver?k= renderiza linha do tempo e probes com sha256, sem baixar gzip |
| testes | motor 42/42, API 13/13, extract.py --autoteste ok |

## 28. v6.21 — bancada executável (T12 no app + calibração)

| item | estado |
|---|---|
| T12 no app | DiagnosticoT12.swift: roda camada 0/1 do FF, grava 	12-N.jsonl em Documents, envia para POST /diag/t12 (401 sem token; SKIP se fora do ar) |
| contador de abertura | Keychain 	12_abertura, incrementa a cada execução |
| endpoint | POST /diag/t12 (token) e GET /admin/api/t12 (admin) |
| calibração | server/tools/calibrar_t12.py: lê JSONL, calcula taxa das camadas e sugere peso/coorte; escreve pesos.calibrado.json (gitignored) |
| regras antes do dado | csops ≥95% → 0,80; task ≥95% → 0,95; 50–95% → 0,60 coorte 20; <50% → 0; panic → camada 2 off |
| doc | docs/BANCADA-T1-T12.md com o passo a passo no aparelho |

Instrução ao dj: T1 primeiro; depois T12 30 aberturas por faixa; mandar os JSONL; eu rodo
a calibração e aplico via probe_config com coorte.

## 29. v6.22 — correção A12/A13 e LiveContainer

| item | estado |
|---|---|
| risco por chip | A12 para em 18.7.1; 26.0.x só A13 (cfw.guide, 13/12/2026). Corrigido no Swift (Chip.swift) e no Python (
isco_alto) |
| LiveContainer | container_alternativo (0,85) quando o processo do FF existe e o bundle não está instalado; livecontainer_instalado (0,80) por bundle id |
| pesquisa | docs/PESQUISA-3.md: estado por chip, LiveContainer/TweakLoader, Coruna (23 vulns), JIT via StikDebug, hardware XIM/KMBox |
| testes | Swift 9/9, motor 42/42, API 13/13 |

## 30. v6.23 — Developer Mode, RWX no FF e catálogo de bundles no servidor

| item | estado |
|---|---|
| devmode_ativo | sinais best-effort (kern.developer_mode, /Developer, marcas em /private/var); peso 0,05, informativo |
| ff_regiao_rwx | camada 1 varre regiões do FF atrás de EXECUTE+WRITE; peso 0,75; só existe onde 	ask_for_pid funciona |
| bundles no servidor | tabela undles_proibidos + GET /api/bundles; app mescla com fallback local; undle_proibido 0,80 |
| admin | GET/POST/DELETE /admin/api/bundles com auditoria |
| testes | Swift 9/9, motor 42/42, API 13/13 |

## 31. Pesquisa 4 — literatura 2025/2026 e o que adotar

Registro completo em docs/PESQUISA-4.md. Achados que mudam desenho:

- Play Integrity (Android): veredito em três baldes (app/device/account) + hash do
  pedido. Vamos espelhar no /verdict.
- YAACS (arXiv 2607.04336): aimbot server-side com LSTM, FPR 0,97% — telemetria de
  resultado é o maior ganho restante (gated por decisão do dj).
- AntiCheatPT (2508.06348): transformer em gameplay, AUC 93%.
- Synopticon (2511.10992): consenso/voto reduz FP; encaixa no painel do árbitro.
- Vision-based (2103.10031): overlay/ESP no frame buffer; ReplayKit já grava.
- Dataset 2026 (2606.06013): inclui cheats de fluxo de rede — reforça nosso layer de
  rede (túnel/DoH).

Próximos: v6.24 (três baldes + request_hash), v6.25 (voto do árbitro/consenso),
v6.26 (frames da partida no caso de prova).

## 32. Pesquisa 5 — anti-cheat iOS comercial e injeções novas

Registro em docs/PESQUISA-5.md. Comparativo com iXGuard/Promon/Appdome:

- o que falta não é probe: é **hardening do guard** (anti-hook/anti-patch do nosso
  próprio código) e **atestação paga**;
- LiveContainer/TweakLoader/JIT e Coruna entram no catálogo de injeção;
- nosso trio cdhash + desafio + pinning é o equivalente gratuito do Promon Verify;
- roadmap: v6.24 RASP do guard + três baldes/request_hash; v6.25 consenso do árbitro;
  v6.26 frames; v6.27 hardening/obfuscação.

## 33. v6.24 — RASP do guard e veredito em três baldes

| item | estado |
|---|---|
| proprio_alterado | compara as primeiras 16 KB do nosso __TEXT em memória com o arquivo; peso 0,90 (assinatura) |
| baldes | /verdict devolve pp, device e ccount, cada um com estado e contagem (padrão Play Integrity) |
| request_hash | sha256 do corpo assinado no retorno do veredito, anti-replay de pedido |
| testes | motor 42/42, API 13/13 |

## 34. v6.25 — consenso do árbitro

| item | estado |
|---|---|
| votos | tabela otos (match, árbitro, voto, motivo); POST/GET /admin/api/partida/{id}/voto |
| consenso | 2 árbitros distintos com suspeito → estado suspeito e probe consenso_arbitro (0,60); 2 limpo → limpo (não desfaz ban) |
| painel | coluna de voto na aba Admissão, com prompt do nome do árbitro |
| teste | smoke: 1 voto pendente, 2 votos → suspeito, probe inserido |

## 35. v6.27 — hardening do build

| item | estado |
|---|---|
| strip | STRIP_INSTALLED_PRODUCT + COPY_PHASE_STRIP no projeto |
| otimização | SWIFT_OPTIMIZATION_LEVEL = -O; archive do CI em **Release** |
| RASP | já em v6.24: proprio_alterado (16 KB do __TEXT mem × disco) |
| pendente | ofuscação de nomes/strings (trabalho separado) e App Attest (pago) |

## 36. v6.28 — app iOS “instalável de verdade”

| item | estado |
|---|---|
| fontes | Archivo e JetBrains Mono embutidas (UIAppFonts, .custom nas telas) |
| ícone | AppIcon 1024 no asset catalog, gerado em pixel art ciano |
| strings | NSPhotoLibraryUsageDescription + AddUsage, display name, versão 1.1.0 (2) |
| Release | strip + -O + archive Release; IPA 695 KB com fontes e Assets.car |
| verificação | Info.plist do IPA contém UIAppFonts, CFBundleIcons e versão 1.1.0 |

Pesquisa: Choicy (configurador de tweaks por app) mostra que bypass de detecção é
trivial no JB; o que segura é probe de kernel (ork), cdhash e desafio de offset.

## 37. v7.0 — iniciar pelo Moon Guard e W.O. se fechar

| item | estado |
|---|---|
| abertura | botão INICIAR abre o Free Fire via `LSApplicationWorkspace.openApplicationWithBundleID:` |
| segundo plano | `UIBackgroundModes: audio` + AVAudioPlayer silencioso em loop mantém o guard vivo |
| W.O. | partida com `via_guard=1` perde por W.O. (`wo_guard_fechado`) após 90 s sem heartbeat |
| migração | `_migrar_colunas()` adiciona colunas novas em bancos antigos sem quebrar |
| instalação | marca corrigida para MOON GUARD na landing |
| versão | 1.3.0 |

## 38. Bloqueios atuais e próxima camada (13/12/2026)

Mapa completo em docs/BLOQUEIOS.md: 20 técnicas, 9 bloqueadas, 9 parciais, 2 sem
sinal de software (câmera/segunda pessoa e Coruna/kernel).

Pesquisa nova (IOSSecuritySuite/OWASP MASVS): falta RASP de hook — IMP de métodos
críticos, prólogo de função Swift, breakpoint BRK no nosso __TEXT, denySymbolHook e
Lockdown Mode como contexto.

Próximo: v7.1 RASP de hook (não depende de aparelho); v7.3 telemetria (gated);
v7.5 App Attest (pago); v7.6 pinning real.
