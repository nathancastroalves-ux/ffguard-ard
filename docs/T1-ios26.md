# T1 em iOS 26 — segunda execução

## Estado: não executado (depende do T1 em A12/A13 passar primeiro)

## Regra (v6.13, S3)

1. Primeiro o A12/A13 em iOS ≤ 18.7.1. Sem esse verde, não há segundo aparelho.
2. Depois qualquer aparelho em iOS 26, mesma sequência de 13 passos.
3. Se o iOS 26 falhar: o probe de sandbox fica **bloqueado nessa versão** e todo
   tier que rode iOS 26 vira **fila manual** até o conserto. Nada de W.O. por
   sandbox nessa versão.

## Registro

| data | aparelho | iOS | PASS | faixas | zeradas | ms | cdhash == cron | decisão |
|---|---|---|---|---|---|---|---|---|
|  |  |  |  |  |  |  |  |  |

JSONL: _(pendente)_
