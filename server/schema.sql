PRAGMA journal_mode = WAL;
PRAGMA foreign_keys = ON;

CREATE TABLE IF NOT EXISTS players (
    id                TEXT PRIMARY KEY,
    nome              TEXT NOT NULL,
    discord_webhook   TEXT,
    vip               TEXT,
    uid_freefire      TEXT,
    equipe            TEXT,
    rtt_ms            REAL,
    rtt_visto         TEXT,
    ativo             INTEGER NOT NULL DEFAULT 1,
    carteira_centavos INTEGER NOT NULL DEFAULT 0,
    carteira_travada  INTEGER NOT NULL DEFAULT 0,
    criado_em         TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS devices (
    device_id   TEXT PRIMARY KEY,
    player_id   TEXT,
    pubkey      TEXT,
    ios         TEXT,
    modelo      TEXT,
    fp          TEXT,
    relogio_desvio_ms INTEGER,
    assinatura_horas REAL,
    first_seen_bundle INTEGER,
    first_seen_version TEXT,
    criado_em   TEXT NOT NULL,
    ultimo_visto TEXT
);
CREATE INDEX IF NOT EXISTS idx_devices_fp ON devices (fp);

CREATE TABLE IF NOT EXISTS heartbeats (
    id         INTEGER PRIMARY KEY AUTOINCREMENT,
    device_id  TEXT NOT NULL,
    player_id  TEXT,
    ip         TEXT NOT NULL,
    tunel      INTEGER NOT NULL,
    fp         TEXT,
    modelo     TEXT,
    origem     TEXT,
    rtt_ms     REAL,
    assinado   INTEGER NOT NULL DEFAULT 0,
    traced     INTEGER NOT NULL DEFAULT 0,
    criado_em  TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_heartbeat_device ON heartbeats (device_id, criado_em);

CREATE TABLE IF NOT EXISTS matches (
    id              TEXT PRIMARY KEY,
    player_id       TEXT NOT NULL,
    device_id       TEXT,
    adversario      TEXT,
    valor_centavos  INTEGER NOT NULL DEFAULT 0,
    estado          TEXT NOT NULL,
    nonce           TEXT,
    nonce_usado     INTEGER NOT NULL DEFAULT 0,
    manifest_versao TEXT,
    risco_alto      INTEGER NOT NULL DEFAULT 0,
    tier            TEXT NOT NULL DEFAULT 'mobile',
    declaracao      TEXT NOT NULL DEFAULT 'mobile',
    formato         TEXT NOT NULL DEFAULT '1x1',
    grupo           TEXT,
    equipe          TEXT,
    suspensa_ate    TEXT,
    motivo_suspensao TEXT,
    permitidos      TEXT,
    capacidade_memoria TEXT,
    via_guard       INTEGER NOT NULL DEFAULT 0,
    origem_guard    TEXT,
    amostra_em      INTEGER,
    recebido_em     INTEGER,
    replay_id       TEXT,
    boot_start_min  REAL,
    boot_end_min    REAL,
    bundle_idade_min REAL,
    ac_idade_min    REAL,
    primeiro_heartbeat TEXT,
    encerrado_em    TEXT,
    confidence      REAL NOT NULL DEFAULT 0,
    decisao         TEXT,
    motivo          TEXT,
    wo              INTEGER NOT NULL DEFAULT 0,
    relatorio       TEXT,
    relatorio_hash  TEXT,
    criado_em       TEXT NOT NULL,
    atualizado_em   TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_matches_estado ON matches (estado, criado_em);
CREATE INDEX IF NOT EXISTS idx_matches_hash ON matches (relatorio_hash);

CREATE TABLE IF NOT EXISTS probes (
    id        INTEGER PRIMARY KEY AUTOINCREMENT,
    match_id  TEXT NOT NULL,
    probe_id  TEXT NOT NULL,
    family    TEXT NOT NULL,
    estado    TEXT NOT NULL,
    detalhe   TEXT,
    peso      REAL NOT NULL DEFAULT 0,
    origem    TEXT NOT NULL,
    criado_em TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_probes_match ON probes (match_id);

CREATE TABLE IF NOT EXISTS range_hashes (
    id        INTEGER PRIMARY KEY AUTOINCREMENT,
    match_id  TEXT NOT NULL,
    alvo      TEXT NOT NULL DEFAULT 'ff',
    idx       INTEGER NOT NULL,
    offset    INTEGER NOT NULL,
    length    INTEGER NOT NULL,
    recebido  TEXT,
    esperado  TEXT,
    ok        INTEGER,
    eof_guard INTEGER NOT NULL DEFAULT 0
);

CREATE TABLE IF NOT EXISTS network_events (
    id        INTEGER PRIMARY KEY AUTOINCREMENT,
    player_id TEXT,
    vip       TEXT,
    proto     TEXT,
    dst       TEXT,
    dport     INTEGER,
    sni       TEXT,
    alpn      TEXT,
    ja4       TEXT,
    bytes     INTEGER,
    criado_em TEXT NOT NULL,
    aplicado  INTEGER NOT NULL DEFAULT 0
);
CREATE INDEX IF NOT EXISTS idx_net_vip ON network_events (vip, criado_em);

CREATE TABLE IF NOT EXISTS manifests (
    versao    TEXT PRIMARY KEY,
    payload   TEXT NOT NULL,
    criado_em TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS ja4_baseline (
    ja4       TEXT PRIMARY KEY,
    n         INTEGER NOT NULL DEFAULT 1,
    criado_em TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS prologue_baseline (
    ios       TEXT NOT NULL,
    simbolo   TEXT NOT NULL,
    prologo   TEXT NOT NULL,
    n         INTEGER NOT NULL DEFAULT 0,
    PRIMARY KEY (ios, simbolo, prologo)
);

CREATE TABLE IF NOT EXISTS appeals (
    id        INTEGER PRIMARY KEY AUTOINCREMENT,
    match_id  TEXT NOT NULL,
    texto     TEXT NOT NULL,
    estado    TEXT NOT NULL DEFAULT 'aberta',
    criado_em TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS prints (
    id        INTEGER PRIMARY KEY AUTOINCREMENT,
    player_id TEXT,
    device_id TEXT,
    arquivo   TEXT NOT NULL,
    sha256    TEXT,
    criado_em TEXT NOT NULL
);

-- Grafo aparelho ↔ jogador: pega ban-evasion (mesmo Secure Enclave, novo jogador).
CREATE TABLE IF NOT EXISTS device_players (
    device_id TEXT NOT NULL,
    player_id TEXT NOT NULL,
    primeiro  TEXT NOT NULL,
    ultimo    TEXT NOT NULL,
    PRIMARY KEY (device_id, player_id)
);

-- UUID de imagem: baseline chaveada por (build iOS, versão do app), gerada em
-- aparelho limpo e enviada por /api/baseline/imagens. Nunca aprendida em campo.
CREATE TABLE IF NOT EXISTS image_baseline (
    ios        TEXT NOT NULL,
    versao_app TEXT NOT NULL,
    uuid       TEXT NOT NULL,
    nome       TEXT,
    criado_em  TEXT NOT NULL,
    PRIMARY KEY (ios, versao_app, uuid)
);

-- Saúde dos serviços internos (gate do Zeek).
CREATE TABLE IF NOT EXISTS servico_saude (
    nome     TEXT PRIMARY KEY,
    visto_em TEXT NOT NULL
);

-- Caso de prova: JSONL comprimido, hash e top-3 probes, retenção de 90 dias.
CREATE TABLE IF NOT EXISTS casos (
    id        TEXT PRIMARY KEY,
    match_id  TEXT NOT NULL,
    equipe    TEXT,
    sha256    TEXT NOT NULL,
    arquivo   TEXT NOT NULL,
    criado_em TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS preflights (
    id          TEXT PRIMARY KEY,
    player_id   TEXT NOT NULL,
    device_id   TEXT NOT NULL,
    ip          TEXT,
    versao      TEXT,
    horas_perfil REAL,
    criado_em   TEXT NOT NULL,
    usado       INTEGER NOT NULL DEFAULT 0
);
CREATE TABLE IF NOT EXISTS diag_t1 (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    device_id   TEXT,
    recebido_em TEXT NOT NULL,
    assinado    INTEGER NOT NULL DEFAULT 0,
    traced      INTEGER NOT NULL DEFAULT 0,
    linhas      INTEGER NOT NULL DEFAULT 0,
    sha256      TEXT,
    conteudo    TEXT NOT NULL
);

-- Desafio de offset: o servidor escolhe uma faixa do manifesto e o app prova leitura.
CREATE TABLE IF NOT EXISTS desafios (
    id            TEXT PRIMARY KEY,
    device_id     TEXT NOT NULL,
    idx           INTEGER NOT NULL,
    offset        INTEGER NOT NULL,
    length        INTEGER NOT NULL,
    criado_em     TEXT NOT NULL,
    respondido_em TEXT,
    respondido_ok INTEGER
);

CREATE TABLE IF NOT EXISTS guard_hashes (
    device_id TEXT PRIMARY KEY,
    cdhash    TEXT NOT NULL,
    criado_em TEXT NOT NULL
);

-- v6.17: peso/sombra por probe, editável sem deploy.
CREATE TABLE IF NOT EXISTS probe_config (
    probe_id      TEXT PRIMARY KEY,
    peso          REAL,
    sombra        INTEGER NOT NULL DEFAULT 0,
    ativo         INTEGER NOT NULL DEFAULT 1,
    coorte        INTEGER NOT NULL DEFAULT 0,
    atualizado_em TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS auditoria (
    id        INTEGER PRIMARY KEY AUTOINCREMENT,
    usuario   TEXT,
    acao      TEXT,
    alvo      TEXT,
    detalhe   TEXT,
    ip        TEXT,
    criado_em TEXT
);

-- T12: uma linha por abertura do app, com o JSONL das camadas 0/1.
CREATE TABLE IF NOT EXISTS t12 (
    id         INTEGER PRIMARY KEY AUTOINCREMENT,
    device_id  TEXT NOT NULL,
    ios        TEXT,
    maquina    TEXT,
    abertura   INTEGER,
    linhas     TEXT NOT NULL,
    criado_em  TEXT NOT NULL
);

-- Catálogo de bundles proibidos, atualizável sem deploy.
CREATE TABLE IF NOT EXISTS bundles_proibidos (
    bundle_id TEXT PRIMARY KEY,
    motivo    TEXT,
    criado_em TEXT NOT NULL
);

-- v6.25: consenso do árbitro (Synopticon adaptado).
CREATE TABLE IF NOT EXISTS votos (
    id        INTEGER PRIMARY KEY AUTOINCREMENT,
    match_id  TEXT NOT NULL,
    arbitro   TEXT,
    voto      TEXT NOT NULL,
    motivo    TEXT,
    criado_em TEXT NOT NULL
);
