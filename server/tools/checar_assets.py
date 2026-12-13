"""Checagem rápida de assets: YAML e JSON do repo."""
import json
import pathlib
import sys

try:
    import yaml
except ModuleNotFoundError:
    yaml = None

base = pathlib.Path(__file__).resolve().parent.parent.parent
yaml_alvos = [".github/workflows/ci.yml", ".github/workflows/manifest.yml", "ios/project.yml"]
json_alvos = [
    "server/data/rede.json",
    "server/data/pesos.example.json",
    "server/data/manifest_bootstrap.json",
    "pwa/manifest.webmanifest",
]

for alvo in json_alvos:
    json.loads((base / alvo).read_text(encoding="utf-8"))
    print("json ok:", alvo)

if yaml is None:
    print("pyyaml ausente: yaml não checado")
else:
    for alvo in yaml_alvos:
        yaml.safe_load((base / alvo).read_text(encoding="utf-8"))
        print("yaml ok:", alvo)

sys.exit(0)
