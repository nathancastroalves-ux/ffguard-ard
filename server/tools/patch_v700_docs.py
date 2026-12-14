"""v7.0 — migração de colunas, versão 1.3.0 e docs."""
from pathlib import Path

SERVER = Path(__file__).resolve().parent.parent
RAIZ = SERVER.parent

# migração
p = SERVER / "app.py"
t = p.read_text(encoding="utf-8")
if "_migrar_colunas" not in t:
    t = t.replace("def semear_bundles() -> None:", '''def _migrar_colunas() -> None:
    """ALTER TABLE idempotente para bancos criados antes de cada patch."""
    colunas = [
        ("matches", "capacidade_memoria", "TEXT"),
        ("matches", "origem_guard", "TEXT"),
        ("matches", "via_guard", "INTEGER NOT NULL DEFAULT 0"),
        ("matches", "formato", "TEXT DEFAULT '1x1'"),
        ("matches", "grupo", "TEXT"),
        ("matches", "equipe", "TEXT"),
        ("matches", "suspensa_ate", "TEXT"),
        ("matches", "motivo_suspensao", "TEXT"),
        ("devices", "assinatura_horas", "REAL"),
        ("devices", "first_seen_version", "TEXT"),
        ("heartbeats", "traced", "INTEGER NOT NULL DEFAULT 0"),
        ("probe_config", "coorte", "INTEGER NOT NULL DEFAULT 0"),
    ]
    for tabela, coluna, tipo in colunas:
        try:
            db.executar(f"ALTER TABLE {tabela} ADD COLUMN {coluna} {tipo}")
        except Exception:
            pass


def semear_bundles() -> None:''')
    t = t.replace("    db.iniciar()\n    semear_manifesto()",
                  "    db.iniciar()\n    _migrar_colunas()\n    semear_manifesto()")
p.write_text(t, encoding="utf-8")

# versão 1.3.0
for nome in ("ios/project.yml", "docs/INSTALAR.md", "docs/T1.md",
             "server/tools/gen_ota.py", "install/template.html"):
    p = RAIZ / nome
    if p.exists():
        t = p.read_text(encoding="utf-8").replace("1.2.0", "1.3.0")
        p.write_text(t, encoding="utf-8")

# REGULAMENTO: guard obrigatório
p = RAIZ / "docs" / "REGULAMENTO.md"
t = p.read_text(encoding="utf-8")
if "3-B.11" not in t:
    t += '''
3-B.11. **Partida aberta pelo Moon Guard.** O jogador inicia a partida pelo guard; o
guard abre o Free Fire e permanece em segundo plano. Fechar o guard durante a partida
é **W.O. imediato** (`wo_guard_fechado`), sem segunda instância e sem reabertura. Em
iOS, o guard usa modo de áudio em segundo plano para continuar vivo; se o sistema
encerrar o app, o servidor aplica a mesma regra.
'''
p.write_text(t, encoding="utf-8")

# PENDENCIAS
p = RAIZ / "docs" / "PENDENCIAS.md"
t = p.read_text(encoding="utf-8")
if "## 37. v7.0" not in t:
    t += '''
## 37. v7.0 — iniciar pelo Moon Guard e W.O. se fechar

| item | estado |
|---|---|
| abertura | botão INICIAR abre o Free Fire via `LSApplicationWorkspace.openApplicationWithBundleID:` |
| segundo plano | `UIBackgroundModes: audio` + AVAudioPlayer silencioso em loop mantém o guard vivo |
| W.O. | partida com `via_guard=1` perde por W.O. (`wo_guard_fechado`) após 90 s sem heartbeat |
| migração | `_migrar_colunas()` adiciona colunas novas em bancos antigos sem quebrar |
| instalação | marca corrigida para MOON GUARD na landing |
| versão | 1.3.0 |
'''
p.write_text(t, encoding="utf-8")

print("ok: migração + 1.3.0 + docs")
