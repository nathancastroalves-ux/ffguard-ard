# Instalação — link de um toque

Página: **https://nathancastroalves-ux.github.io/moonguard/** (GitHub Pages, HTTPS grátis)
IPA: https://github.com/nathancastroalves-ux/moonguard/releases/download/v1.2.0/moonguard-unsigned.ipa

## Matriz real (o que cada iOS aceita)

| caminho | iOS | precisa | um toque? |
|---|---|---|---|
| **TrollStore** (`apple-magnifier://install?url=`) | 14.0–17.0 | TrollStore instalado (exploit CoreTrust) | **sim**, assina sozinho |
| **OTA itms-services** | qualquer | IPA assinado com certificado **empresa** (US$299/ano) ou **ad hoc** com UDID (US$99/ano) | **sim** |
| **AltStore / SideStore** | 14+ | AltStore instalado (AltServer uma vez, ou SideStore com pairing) | 2 toques; assina com Apple ID grátis |
| **Sideloadly** | 14+ | PC Windows/Mac + cabo | não (PC) |
| App Store / TestFlight | qualquer | conta paga US$99 + revisão (público) | sim, mas pago |

**Não existe link de um toque para IPA não assinado fora do TrollStore.** iOS recusa
instalar binário sem assinatura válida — é o Secure Boot + AMFI. Casa de aposta paga
certificado empresarial (ou usa App Store/TestFlight).

## O que já está pronto

- `install/index.html` — landing com detecção de iOS e botões (TrollStore, AltStore,
  Sideloadly e o botão OTA, que aparece só quando existe IPA assinado).
- `install/source.json` — fonte de AltStore/SideStore.
- `install/manifest.plist` — gerado quando você tiver IPA assinado.
- `server/tools/gen_ota.py` — gera manifest + link `itms-services` + preenche a landing.
- Workflow `pages` publica `install/` em GitHub Pages a cada push.
- IPA publicado como release asset (GitHub Releases, HTTPS).

## Quando tiver certificado (o link de um toque de verdade)

```bash
python server/tools/gen_ota.py \
  --ipa-url https://.../moonguard-unsigned.ipa \
  --signed-ipa-url https://.../GuardFF-signed.ipa \
  --bundle-id br.org.moonguard.app --version 1.2.0 \
  --base-url https://SEU-DOMINIO/install --out install
git add install && git commit -m "ota: IPA assinado" && git push
```

O botão "Instalar agora (um toque)" aparece sozinho na página; o link é
`itms-services://?action=download-manifest&url=<manifest.plist em base64>`.

## Caminho gratuito recomendado hoje (R$ 0)

1. iOS ≤ 17.0: instalar TrollStore uma vez (exploit) → o botão do site instala o IPA
   em um toque, sem computador, e não expira.
2. iOS ≥ 17.1: AltStore/SideStore (assinatura grátis, renova a cada 7 dias) ou
   Sideloadly via PC.
3. Quando houver receita: certificado ad hoc (US$99) para 100 aparelhos com
   `itms-services`, ou empresa (US$299) para link aberto.

## Aviso operacional

Assinatura grátis expira em 7 dias e renova **fora da partida**. Se expirar durante o
jogo, a partida vira `sem_amostra_final`, não W.O.
