"""Gera link de instalação (itms-services), manifest OTA e source do AltStore.

Uso:
  python server/tools/gen_ota.py --ipa-url https://.../MoonGuard.ipa \
      --signed-ipa-url https://.../GuardFF-signed.ipa \
      --bundle-id br.org.moonguard.app --version 1.1.0 \
      --out install
"""
from __future__ import annotations

import argparse
import base64
import json
from pathlib import Path


MANIFEST = """<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN"
 "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0">
<dict>
  <key>items</key>
  <array>
    <dict>
      <key>assets</key>
      <array>
        <dict>
          <key>kind</key><string>software-package</string>
          <key>url</key><string>{ipa}</string>
        </dict>
        <dict>
          <key>kind</key><string>display-image</string>
          <key>url</key><string>{icone}</string>
        </dict>
        <dict>
          <key>kind</key><string>full-size-image</string>
          <key>url</key><string>{icone}</string>
        </dict>
      </array>
      <key>metadata</key>
      <dict>
        <key>bundle-identifier</key><string>{bundle}</string>
        <key>bundle-version</key><string>{versao}</string>
        <key>kind</key><string>software</string>
        <key>title</key><string>{titulo}</string>
      </dict>
    </dict>
  </array>
</dict>
</plist>
"""


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--ipa-url", required=True,
                        help="URL pública do IPA NÃO assinado (release asset)")
    parser.add_argument("--signed-ipa-url", default="",
                        help="URL do IPA assinado (empresa/ad hoc) para o botão de um toque")
    parser.add_argument("--bundle-id", default="br.org.moonguard.app")
    parser.add_argument("--version", default="1.3.0")
    parser.add_argument("--title", default="Moon Guard")
    parser.add_argument("--out", default="install")
    parser.add_argument("--base-url", default="",
                        help="URL onde o install/ será servido (ex.: https://user.github.io/repo)")
    args = parser.parse_args()

    destino = Path(args.out)
    destino.mkdir(parents=True, exist_ok=True)

    icone = (args.base_url.rstrip("/") + "/icon-1024.png") if args.base_url else "icon-1024.png"

    # manifest OTA (só funciona com IPA assinado)
    manifest_url = (args.base_url.rstrip("/") + "/manifest.plist") if args.base_url else "manifest.plist"
    if args.signed_ipa_url:
        (destino / "manifest.plist").write_text(
            MANIFEST.format(ipa=args.signed_ipa_url, icone=icone, bundle=args.bundle_id,
                            versao=args.version, titulo=args.title),
            encoding="utf-8",
        )
        ota = ("itms-services://?action=download-manifest&url="
               + base64.b64encode(manifest_url.encode()).decode())
    else:
        ota = ""

    # TrollStore: instala o IPA (não assinado) direto em iOS ≤ 17.0
    troll = "apple-magnifier://install?url=" + args.ipa_url

    # AltStore/SideStore source (instala/sinaliza com a conta do usuário)
    source = {
        "name": "Moon Guard",
        "identifier": "br.org.moonguard.source",
        "apps": [{
            "name": args.title,
            "bundleIdentifier": args.bundle_id,
            "developerName": "Moon Guard",
            "version": args.version,
            "versionDate": "2026-12-14",
            "downloadURL": args.ipa_url,
            "size": 0,
            "localizedDescription": "Anti-cheat da org: admissão, túnil e prova de integridade.",
            "iconURL": icone,
        }],
    }
    (destino / "source.json").write_text(json.dumps(source, indent=2, ensure_ascii=False),
                                        encoding="utf-8")
    alt = ("altstore://install?url=" + args.base_url.rstrip("/") + "/source.json") \
        if args.base_url else "https://altstore.io/"

    # preenche a landing
    modelo = destino / "template.html"
    origem = modelo if modelo.exists() else destino / "index.html"
    pagina = origem.read_text(encoding="utf-8")
    pagina = pagina.replace("__IPA_URL__", args.ipa_url)
    pagina = pagina.replace("__OTA_URL__", ota)
    pagina = pagina.replace("__TROLL_URL__", troll)
    pagina = pagina.replace("__ALT_URL__", alt)
    (destino / "index.html").write_text(pagina, encoding="utf-8")

    print("ota      :", ota or "(sem IPA assinado)")
    print("trollstore:", troll[:120] + "…")
    print("altstore :", alt)
    print("arquivos :", destino)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
