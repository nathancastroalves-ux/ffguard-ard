# Pesquisa 5 — anti-cheat iOS comercial e novas injeções (13/12/2026)

## Fontes novas

- Guardsquare iXGuard (RASP + code hardening + app attestation):
  https://www.guardsquare.com/ixguard
- Promon Shield/Verify + biblioteca de vetores de ataque:
  https://promon.io/products/shield-mobile · https://promon.io/mobile-attack-vector-library
- Appdome anti-cheat / anti-injection / anti-modding:
  https://www.appdome.com/mobile-cheat-prevention/
  https://www.appdome.com/mobile-cheat-prevention/stop-mobile-injection-attacks/
- LiveContainer (injeção sem instalar): https://github.com/LiveContainer/LiveContainer
- Coruna (23 vulns): https://cloud.google.com/blog/topics/threat-intelligence/coruna-powerful-ios-exploit-kit
- Literatura: AntiCheatPT 2508.06348 · YAACS 2607.04336 · Synopticon 2511.10992 ·
  vision-based 2103.10031 · dataset 2606.06013.

## 1. O que os SDKs comerciais de iOS entregam

| capacidade | iXGuard | Promon | Appdome | nós |
|---|---|---|---|---|
| ofuscação/hardening de código | sim | sim | sim | não |
| RASP (auto-integridade em runtime) | sim | sim | sim | parcial (`texto_gravavel`, RWX, P_TRACED) |
| anti-hook de funções do próprio app | sim | sim | sim | **não** |
| anti-debug contínuo | sim | sim | sim | sim (heartbeat `traced`) |
| anti-injeção/dylib | sim | sim | sim | parcial (imagens do nosso processo) |
| atestação de app na API | sim | Verify | sim | cdhash + desafio + pinning |
| jailbreak/root detection | sim | sim | sim | sim (camada B) |
| telemetria de risco/ameaça | parcial | Insight | ThreatScope | métricas por probe |
| proteção de memória do jogo | não (app do cliente) | não | não | camada 1 (T12) |

Conclusão: não falta "um probe"; falta **hardening do nosso binário** e **RASP de
verdade** (anti-hook/anti-patch no próprio guard), além da atestação paga.

## 2. Injeção — catálogo atualizado

Dentro do processo do jogo:
1. tweak dylib em jailbreak (ElleKit/Substrate, Dopamine/palera1n).
2. TrollStore + TrollFools/Patched-TS-App (insert_dylib + ChOma, ≤17.0).
3. IPA repack (iOSGods/ESIGN/Feather/Scarlet/Sideloadly com dylib).
4. LiveContainer + TweakLoader: app não instalado, Mach-O vira `MH_DYLIB`, tweaks
   carregados; com JIT, codesign é ignorado.
5. Frida (server no JB ou gadget embutido).
6. LLDB/debugserver com `get-task-allow`.
7. editor de memória (iGameGod/iGG) — arquivo intacto.
8. kfd/DarkSword (KRKW sem JB) — patch puro em memória.
9. MacDirtyCow (15.0–16.1.2), Fugu15 (15.0–15.4.1), Coruna (kit com 23 vulns).

Fora do processo: câmera/segunda pessoa, HID externo (KMBox/XIM), capture card,
stream remoto, boosting.

## 3. O que isso ensina para o nosso desenho

1. **Hardening do guard**: sem ofuscação e sem anti-hook do nosso próprio código, um
   atacante com JB pode desligar probes antes de mentir. Mitigação gratuita: comparar
   páginas do nosso `__TEXT` em memória com o disco (RASP mínimo) e checar prólogos de
   funções críticas.
2. **Atestação barata**: o trio cdhash + desafio de offset + pinning é o nosso "Verify";
   falta `request_hash` no veredito (anti-replay de pedido).
3. **LiveContainer muda o jogo**: FF sem bundle instalado; nosso `container_alternativo`
   já cobre, mas a lista de bundles precisa ser server-side (feito) e atualizada.
4. **JIT é sinal**: JIT habilitado no host (StikDebug) aumenta a superfície; `devmode_ativo`
   + `ff_regiao_rwx` são os sinais disponíveis.
5. **Memória do jogo**: só onde há canal (T12 decide). Fora isso, comportamento.

## 4. Roadmap revisado (sem VPS)

- **v6.24 — RASP do guard + veredito em três baldes.** páginas do nosso `__TEXT`
  memória × disco; prologo de funções críticas; `app/device/account` + `request_hash`.
- **v6.25 — consenso do árbitro** (Synopticon): voto explícito, agregação por jogador e
  probe, alimentando auto-sombra.
- **v6.26 — frames da partida** (ReplayKit) + caso de prova visual.
- **v6.27 — hardening**: strip de símbolos, strings sensíveis fora do binário, checagem
  de assinatura do próprio bundle em runtime.

## 5. Limites que continuam

- Sem conta paga: sem App Attest (atestação criptográfica real).
- Sem kernel exploit embarcado: memória do FF só via entitlement/TrollStore/kfd.
- Câmera/segunda pessoa e HID fora do GameController: só comportamento + gravação.
