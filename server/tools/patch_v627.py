"""v6.25/v6.27 — votos no painel, Release strip e archive otimizado (paths corretos)."""
from pathlib import Path

SERVER = Path(__file__).resolve().parent.parent
RAIZ = SERVER.parent

# painel: coluna de voto na admissão (idempotente)
p = SERVER / "static/admin.html"
t = p.read_text(encoding="utf-8")
if "consenso do árbitro" not in t:
    antigo = '''    abertas.map(p => [
      `<span class="mono">${esc(p.id)}</span>`, esc(p.player_id), estadoPill(p.estado),
      `<a href="/ref/painel/${esc(p.id)}" target="_blank" rel="noopener">painel →</a>`,
    ]), "nenhuma partida aberta");'''
    novo = '''    abertas.map(p => [
      `<span class="mono">${esc(p.id)}</span>`, esc(p.player_id), estadoPill(p.estado),
      `<a href="/ref/painel/${esc(p.id)}" target="_blank" rel="noopener">painel →</a>`,
      `<button class="ghost" onclick="votar('${esc(p.id)}','suspeito')">suspeito</button>
       <button class="ghost" onclick="votar('${esc(p.id)}','limpo')">limpo</button>`,
    ]), "nenhuma partida aberta");'''
    t = t.replace(antigo, novo)
    t = t.replace('["partida", "jogador", "estado", "abrir"]',
                  '["partida", "jogador", "estado", "abrir", "consenso do árbitro"]')
if "async function votar" not in t:
    t = t.replace("async function addBundle(ev) {", '''async function votar(matchId, voto) {
  const arbitro = prompt("Seu nome de árbitro (dois nomes distintos formam consenso):",
                         localStorage.getItem("arbitro") || "arbitro1");
  if (!arbitro) return;
  localStorage.setItem("arbitro", arbitro);
  const r = await api("/admin/api/partida/" + encodeURIComponent(matchId) + "/voto", {
    method: "POST",
    headers: { "content-type": "application/json" },
    body: JSON.stringify({ voto, arbitro, motivo: "" }),
  });
  alert("consenso: " + r.consenso.estado + " (" + r.consenso.suspeitos +
        " suspeito(s), " + r.consenso.limpos + " limpo(s))");
  carregar(false);
}

async function addBundle(ev) {''')
p.write_text(t, encoding="utf-8")

# projeto
p = RAIZ / "ios" / "project.yml"
t = p.read_text(encoding="utf-8")
if "STRIP_INSTALLED_PRODUCT" not in t:
    t = t.replace("    SWIFT_TREAT_WARNINGS_AS_ERRORS: NO",
                  "    SWIFT_TREAT_WARNINGS_AS_ERRORS: NO\n"
                  "    STRIP_INSTALLED_PRODUCT: YES\n"
                  "    COPY_PHASE_STRIP: YES\n"
                  "    SWIFT_OPTIMIZATION_LEVEL: \"-O\"")
t = t.replace("archive:\n      config: Debug", "archive:\n      config: Release")
p.write_text(t, encoding="utf-8")

# CI
p = RAIZ / ".github" / "workflows" / "ci.yml"
t = p.read_text(encoding="utf-8")
t = t.replace("-configuration Debug -destination 'generic/platform=iOS' \\\n            -archivePath",
              "-configuration Release -destination 'generic/platform=iOS' \\\n            -archivePath")
p.write_text(t, encoding="utf-8")

print("ok: painel + Release")
