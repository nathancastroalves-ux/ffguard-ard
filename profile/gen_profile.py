#!/usr/bin/env python3
"""Gerador de .mobileconfig do Guard FF — Web Clip + IKEv2 + DNS over HTTPS.

Um perfil por jogador: ícone na home, túnel que sobe sozinho (OnDemand incondicional)
e resolver DoH do VPS. A PSK é única por jogador; o LocalIdentifier é o UUID dele,
que é como o strongSwan casa o segredo.

Uso:
  python3 gen_profile.py --jogadores jogadores.csv --url https://ffguard.org.br \
      --vps 203.0.113.10 --dns dns.ffguard.org.br --saida ./perfis

CSV: nome,id,discord_webhook   (id = uuid4 do jogador)
"""
from __future__ import annotations

import argparse
import base64
import csv
import plistlib
import secrets
import sys
import uuid
from pathlib import Path

APP_ID = "br.org.ffguard"

WEB_CLIP = "com.apple.webClip.managed"
VPN = "com.apple.vpn.managed"
DNS = "com.apple.dnsSettings.managed"


def uid() -> str:
    return str(uuid.uuid4()).upper()


def payload_webclip(url: str, rotulo: str, icone: bytes) -> dict:
    return {
        "PayloadType": WEB_CLIP,
        "PayloadVersion": 1,
        "PayloadIdentifier": f"{APP_ID}.webclip",
        "PayloadUUID": uid(),
        "PayloadDisplayName": rotulo,
        "PayloadDescription": "Atalho de tela inicial do Guard FF",
        "URL": url,
        "Label": rotulo,
        "FullScreen": True,
        "IsRemovable": True,
        "Precomposed": False,
        "IgnoreManifestScope": True,
        "Icon": icone,
    }


def payload_vpn(vps: str, local_id: str, psk: bytes, fqdn: str) -> dict:
    return {
        "PayloadType": VPN,
        "PayloadVersion": 1,
        "PayloadIdentifier": f"{APP_ID}.vpn",
        "PayloadUUID": uid(),
        "PayloadDisplayName": "Guard FF — Túnel",
        "PayloadDescription": "Túnel obrigatório. Sem ele o jogo não tem rede.",
        "UserDefinedName": "Guard FF",
        "VPNType": "IKEv2",
        "VPNSubType": "",
        "OverridePrimary": 1,
        "IncludeAllNetworks": True,
        # 1 (padrão) cega o proxy local: com ele ligado, tráfego para 192.168.x sai
        # fora do túnel e a regra `destino_privado` nunca vê nada.
        "ExcludeLocalNetworks": False,
        "ExcludeAPNs": False,
        # Serviços celulares (VoLTE/Wi-Fi Calling) fora do túnel abrem rota paralela.
        "ExcludeCellularServices": True,
        "DisconnectOnSleep": False,
        "OnDemandEnabled": 1,
        "OnDemandRules": [{"Action": "Connect"}],
        "IKEv2": {
            "RemoteAddress": vps,
            "RemoteIdentifier": fqdn,
            "LocalIdentifier": local_id,
            "AuthenticationMethod": "SharedSecret",
            "SharedSecret": psk,
            "EnablePFS": True,
            "DisableRedirect": True,
            "DisableMOBIKE": False,
            "DeadPeerDetectionRate": "Medium",
            "ExtendedAuthEnabled": False,
            "NoDHCP": False,
            "UseConfigurationAttributeInternalIPSubnet": False,
            "IKESecurityAssociationParameters": {
                "EncryptionAlgorithm": "AES-256",
                "IntegrityAlgorithm": "SHA2-256",
                "DiffieHellmanGroup": 14,
                "LifetimeInMinutes": 1440,
            },
            "ChildSecurityAssociationParameters": {
                "EncryptionAlgorithm": "AES-256",
                "IntegrityAlgorithm": "SHA2-256",
                "DiffieHellmanGroup": 14,
                "LifetimeInMinutes": 60,
            },
        },
    }


def payload_dns(dns_host: str, vps: str) -> dict:
    return {
        "PayloadType": DNS,
        "PayloadVersion": 1,
        "PayloadIdentifier": f"{APP_ID}.dns",
        "PayloadUUID": uid(),
        "PayloadDisplayName": "Guard FF — DNS",
        "PayloadDescription": "Resolver DoT do Guard FF",
        "DNSSettings": {
            "DNSProtocol": "TLS",
            "ServerName": dns_host,
            "ServerAddresses": [vps],
        },
    }


