# Bancada T1 → T12 → calibração (o que fazer no aparelho)

## 0. Build

- IPA: `dist/moonguard-unsigned.ipa` (sha256 no docs/T1.md).
- Reinstalar sempre que o hash mudar.
- Flags de diagnóstico: `DiagT1 = YES` e `DiagT12 = YES` no build de bancada.
- Token: `FFGuardDiagToken` preenchido com o mesmo `FFGUARD_DIAG_TOKEN` do servidor.

## 1. T1 — 13 passos

Aparelho A12/A13 limpo, iOS ≤ 18.7.1.

1. Free Fire instalado pela App Store e aberto uma vez.
2. Túnel desligado, sem cabo, guard instalado há > 1 h.
3. Guard → ⋯ → **Diagnóstico T1** → Executar.
4. Exportar o JSONL (Documents) e enviar para mim.
5. Fechar e reabrir 5× (passo 13 mede o cdhash em cada abertura).
6. No VPS: `ipatool` baixa o mesmo build e o cron calcula o cdhash.

Aceitação: 13/13 · 53/53 · 0 zeradas · <2000 ms · 5/5 · igual ao cron.
`perfil_vencendo` pode aparecer: contexto 0,15, não é falha.

## 2. T12 — introspecção, 4 faixas

Faixas: A 16.0–16.6.1 · B 16.7–17.3.1 · C 17.4–18.7.1 · D 26.0–26.0.1 (A12/A13).

Para cada faixa:

1. Abrir o Free Fire e deixá-lo em segundo plano (o processo precisa existir).
2. Guard → ⋯ → **Diagnóstico T12** → Executar.
3. Fechar o guard e repetir **30 vezes** (cada execução grava `t12-N.jsonl`).
4. Enviar os 30 arquivos (ou o upload automático se o endpoint estiver no ar).

O que cada abertura registra: pid do FF, camada 0 (`csops` CDHASH/PIDOFFSET/
ENTITLEMENTS, `proc_pidinfo` fds/regiões/nome), camada 1 (`task_for_pid`, leitura de
16 KB e comparação com disco), capacidade final, errno e duração.

Panic: anotar em qual abertura e em qual faixa. Panic antes do minuto 3 de partida cai
no G3 (reinicio_obrigatorio); panic na bancada só desliga a camada 2 naquela faixa.

## 3. Calibração

```bash
python server/tools/calibrar_t12.py t12-*.jsonl --panics 0
```

Regras (escritas antes do dado):

| resultado | peso sugerido |
|---|---|
| camada 0 ok ≥ 95% | `patch_em_disco` 0,80 |
| camada 0 < 95% | 0 (não pontua) |
| `task_for_pid` ok ≥ 95% | `memoria_patchada` 0,95 |
| 50–95% | 0,60 com coorte 20% |
| < 50% | 0 |
| qualquer panic | camada 2 desligada na faixa |

A ferramenta escreve `server/data/pesos.calibrado.json` e imprime a tabela. Aplicar é
humano: copiar para `pesos.json` (fora do repo) ou usar `probe_config` com coorte.

## 4. Ordem

T1 primeiro. T12 depois, faixa por faixa. Só então os pesos de introspecção saem de 0.
