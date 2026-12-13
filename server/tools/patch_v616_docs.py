"""v6.16 — docs: desafio de offset, guard cdhash e concorrência."""
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent.parent

p = RAIZ / "docs/DETECCAO.md"
t = p.read_text(encoding="utf-8")
if "v6.16" not in t:
    t += '''
**v6.16 — prova de leitura e integridade do guard:**

| mecanismo | como funciona | probe |
|---|---|---|
| desafio de offset | servidor sorteia uma das 53 faixas do manifesto; app devolve sha256 assinado e o servidor compara com o manifesto | `desafio_divergente` (0,95) — pré-partida não abre sem desafio respondido |
| integridade do guard | app envia o cdhash do próprio binário no heartbeat; servidor compara com `FFGUARD_GUARD_CDHASHES` | `guard_alterado` (0,90) — bloqueia admissão |
| concorrência | mesmo jogador em duas partidas abertas | 409 `concorrente` (desligável em teste por `FFGUARD_CONCORRENCIA=0`) |
'''
p.write_text(t, encoding="utf-8")

p = RAIZ / "docs/PENDENCIAS.md"
t = p.read_text(encoding="utf-8")
if "## 23. v6.16" not in t:
    t += '''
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
'''
p.write_text(t, encoding="utf-8")

p = RAIZ / "docs/AMEACAS.md"
t = p.read_text(encoding="utf-8")
if "## 10. Atualização v6.16" not in t:
    t += '''
## 10. Atualização v6.16

- **palera1n / checkm8** (A8–A11, iOS 15+): bootrom, permanente; independe de versão.
  Contra: `fork_escapou`, `/var/jb`, entitlements, cdhash.
- **TrollStore** morre em 17.0 (CoreTrust multi-signer); **TrollFools** injeta dylib até
  ali. Acima de 17.0 o caminho é IPA reassinado (cdhash/unity pegam) ou kfd (memória).
- **Dopamine**: A8–A13 até 18.7.1 e 26.0–26.0.1; A14–A17 só até 17.3.1.
- **kfd**: physpuppet ≤16.4, smith ≤16.5.1, landa ≤17.0. KRKW sem jailbreak.
- **pymobiledevice3**: espelha e controla iPhone de PC (iOS 17+; toque no 27+). Vetor
  B1/B2: PC + captura + HID; sinal só por `tela_capturada`/USB/Developer Mode.
- **MDM/supervisão**: perfil de configuração pode instalar app e VPN; não injeta no FF,
  mas controla rede — coberto por `saida_fora_do_tunel`/`doh_publico`.
- **JIT/entitlements**: TrollStore permite entitlements que o App Store nega; sem
  `CS_PLATFORMIZED` não injeta em processo de sistema — o alvo é o FF, não o guard.

### Novos controles v6.16

- desafio de offset: prova que o app lê o arquivo do jogo **agora**, não um hash colado;
- cdhash do guard no heartbeat: hook no guard deixa de ser invisível;
- concorrência de conta: duas partidas simultâneas bloqueiam admissão.
'''
p.write_text(t, encoding="utf-8")

print("docs ok")
