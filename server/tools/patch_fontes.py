"""Embute fontes e ícone no app; fontes custom no SwiftUI."""
import json
import re
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent.parent
IOS = RAIZ / "ios"

# Assets raiz
raiz_assets = IOS / "GuardFF" / "Resources" / "Assets.xcassets" / "Contents.json"
if not raiz_assets.exists():
    raiz_assets.write_text(json.dumps({
        "info": {"author": "xcode", "version": 1}
    }, indent=2), encoding="utf-8")

# project.yml: appicon + versão
p = IOS / "project.yml"
t = p.read_text(encoding="utf-8")
if "ASSETCATALOG_COMPILER_APPICON_NAME" not in t:
    t = t.replace("        MARKETING_VERSION: \"1.0.0\"",
                  "        MARKETING_VERSION: \"1.1.0\"\n"
                  "        ASSETCATALOG_COMPILER_APPICON_NAME: AppIcon")
if "CURRENT_PROJECT_VERSION: \"1\"" in t:
    t = t.replace("CURRENT_PROJECT_VERSION: \"1\"", "CURRENT_PROJECT_VERSION: \"2\"")
if "CFBundleShortVersionString: \"1.0.0\"" in t:
    t = t.replace("CFBundleShortVersionString: \"1.0.0\"", "CFBundleShortVersionString: \"1.1.0\"")
if "UIAppFonts" not in t:
    t = t.replace("        CFBundleDisplayName: Guard FF",
                  "        CFBundleDisplayName: Guard FF\n"
                  "        UIAppFonts:\n"
                  "          - Archivo.ttf\n"
                  "          - JetBrainsMono.ttf")
if "NSPhotoLibraryUsageDescription" not in t:
    t = t.replace("        NSPhotoLibraryAddUsageDescription: >-",
                  "        NSPhotoLibraryUsageDescription: >-\n"
                  "          O Guard FF lê a foto do lobby que você escolher para anexar à partida.\n"
                  "        NSPhotoLibraryAddUsageDescription: >-")
p.write_text(t, encoding="utf-8")

# fontes custom nas telas
def trocar_fontes(texto: str) -> str:
    texto = re.sub(
        r"\.system\(size: ([0-9.]+), weight: \.([a-zA-Z]+), design: \.monospaced\)",
        r'.custom("JetBrains Mono", size: \1).weight(.\2)',
        texto,
    )
    texto = re.sub(
        r"\.system\(size: ([0-9.]+), design: \.monospaced\)",
        r'.custom("JetBrains Mono", size: \1)',
        texto,
    )
    texto = texto.replace(
        '.custom("JetBrains Mono", size: 15).weight(.heavy)',
        '.custom("Archivo", size: 16).weight(.heavy)',
    )
    return texto

for arquivo in (IOS / "GuardFF" / "UI").glob("*.swift"):
    original = arquivo.read_text(encoding="utf-8")
    novo = trocar_fontes(original)
    if novo != original:
        arquivo.write_text(novo, encoding="utf-8")

print("ok: fontes, ícone e versão")
