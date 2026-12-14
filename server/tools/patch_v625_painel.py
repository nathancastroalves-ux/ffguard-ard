"""v6.25/v6.27 — votos no painel, Release strip e archive otimizado."""
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent

# painel: coluna de voto na admissão
p = RAIZ / "static/admin.html"
t = p.read_text(encoding="utf-8")
antigo = '''  $("#admissao-body").innerHTML = tabela(
    ["partida", "jogador", "estado", "abrir"],
    abertas.map(p => [
      `<span class="mono">${esc(p.id)}</span>`, esc(p.player_id), estadoPill(p.estado),
      `<a href="/ref/painel/${esc(p.id)}" target="_blank" rel="noopener">painel →</a>`,
    ]), "nenhuma partida aberta");'''
novo = '''  $("#admissao-body").innerHTML = tabela(
    ["partida", "jogador", "estado", "abrir", "consenso do árbitro"],
    abertas.map(p => [
      `<span class="mono">${esc(p.id)}</span>`, esc(p.player_id), estadoPill(p.estado),
      `<a href="/ref/painel/${esc(p.id)}" target="_blank" rel="noopener">painel →</a>`,
      `<button class="ghost" onclick="votar('${esc(p.id)}','suspeito')">suspeito</button>
       <button class="ghost" onclick="votar('${esc(p.id)}','limpo')">limpo</button>`,
    ]), "nenhuma partida aberta");'''
assert antigo in t
t = t.replace(antigo, novo)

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

# projeto: Release com strip e otimização
p = RAIZ / "ios/project.yml"
t = p.read_text(encoding="utf-8")
if "STRIP_INSTALLED_PRODUCT" not in t:
    t = t.replace("    SWIFT_TREAT_WARNINGS_AS_ERRORS: NO",
                  "    SWIFT_TREAT_WARNINGS_AS_ERRORS: NO\n"
                  "    STRIP_INSTALLED_PRODUCT: YES\n"
                  "    COPY_PHASE_STRIP: YES\n"
                  "    SWIFT_OPTIMIZATION_LEVEL: \"-O\"")
if "archive:\n      config: Debug" in t:
    t = t.replace("archive:\n      config: Debug", "archive:\n      config: Release")
p.write_text(t, encoding="utf-8")

# CI: archive em Release
p = RAIZ / ".github/workflows/ci.yml"
t = p.read_text(encoding="utf-8")
t = t.replace('''          xcodebuild -project GuardFF.xcodeproj -scheme GuardFF \\
            -configuration Debug -destination 'generic/platform=iOS' \\
            -archivePath build/GuardFF.xcarchive \\
            CODE_SIGNING_ALLOWED=NO archive 2>&1 | tail -40''',
'''          xcodebuild -project GuardFF.xcodeproj -scheme GuardFF \\
            -configuration Release -destination 'generic/platform=iOS' \\
            -archivePath build/GuardFF.xcarchive \\
            CODE_SIGNING_ALLOWED=NO archive 2>&1 | tail -40''')
p.write_text(t, encoding="utf-8")

print("ok: painel + Release")
