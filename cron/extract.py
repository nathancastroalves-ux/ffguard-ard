#!/usr/bin/env python3
"""Extrai o manifesto de uma OB do Free Fire a partir do IPA oficial.

Produz: sha256 do binário, tamanho, cdhash (SHA-1 e SHA-256-20), SHA-256 do `__TEXT`
e N ranges com hash por range (desafio anti-forjaria). O cliente lê as faixas; o
servidor compara com o que está aqui.

Uso:
  python3 extract.py --ipa freefire.ipa --versao OB55 --saida manifesto.json
  python3 extract.py --autoteste
"""
from __future__ import annotations

import argparse
import hashlib
import io
import json
import plistlib
import random
import struct
import sys
import zipfile
from datetime import datetime, timezone
from pathlib import Path

MH_MAGIC_64 = 0xFEEDFACF
FAT_MAGIC = 0xCAFEBABE
LC_SEGMENT_64 = 0x19
LC_CODE_SIGNATURE = 0x1D
LC_UUID = 0x1B
LC_ENCRYPTION_INFO_64 = 0x2C
CSMAGIC_SUPERBLOB = 0xFADE0CC0
CSMAGIC_CODEDIRECTORY = 0xFADE0C02

TEAM_OFICIAL = "98573T3W6L"
BUNDLE_OFICIAL = "com.dts.freefireth"


class ErroMachO(Exception):
    pass


def fatiar(dados: bytes) -> list[bytes]:
    if len(dados) < 8:
        raise ErroMachO("arquivo curto")
    if struct.unpack(">I", dados[:4])[0] == FAT_MAGIC:
        quantidade = struct.unpack(">I", dados[4:8])[0]
        if quantidade > 8:
            raise ErroMachO("fat binary absurdo")
        fatias = []
        for i in range(quantidade):
            base = 8 + i * 20
            if base + 20 > len(dados):
                raise ErroMachO("tabela fat truncada")
            _, _, offset, tamanho, _ = struct.unpack(">IIIII", dados[base:base + 20])
            fatias.append(dados[offset:offset + tamanho])
        return [f for f in fatias if len(f) >= 32]
    return [dados]


def analisar(dados: bytes) -> dict:
    """Devolve __TEXT, localização da assinatura e a fatia thin correspondente."""
    for fatia in fatiar(dados):
        if struct.unpack("<I", fatia[:4])[0] != MH_MAGIC_64:
            continue
        ncmds = struct.unpack("<I", fatia[16:20])[0]
        pos = 32
        texto = None
        codesig = None
        uuid_alvo = None
        cryptid = None
        for _ in range(ncmds):
            if pos + 8 > len(fatia):
                raise ErroMachO("load commands truncados")
            cmd, cmdsize = struct.unpack("<II", fatia[pos:pos + 8])
            if cmdsize < 8:
                raise ErroMachO("cmdsize inválido")
            if cmd == LC_SEGMENT_64:
                nome = fatia[pos + 8:pos + 24].rstrip(b"\x00").decode("ascii", "replace")
                vmaddr, vmsize, fileoff, filesize = struct.unpack("<QQQQ", fatia[pos + 24:pos + 56])
                if nome == "__TEXT":
                    texto = (fileoff, filesize)
            elif cmd == LC_CODE_SIGNATURE:
                dataoff, datasize = struct.unpack("<II", fatia[pos + 8:pos + 16])
                codesig = (dataoff, datasize)
            elif cmd == LC_UUID and cmdsize >= 24:
                uuid_alvo = fatia[pos + 8:pos + 24].hex()
            elif cmd == LC_ENCRYPTION_INFO_64 and cmdsize >= 20:
                cryptid = struct.unpack("<I", fatia[pos + 16:pos + 20])[0]
            pos += cmdsize
        if texto is None:
            raise ErroMachO("sem segmento __TEXT")
        return {"dados": fatia, "texto": texto, "codesig": codesig,
                "uuid": uuid_alvo, "cryptid": cryptid}
    raise ErroMachO("nenhuma fatia arm64")


def cdhash(superblob: bytes) -> tuple[str | None, str | None]:
    """cdhash = hash do blob CodeDirectory, truncado em 20 bytes."""
    if len(superblob) < 12:
        return None, None
    if struct.unpack(">I", superblob[:4])[0] != CSMAGIC_SUPERBLOB:
        return None, None
    quantidade = struct.unpack(">I", superblob[8:12])[0]
    for i in range(quantidade):
        base = 12 + i * 8
        if base + 8 > len(superblob):
            return None, None
        _, deslocamento = struct.unpack(">II", superblob[base:base + 8])
        blob = superblob[deslocamento:]
        if len(blob) < 44 or struct.unpack(">I", blob[:4])[0] != CSMAGIC_CODEDIRECTORY:
            continue
        tamanho = struct.unpack(">I", blob[4:8])[0]
        blob = blob[:tamanho]
        tipo = blob[37]
        if tipo == 1:
            return hashlib.sha1(blob).hexdigest(), None
        if tipo == 2:
            return None, hashlib.sha256(blob).digest()[:20].hex()
        digest = hashlib.sha256(blob).digest()[:20].hex()
        return digest, digest
    return None, None


