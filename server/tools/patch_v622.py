"""v6.22 — correção A12/A13 (cfw.guide) e detecção de LiveContainer/container."""
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent.parent

# 1) política de chip: A12 para em 18.7.1; 26.0.x só A13
p = RAIZ / "ios/Sources/Motor/Chip.swift"
t = p.read_text(encoding="utf-8")
antigo = '''        if chip == "A12" || chip == "A13" {
            if alvo <= (18, 7, 1) { return true }
            if alvo == (26, 0, 0) || alvo == (26, 0, 1) { return true }
        }'''
novo = '''        if chip == "A12" || chip == "A13" {
            if alvo <= (18, 7, 1) { return true }
        }
        // cfw.guide (13/12/2026): 26.0.x só em A13; A12 para em 18.7.1.
        if chip == "A13", alvo == (26, 0, 0) || alvo == (26, 0, 1) {
            return true
        }'''
assert antigo in t
p.write_text(t.replace(antigo, novo), encoding="utf-8")

# 2) testes do chip
p = RAIZ / "ios/Tests/MotorTests/MotorTests.swift"
t = p.read_text(encoding="utf-8")
if "A12 para em 18.7.1" not in t:
    t = t.replace('        #expect(Chip.riscoAlto(maquina: "iPhone99,1", ios: "18.0"))',
                  '        #expect(Chip.riscoAlto(maquina: "iPhone99,1", ios: "18.0"))\n'
                  '        // A12 para em 18.7.1; 26.0.x é só A13\n'
                  '        #expect(!Chip.riscoAlto(maquina: "iPhone11,8", ios: "26.0.1"))\n'
                  '        #expect(Chip.riscoAlto(maquina: "iPhone12,1", ios: "26.0.1"))')
p.write_text(t, encoding="utf-8")

# 3) CheatApps: LiveContainer
p = RAIZ / "ios/GuardFF/Probes/AmeacasExtras.swift"
t = p.read_text(encoding="utf-8")
if "livecontainer" not in t.lower():
    t = t.replace('        "com.iosgods.igamegod.jailed",',
                  '        "com.iosgods.igamegod.jailed",\n        "com.kdt.livecontainer",\n        "com.stikstore.livecontainer",')
p.write_text(t, encoding="utf-8")

# 4) Coletor: FF rodando sem bundle instalado = container alternativo
p = RAIZ / "ios/GuardFF/Core/Coletor.swift"
t = p.read_text(encoding="utf-8")
if "container_alternativo" not in t:
    t = t.replace("        fatos.capacidadeMemoria = introspecao.capacidade",
                  "        if introspecao.pid > 0 && AppLookup.freeFire() == nil {\n"
                  "            probes.append(Probe(id: \"container_alternativo\", family: \"A\",\n"
                  "                                state: .suspeito,\n"
                  "                                detail: \"processo do FF vivo sem bundle instalado"
                  " (LiveContainer?)\"))\n"
                  "        }\n"
                  "        fatos.capacidadeMemoria = introspecao.capacidade")
p.write_text(t, encoding="utf-8")

# 5) pesos
import json
p = RAIZ / "server/data/pesos.example.json"
d = json.loads(p.read_text(encoding="utf-8"))
d["probes"]["container_alternativo"] = {"peso": 0.85, "metodo": "container_ff"}
d["probes"]["livecontainer_instalado"] = {"peso": 0.80, "metodo": "inventario_cheat"}
p.write_text(json.dumps(d, indent=2, ensure_ascii=False), encoding="utf-8")

print("ok: chip + container")
