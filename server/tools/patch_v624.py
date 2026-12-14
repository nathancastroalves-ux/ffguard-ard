"""v6.24 — RASP do guard e veredito em três baldes."""
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent.parent

# OwnIntegrity: próprio __TEXT memória × disco
p = RAIZ / "ios/GuardFF/Probes/OwnIntegrity.swift"
t = p.read_text(encoding="utf-8")
if "proprioAlterado" not in t:
    t = t.replace("import MachO", '''import MachO

@_silgen_name("_dyld_get_image_header")
private func dyldGetImageHeader(_ indice: UInt32) -> UnsafePointer<mach_header>?''')
    t = t.replace("    /// Tweaks que precisam estar fora do NOSSO dyld",
'''    /// RASP mínimo: primeiras 16 KB do nosso __TEXT em memória × arquivo no disco.
    /// Hook/patch no guard muda a memória sem tocar o arquivo.
    static func proprioAlterado() -> Bool {
        guard let cabecalho = dyldGetImageHeader(0) else { return false }
        let memoria = Data(bytes: cabecalho, count: 16384)
        guard let exe = Bundle.main.executableURL,
              let disco = try? Data(contentsOf: exe, options: .mappedIfSafe) else {
            return false
        }
        return Data(disco.prefix(16384)) != memoria
    }

    /// Tweaks que precisam estar fora do NOSSO dyld''')
p.write_text(t, encoding="utf-8")

# Coletor: probe
p = RAIZ / "ios/GuardFF/Core/Coletor.swift"
t = p.read_text(encoding="utf-8")
if "proprio_alterado" not in t:
    t = t.replace("        fatos.imagens = Array(proprio.imagens.prefix(300))",
                  "        if OwnIntegrity.proprioAlterado() {\n"
                  "            probes.append(Probe(id: \"proprio_alterado\", family: \"B\",\n"
                  "                                state: .suspeito,\n"
                  "                                detail: \"__TEXT do guard diverge do disco\"))\n"
                  "        }\n"
                  "        fatos.imagens = Array(proprio.imagens.prefix(300))")
p.write_text(t, encoding="utf-8")

# servidor: baldes no veredito
p = RAIZ / "server/app.py"
t = p.read_text(encoding="utf-8")
if "def _classificar_baldes" not in t:
    t = t.replace("def pesos_efetivos(", '''def _classificar_baldes(probes: list[dict]) -> dict:
    """Play Integrity-style: app, device e account, cada um com estado próprio."""
    metodos_app = {"cdhash", "arquivo", "arquivo_unity", "arquivo_recursos",
                   "arquivo_desafio", "guard_cdhash", "assinatura"}
    metodos_conta = {"identidade", "uid", "grafo", "concorrente", "inventario_cheat"}
    baldes = {"app": [], "device": [], "account": []}
    for probe in probes:
        metodo = scoring.METODO.get(probe.get("id", ""), "")
        if metodo in metodos_app:
            baldes["app"].append(probe)
        elif metodo in metodos_conta:
            baldes["account"].append(probe)
        else:
            baldes["device"].append(probe)

    def estado(itens: list[dict]) -> str:
        if any(i["state"] == "suspeito" for i in itens):
            return "suspeito"
        if not itens or any(i["state"] == "indeterminado" for i in itens):
            return "indeterminado"
        return "ok"

    return {nome: {"estado": estado(itens), "probes": len(itens)}
            for nome, itens in baldes.items()}


def pesos_efetivos(''')
    # adiciona no retorno do veredito
    t = t.replace('        "motivo": decisao["motivo"],\n        "relatorio": relatorio_hash,',
                  '        "motivo": decisao["motivo"],\n        "relatorio": relatorio_hash,\n'
                  '        "baldes": _classificar_baldes(todos),\n'
                  '        "request_hash": hashlib.sha256(dados_corpo).hexdigest(),')
p.write_text(t, encoding="utf-8")

import json
p = RAIZ / "server/data/pesos.example.json"
d = json.loads(p.read_text(encoding="utf-8"))
d["probes"]["proprio_alterado"] = {"peso": 0.90, "metodo": "assinatura"}
p.write_text(json.dumps(d, indent=2, ensure_ascii=False), encoding="utf-8")

print("ok: v6.24")
