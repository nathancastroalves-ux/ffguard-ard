"""Rebrand: Guard FF -> Moon Guard; ffg uard-ard -> moonguard."""
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent.parent

alvos = []
for padrao in ("docs/*.md", "README.md", "server/static/admin.html", "server/app.py",
               "ios/project.yml", "install/index.html", "install/source.json",
               ".github/workflows/ci.yml", "server/tools/gen_ota.py"):
    alvos += list(RAIZ.glob(padrao))
alvos += list((RAIZ / "ios" / "GuardFF").rglob("*.swift"))

subs = [
    ("nathancastroalves-ux.github.io/ffguard-ard", "nathancastroalves-ux.github.io/moonguard"),
    ("ffguard-ard", "moonguard"),
    ("guardff-unsigned-ipa", "moonguard-unsigned-ipa"),
    ("guardff-unsigned.ipa", "moonguard-unsigned.ipa"),
    ("GuardFF.ipa", "MoonGuard.ipa"),
    ("GUARD FF", "MOON GUARD"),
    ("Guard FF", "Moon Guard"),
    ("br.org.ffguard.app", "br.org.moonguard.app"),
    ("br.org.ffguard.tests", "br.org.moonguard.tests"),
    ("br.org.ffguard.source", "br.org.moonguard.source"),
    ('Text("GUARD")', 'Text("MOON")'),
    ('Text(" FF")', 'Text(" GUARD")'),
    ("MARKETING_VERSION: \"1.1.0\"", "MARKETING_VERSION: \"1.2.0\""),
    ("CFBundleShortVersionString: \"1.1.0\"", "CFBundleShortVersionString: \"1.2.0\""),
    ("CURRENT_PROJECT_VERSION: \"2\"", "CURRENT_PROJECT_VERSION: \"3\""),
    ("--version\", default=\"1.1.0\"", "--version\", default=\"1.2.0\""),
    ('"version": args.version', '"version": args.version'),
]

for arquivo in sorted(set(alvos)):
    if not arquivo.is_file():
        continue
    try:
        original = arquivo.read_text(encoding="utf-8")
    except UnicodeDecodeError:
        continue
    novo = original
    for de, para in subs:
        novo = novo.replace(de, para)
    if novo != original:
        arquivo.write_text(novo, encoding="utf-8")

print("rebrand ok:", len(set(alvos)), "arquivos")