def gerar_ranges(dados: bytes, texto: tuple[int, int], quantidade: int = 50,
                 eof_quantidade: int = 8, semente: int = 20261212) -> tuple[list, list]:
    inicio, tamanho = texto
    fim = min(len(dados), inicio + tamanho)
    util = fim - inicio - 128
    if util < 8192:
        return [], []

    gerador = random.Random(semente)
    medida = 4096
    passo = max(medida * 2, util // max(1, quantidade))
    comuns: list[dict] = []
    for i in range(quantidade):
        base = inicio + 64 + i * passo
        if base + medida >= fim:
            break
        deslocamento = base + gerador.randint(0, max(0, passo - medida - 1))
        if deslocamento + medida > fim:
            break
        comuns.append({
            "idx": len(comuns),
            "offset": deslocamento,
            "length": medida,
            "sha256": hashlib.sha256(dados[deslocamento:deslocamento + medida]).hexdigest(),
            "eof_guard": False,
        })

    # Faixas no rabo do __TEXT: o binário oficial lê todas; um modado mais curto
    # devolve leitura parcial e o servidor marca `range_curto`.
    guardas: list[dict] = []
    faixa_inicio = max(inicio + 4096, fim - max(1, (fim - inicio) // 5))
    margem = max(1, (fim - faixa_inicio - 8192) // max(1, eof_quantidade))
    for i in range(eof_quantidade):
        deslocamento = faixa_inicio + i * margem + gerador.randint(0, max(0, margem - 1))
        if deslocamento + 8192 > len(dados):
            break
        guardas.append({
            "idx": quantidade + len(guardas),
            "offset": deslocamento,
            "length": 8192,
            "sha256": hashlib.sha256(dados[deslocamento:deslocamento + 8192]).hexdigest(),
            "eof_guard": True,
        })
    return comuns, guardas


def manifesto_de_ipa(caminho: Path, versao: str, team: str) -> dict:
    with zipfile.ZipFile(caminho) as pacote:
        nomes = pacote.namelist()
        info_nome = next((n for n in nomes if n.endswith(".app/Info.plist")), None)
        if not info_nome:
            raise ErroMachO("IPA sem Info.plist")
        prefixo = info_nome[: -len("Info.plist")]
        info = plistlib.loads(pacote.read(info_nome))
        executavel = info.get("CFBundleExecutable")
        bundle = info.get("CFBundleIdentifier", BUNDLE_OFICIAL)
        if not executavel:
            raise ErroMachO("Info.plist sem CFBundleExecutable")
        binario = pacote.read(prefixo + executavel)

    dados = analisar(binario)
    texto = dados["texto"]
    corpo = dados["dados"]
    sha1, sha256_20 = (None, None)
    if dados["codesig"]:
        inicio, tamanho = dados["codesig"]
        sha1, sha256_20 = cdhash(corpo[inicio:inicio + tamanho])

    inicio_texto, tamanho_texto = texto
    fatia_texto = corpo[inicio_texto:inicio_texto + tamanho_texto]
    ranges, eof_ranges = gerar_ranges(corpo, texto)

    unidade = None
    cryptid_unidade = None
    try:
        with zipfile.ZipFile(caminho) as pacote:
            alvo = next((n for n in pacote.namelist()
                         if n.endswith("Frameworks/UnityFramework.framework/UnityFramework")), None)
            if alvo:
                bruto_unidade = pacote.read(alvo)
                unidade = hashlib.sha256(bruto_unidade).hexdigest()
                try:
                    cryptid_unidade = analisar(bruto_unidade).get("cryptid")
                except ErroMachO:
                    cryptid_unidade = None
    except Exception:
        pass

    recursos = None
    try:
        import hashlib as _h
        import struct as _s
        with zipfile.ZipFile(caminho) as pacote:
            prefixo_data = prefixo + "Data/"
            nomes = [n for n in pacote.namelist()
                     if n.startswith(prefixo_data) and not n.endswith("/")]
            itens = []
            for nome in nomes[:40]:
                info = pacote.getinfo(nome)
                with pacote.open(nome) as arquivo:
                    cabeca = arquivo.read(4096)
                itens.append((nome[len(prefixo_data):], info.file_size, cabeca))
            if itens:
                h = _h.sha256()
                for rel, tamanho, cabeca in sorted(itens, key=lambda x: x[0]):
                    h.update(rel.encode())
                    h.update(_s.pack("<Q", tamanho))
                    h.update(cabeca)
                recursos = h.hexdigest()
    except Exception:
        recursos = None

    return {
        "versao": versao,
        "app_version": info.get("CFBundleShortVersionString"),
        "bundle": bundle,
        "team": team,
        "cdhash_sha1": sha1,
        "cdhash_sha256_20": sha256_20,
        "uuid": dados.get("uuid"),
        "cryptid": dados.get("cryptid"),
        "unityframework_sha256": unidade,
        "recursos_sha256": recursos,
        "cryptid_unity": cryptid_unidade,
        "text_sha256": hashlib.sha256(fatia_texto).hexdigest(),
        "text_fileoff": inicio_texto,
        "sha256": hashlib.sha256(corpo).hexdigest(),
        "tamanho": len(corpo),
        "ranges": ranges,
        "eof_ranges": eof_ranges,
        "origem": "ipatool",
        "atualizado_em": datetime.now(timezone.utc).isoformat(timespec="seconds"),
    }


# --------------------------------------------------------------------------- autoteste
def _fixture() -> bytes:
    """Mach-O arm64 sintético com __TEXT de 8 KB e CodeDirectory SHA-256."""
    recheio = bytes((i * 7 + 13) & 0xFF for i in range(0x80000))

    cd = bytearray(0x100)
    struct.pack_into(">I", cd, 0, CSMAGIC_CODEDIRECTORY)
    struct.pack_into(">I", cd, 4, len(cd))
    struct.pack_into(">I", cd, 8, 0x20400)
    cd[36] = 32
    cd[37] = 2
    superblob = (struct.pack(">III", CSMAGIC_SUPERBLOB, 20 + len(cd), 1)
                 + struct.pack(">II", 0, 20) + bytes(cd))

    cabecalho = struct.pack("<IIIIIIII", MH_MAGIC_64, 0x0100000C, 0, 2, 2, 88, 0, 0)
    tamanho_texto = 0x400 + len(recheio)
    seg = struct.pack("<II16sQQQQiiII", LC_SEGMENT_64, 72, b"__TEXT" + b"\x00" * 10,
                      0x100000000, tamanho_texto, 0, tamanho_texto, 5, 5, 0, 0)
    cs = struct.pack("<IIII", LC_CODE_SIGNATURE, 16, tamanho_texto, len(superblob))

    prefixo = (cabecalho + seg + cs).ljust(0x400, b"\x00")
    return bytes(prefixo) + recheio + superblob


def autoteste() -> int:
    dados = _fixture()
    resultado = analisar(dados)
    inicio_assinatura, tamanho_assinatura = resultado["codesig"]
    # cdhash hasheia só o blob CodeDirectory, não o SuperBlob inteiro
    diretorio = dados[inicio_assinatura + 20:inicio_assinatura + tamanho_assinatura]
    correto = hashlib.sha256(diretorio).digest()[:20].hex()

    sha1, sha256_20 = cdhash(dados[inicio_assinatura:inicio_assinatura + tamanho_assinatura])
    assert sha256_20 == correto, (sha256_20, correto)
    assert sha1 is None

    inicio, tamanho = resultado["texto"]
    assert inicio == 0 and tamanho == inicio_assinatura, resultado["texto"]

    ranges, guardas = gerar_ranges(dados, resultado["texto"], quantidade=50, eof_quantidade=8)
    assert len(ranges) == 50, len(ranges)
    assert guardas, "sem faixas de guarda"
    for faixa in ranges + guardas:
        trecho = dados[faixa["offset"]:faixa["offset"] + faixa["length"]]
        assert len(trecho) == faixa["length"]
        assert hashlib.sha256(trecho).hexdigest() == faixa["sha256"]
        assert faixa["offset"] + faixa["length"] <= len(dados)

    # binário 15%% menor: as faixas de guarda do rabo passam a falhar
    menor = dados[: int(len(dados) * 0.85)]
    falhas = sum(
        1 for faixa in guardas
        if len(menor[faixa["offset"]:faixa["offset"] + faixa["length"]]) < faixa["length"]
    )
    assert falhas >= 1, "faixa de guarda não detectou binário menor"

    print("autoteste ok: cdhash, __TEXT, 50 ranges, guardas de EOF")
    print(json.dumps({"ranges": len(ranges), "guardas": len(guardas),
                      "cdhash_sha256_20": sha256_20}, indent=2))
    return 0


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--ipa")
    ap.add_argument("--versao", default="OB00")
    ap.add_argument("--team", default=TEAM_OFICIAL)
    ap.add_argument("--saida", default="manifesto.json")
    ap.add_argument("--autoteste", action="store_true")
    args = ap.parse_args()

    if args.autoteste:
        return autoteste()
    if not args.ipa:
        ap.error("informe --ipa ou --autoteste")

    manifesto = manifesto_de_ipa(Path(args.ipa), args.versao, args.team)
    destino = Path(args.saida)
    destino.write_text(json.dumps(manifesto, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"ok {manifesto['versao']}: {destino} — {len(manifesto['ranges'])} ranges, "
          f"{len(manifesto['eof_ranges'])} guardas, sha256 {manifesto['sha256'][:16]}…")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
