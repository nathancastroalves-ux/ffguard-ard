"""App Attest (DeviceCheck) — verificação da attestation.

Opcional e desligado por padrão: o entitlement
`com.apple.developer.devicecheck.appattest-environment` exige conta Apple Developer
paga, o que quebra a regra de R$ 0. A identidade primária do produto é o binding
P-256 do Secure Enclave (`/api/registrar`).

Ligar quando a org tiver a conta: coloque a raiz em
`server/certs/Apple_App_Attest_Root_CA.pem` e envie o blob em `attest` no veredito.
"""
from __future__ import annotations

import base64
import hashlib
import os
from pathlib import Path

RAIZ = Path(__file__).with_name("certs") / "Apple_App_Attest_Root_CA.pem"
RP_ID = os.environ.get("FFGUARD_ATTEST_RP_ID", "98573T3W6L.br.org.ffguard.app")
OID_NONCE = "1.2.840.113635.100.8.2"


# --------------------------------------------------------------------------- CBOR
def cbor(dados: bytes, pos: int = 0):
    if pos >= len(dados):
        raise ValueError("cbor truncado")
    inicial = dados[pos]
    maior = inicial >> 5
    adicional = inicial & 0x1F
    pos += 1

    def ler_tamanho(adicional: int, pos: int) -> tuple[int, int]:
        if adicional < 24:
            return adicional, pos
        if adicional == 24:
            return dados[pos], pos + 1
        if adicional == 25:
            return int.from_bytes(dados[pos:pos + 2], "big"), pos + 2
        if adicional == 26:
            return int.from_bytes(dados[pos:pos + 4], "big"), pos + 4
        if adicional == 27:
            return int.from_bytes(dados[pos:pos + 8], "big"), pos + 8
        raise ValueError("cbor: tamanho longo não suportado")

    tamanho, pos = ler_tamanho(adicional, pos)
    if maior == 0:
        return tamanho, pos
    if maior == 1:
        return -1 - tamanho, pos
    if maior == 2:
        return dados[pos:pos + tamanho], pos + tamanho
    if maior == 3:
        return dados[pos:pos + tamanho].decode("utf-8", "replace"), pos + tamanho
    if maior == 4:
        itens = []
        for _ in range(tamanho):
            item, pos = cbor(dados, pos)
            itens.append(item)
        return itens, pos
    if maior == 5:
        mapa = {}
        for _ in range(tamanho):
            chave, pos = cbor(dados, pos)
            valor, pos = cbor(dados, pos)
            mapa[chave] = valor
        return mapa, pos
    if maior == 6:
        _, pos = cbor(dados, pos)
        return None, pos
    if maior == 7:
        return {20: False, 21: True, 22: None}.get(adicional), pos
    raise ValueError("cbor: tipo desconhecido")


# --------------------------------------------------------------------------- verificação
def _verificar_assinatura(cert, emissor) -> bool:
    from cryptography.hazmat.primitives import hashes
    from cryptography.hazmat.primitives.asymmetric import ec, padding, rsa

    chave = emissor.public_key()
    algoritmo = cert.signature_hash_algorithm
    if isinstance(chave, rsa.RSAPublicKey):
        chave.verify(cert.signature, cert.tbs_certificate_bytes, padding.PKCS1v15(), algoritmo)
        return True
    if isinstance(chave, ec.EllipticCurvePublicKey):
        chave.verify(cert.signature, cert.tbs_certificate_bytes, ec.ECDSA(algoritmo))
        return True
    return False


def verificar(blob_b64: str, client_data_hash: bytes) -> dict:
    """Devolve {"status": ok|invalida|indeterminado, ...}. Nunca levanta exceção."""
    if not RAIZ.exists():
        return {
            "status": "indeterminado",
            "motivo": "raiz Apple App Attest ausente em server/certs/",
        }
    try:
        from cryptography import x509
        from cryptography.x509.oid import ObjectIdentifier
    except Exception:
        return {"status": "indeterminado", "motivo": "cryptography indisponível"}

    try:
        bruto = base64.b64decode(blob_b64, validate=True)
        envelope, _ = cbor(bruto)
        if not isinstance(envelope, dict):
            raise ValueError("envelope não é mapa")
        if envelope.get("fmt") != "apple-appattest":
            raise ValueError("fmt inesperado")
        auth = envelope.get("authData")
        declaracao = envelope.get("attStmt") or {}
        cadeia = declaracao.get("x5c") or []
        if not isinstance(auth, (bytes, bytearray)) or len(auth) < 55 or not cadeia:
            raise ValueError("authData/x5c inválidos")

        rp_id_hash = bytes(auth[:32])
        contador = int.from_bytes(auth[33:37], "big")
        aaguid = bytes(auth[37:53])
        tamanho_cred = int.from_bytes(auth[53:55], "big")
        credencial = bytes(auth[55:55 + tamanho_cred])

        if rp_id_hash != hashlib.sha256(RP_ID.encode()).digest():
            raise ValueError("rpIdHash não corresponde ao app")

        certificados = [x509.load_der_x509_certificate(bytes(c)) for c in cadeia]
        certificado = certificados[0]

        nonce = hashlib.sha256(bytes(auth) + client_data_hash).digest()
        extensao = certificado.extensions.get_extension_for_oid(ObjectIdentifier(OID_NONCE))
        if nonce not in bytes(extensao.value.value):
            raise ValueError("nonce não confere com clientDataHash")

        from cryptography.hazmat.primitives.serialization import Encoding, PublicFormat

        chave_publica = certificado.public_key().public_bytes(
            Encoding.X962, PublicFormat.UncompressedPoint
        )
        if credencial[:32] != hashlib.sha256(chave_publica).digest():
            raise ValueError("credencial não corresponde à chave pública")

        for i in range(len(certificados) - 1):
            _verificar_assinatura(certificados[i], certificados[i + 1])

        raiz = x509.load_pem_x509_certificate(RAIZ.read_bytes())
        ultimo = certificados[-1]
        if ultimo.subject != raiz.subject:
            _verificar_assinatura(ultimo, raiz)

        return {
            "status": "ok",
            "contador": contador,
            "aaguid": aaguid.hex(),
            "credential_id": credencial.hex(),
            "certificados": len(certificados),
        }
    except Exception as erro:
        return {"status": "invalida", "motivo": str(erro)[:200]}