def perfil(nome: str, player_id: str, url: str, vps: str, dns_host: str,
           icone: bytes, psk: bytes | None = None) -> tuple[dict, bytes]:
    if psk is None:
        psk = secrets.token_bytes(32)
    corpo = {
        "PayloadType": "Configuration",
        "PayloadVersion": 1,
        "PayloadIdentifier": f"{APP_ID}.perfil.{player_id}",
        "PayloadUUID": uid(),
        "PayloadDisplayName": f"Guard FF — {nome}",
        "PayloadDescription": (
            "Instala o Guard FF. O túnel sobe sozinho e é obrigatório para apostar. "
            "Não remova: sem ele a partida não inicia."
        ),
        "PayloadOrganization": "Guard FF",
        "PayloadScope": "User",
        "PayloadRemovalDisallowed": False,
        "ConsentText": {
            "Default": (
                "O Guard FF mede integridade do aparelho e do jogo, e a rede da "
                "partida. Não lê conversas, fotos nem teclado. Ao instalar você "
                "aceita o regulamento da org."
            )
        },
        "PayloadContent": [
            payload_webclip(url, "Guard FF", icone),
            payload_vpn(vps, player_id, psk, dns_host),
            payload_dns(dns_host, vps),
        ],
    }
    return corpo, psk


def normalizar_psk(valor: str | None) -> bytes | None:
    """Aceita base64 de 32 bytes (gen_players.py) ou a própria string de 32 bytes."""
    if not valor:
        return None
    texto = valor.strip()
    try:
        bruto = base64.b64decode(texto, validate=True)
    except Exception:
        bruto = b""
    if len(bruto) == 32:
        return bruto
    if len(texto.encode()) == 32:
        return texto.encode()
    raise SystemExit(f"psk inválida no CSV (precisa de 32 bytes): {texto!r}")


def validar(caminho: Path) -> None:
    """Relê o perfil e confere que os três payloads existem e estão tipados."""
    with caminho.open("rb") as f:
        p = plistlib.load(f)
    tipos = [c["PayloadType"] for c in p["PayloadContent"]]
    assert tipos == [WEB_CLIP, VPN, DNS], tipos
    vpn = p["PayloadContent"][1]
    assert vpn["VPNType"] == "IKEv2"
    assert len(vpn["IKEv2"]["SharedSecret"]) == 32
    assert vpn["OnDemandRules"][0]["Action"] == "Connect"
    assert len(p["PayloadContent"][0]["Icon"]) > 1000


def html_indice(itens: list[tuple[str, str, str]]) -> str:
    linhas = "\n".join(
        f'      <li><a href="{arq}">{nome}</a>'
        f'<span class="id">{pid}</span></li>'
        for nome, pid, arq in itens
    )
    return f"""<!doctype html>
<html lang="pt-BR"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>Guard FF — perfis</title>
<style>
 body{{background:#0b0f14;color:#e8eef5;font:16px/1.5 -apple-system,system-ui,sans-serif;margin:0;padding:24px}}
 h1{{font-size:20px;font-weight:600;margin:0 0 4px}}
 p{{color:#8b9cb0;margin:0 0 24px}}
 ul{{list-style:none;padding:0;margin:0;max-width:520px}}
 li{{display:flex;justify-content:space-between;align-items:center;gap:12px;
     padding:14px 16px;margin-bottom:8px;background:#131a23;border:1px solid #1e2833;border-radius:12px}}
 a{{color:#35d07f;text-decoration:none;font-weight:600}}
 .id{{color:#5c6b7a;font-family:ui-monospace,Menlo,monospace;font-size:11px}}
</style></head><body>
  <h1>Guard FF</h1>
  <p>Toque no seu nome. O Safari vai baixar o perfil — depois abra Ajustes e instale.</p>
  <ul>
{linhas}
  </ul>
</body></html>
"""


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--jogadores", required=True)
    ap.add_argument("--url", required=True, help="URL da PWA")
    ap.add_argument("--vps", required=True, help="IP público do VPS")
    ap.add_argument("--dns", required=True, help="FQDN do DoH")
    ap.add_argument("--fqdn", default=None, help="RemoteIdentifier (default: --dns)")
    ap.add_argument("--saida", default="perfis")
    ap.add_argument("--icone", default=str(Path(__file__).with_name("icon-180.png")))
    args = ap.parse_args()

    icone_path = Path(args.icone)
    if not icone_path.exists():
        print("erro: icon-180.png ausente — rode make_icon.py primeiro", file=sys.stderr)
        return 2
    icone = icone_path.read_bytes()
    fqdn = args.fqdn or args.dns

    saida = Path(args.saida)
    saida.mkdir(parents=True, exist_ok=True)

    itens = []
    with open(args.jogadores, newline="", encoding="utf-8-sig") as f:
        for linha in csv.DictReader(f):
            nome = linha["nome"].strip()
            pid = linha["id"].strip()
            psk_b64 = (linha.get("psk") or "").strip()
            psk = normalizar_psk(psk_b64)
            corpo, psk = perfil(nome, pid, args.url, args.vps, args.dns, icone, psk)
            arq = f"{pid}.mobileconfig"
            destino = saida / arq
            with destino.open("wb") as out:
                plistlib.dump(corpo, out, fmt=plistlib.FMT_XML, sort_keys=False)
            validar(destino)
            (saida / f"{pid}.psk").write_text(
                base64.b64encode(psk).decode() + "\n", encoding="utf-8"
            )
            print(f"ok {nome}: {destino} ({destino.stat().st_size} bytes)")
            itens.append((nome, pid, arq))

    (saida / "index.html").write_text(html_indice(itens), encoding="utf-8")
    print(f"ok índice: {saida / 'index.html'} — {len(itens)} jogadores")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
