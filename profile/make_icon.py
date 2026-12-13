#!/usr/bin/env python3
"""Gera o ícone 180x180 do Guard FF (PNG RGBA, só stdlib).

Saída: icon-180.png — usado no Web Clip do perfil e no manifest da PWA.
"""
import struct
import zlib
from pathlib import Path

LADO = 180
SS = 3  # supersampling por eixo


def _shield(x: float, y: float) -> bool:
    """Escudo: topo arredondado, ponta embaixo. Coordenadas 0..1."""
    if not (0.14 <= y <= 0.87):
        return False
    meia = 0.30
    if y > 0.46:
        t = (y - 0.46) / 0.41
        meia = 0.30 * max(0.0, 1.0 - t * t) ** 0.55
    if y < 0.20:  # canto superior arredondado
        t = (0.20 - y) / 0.06
        meia *= max(0.0, 1.0 - t * t) ** 0.5
    return abs(x - 0.5) <= meia


def _check(x: float, y: float, esp: float = 0.042) -> bool:
    """Checkmark grosso dentro do escudo, por distância a dois segmentos."""
    segmentos = (((0.345, 0.505), (0.455, 0.625)), ((0.455, 0.625), (0.665, 0.375)))

    def dist(px, py, a, b):
        ax, ay = a
        bx, by = b
        dx, dy = bx - ax, by - ay
        t = ((px - ax) * dx + (py - ay) * dy) / (dx * dx + dy * dy)
        t = min(1.0, max(0.0, t))
        qx, qy = ax + t * dx, ay + t * dy
        return ((px - qx) ** 2 + (py - qy) ** 2) ** 0.5

    return min(dist(x, y, a, b) for a, b in segmentos) <= esp


def _pixel(x: float, y: float):
    """Cor RGB do ponto (x, y), com gradiente no escudo."""
    if _shield(x, y):
        if _check(x, y):
            return (11, 15, 20)
        # gradiente vertical verde
        t = min(1.0, max(0.0, (y - 0.14) / 0.73))
        r = int(53 + (18 - 53) * t)
        g = int(208 + (150 - 208) * t)
        b = int(127 + (86 - 127) * t)
        return (r, g, b)
    return (11, 15, 20)


def render(lado: int) -> bytearray:
    linhas = bytearray()
    peso = SS * SS
    for py in range(lado):
        linhas.append(0)  # filtro PNG: nenhum
        for px in range(lado):
            ar = ag = ab = 0
            for sy in range(SS):
                for sx in range(SS):
                    x = (px + (sx + 0.5) / SS) / lado
                    y = (py + (sy + 0.5) / SS) / lado
                    r, g, b = _pixel(x, y)
                    ar += r
                    ag += g
                    ab += b
            linhas += bytes((ar // peso, ag // peso, ab // peso))
    return linhas


def _chunk(tipo: bytes, dados: bytes) -> bytes:
    return (struct.pack(">I", len(dados)) + tipo + dados
            + struct.pack(">I", zlib.crc32(tipo + dados) & 0xFFFFFFFF))


def png(largura: int, altura: int, linhas: bytearray) -> bytes:
    ihdr = struct.pack(">IIBBBBB", largura, altura, 8, 2, 0, 0, 0)
    return (b"\x89PNG\r\n\x1a\n"
            + _chunk(b"IHDR", ihdr)
            + _chunk(b"IDAT", zlib.compress(bytes(linhas), 9))
            + _chunk(b"IEND", b""))


def main() -> None:
    import sys

    tamanhos = [180]
    destino_dir = Path(__file__).parent
    for i, arg in enumerate(sys.argv):
        if arg == "--tamanhos" and i + 1 < len(sys.argv):
            tamanhos = [int(t) for t in sys.argv[i + 1].split(",")]
        if arg == "--dir" and i + 1 < len(sys.argv):
            destino_dir = Path(sys.argv[i + 1])
    destino_dir.mkdir(parents=True, exist_ok=True)
    for lado in tamanhos:
        destino = destino_dir / f"icon-{lado}.png"
        destino.write_bytes(png(lado, lado, render(lado)))
        print(f"ok: {destino} ({destino.stat().st_size} bytes)")


if __name__ == "__main__":
    main()
