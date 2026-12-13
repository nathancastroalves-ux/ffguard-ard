"""Acesso ao SQLite. WAL, timeout alto e conexão por chamada — sem estado global."""
from __future__ import annotations

import os
import sqlite3
from datetime import datetime, timezone
from pathlib import Path

PADRAO = "/var/lib/ffguard/ffguard.db"


def caminho() -> Path:
    return Path(os.environ.get("FFGUARD_DB", PADRAO))


def conectar() -> sqlite3.Connection:
    alvo = caminho()
    alvo.parent.mkdir(parents=True, exist_ok=True)
    con = sqlite3.connect(str(alvo), timeout=15, isolation_level=None)
    con.row_factory = sqlite3.Row
    con.execute("PRAGMA journal_mode=WAL")
    con.execute("PRAGMA foreign_keys=ON")
    con.execute("PRAGMA busy_timeout=15000")
    return con


def iniciar() -> None:
    esquema = Path(__file__).with_name("schema.sql").read_text(encoding="utf-8")
    con = conectar()
    try:
        con.executescript(esquema)
    finally:
        con.close()


def agora() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def consultar(sql: str, params: tuple = ()) -> list[sqlite3.Row]:
    con = conectar()
    try:
        return con.execute(sql, params).fetchall()
    finally:
        con.close()


def um(sql: str, params: tuple = ()) -> sqlite3.Row | None:
    linhas = consultar(sql, params)
    return linhas[0] if linhas else None


def executar(sql: str, params: tuple = ()) -> int:
    con = conectar()
    try:
        cur = con.execute(sql, params)
        return cur.lastrowid or 0
    finally:
        con.close()


def varios(sql: str, params: tuple = ()) -> int:
    """Executa um statement de escrita e devolve linhas afetadas."""
    con = conectar()
    try:
        return con.execute(sql, params).rowcount
    finally:
        con.close()
