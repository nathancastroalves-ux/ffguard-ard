"""v6.23 — cliente: devmode, RWX no FF e lista remota de bundles."""
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent.parent

# APIClient: bundles
p = RAIZ / "ios/GuardFF/Net/APIClient.swift"
t = p.read_text(encoding="utf-8")
if "func bundles()" not in t:
    t = t.replace("    func manifesto() async throws -> ManifestoResp {",
'''    struct BundlesResp: Decodable {
        let ids: [String]
    }

    func bundles() async throws -> BundlesResp {
        try await get("bundles", tipo: BundlesResp.self)
    }

    func manifesto() async throws -> ManifestoResp {''')
p.write_text(t, encoding="utf-8")

# CheatApps usa ListaBloqueio e emite bundle_proibido
p = RAIZ / "ios/GuardFF/Probes/AmeacasExtras.swift"
t = p.read_text(encoding="utf-8")
if "bundle_proibido" not in t:
    inicio = t.find("enum CheatApps {")
    fim = t.find("\n}\n", inicio)
    novo = '''enum CheatApps {
    static func medir() -> [Probe] {
        var probes: [Probe] = []
        let instalados = AppLookup.instalados()
        let assinaturas = ListaBloqueio.ids
        let achados = instalados.filter { app in
            let alvo = app.bundleID.lowercased()
            return assinaturas.contains { alvo.contains($0) }
        }
        if !achados.isEmpty {
            probes.append(Probe(id: "bundle_proibido", family: "inventario",
                                state: .suspeito,
                                detail: achados.map(\\.bundleID).prefix(4).joined(separator: ", ")))
        }
        if achados.contains(where: { $0.bundleID.lowercased().contains("livecontainer") }) {
            probes.append(Probe(id: "livecontainer_instalado", family: "inventario",
                                state: .suspeito, detail: "LiveContainer instalado"))
        }

        // TrollStore troca o esquema apple-magnifier para instalar IPA.
        if let url = URL(string: "apple-magnifier://"), UIApplication.shared.canOpenURL(url) {
            probes.append(Probe(id: "trollstore_presente", family: "inventario",
                                state: .suspeito,
                                detail: "esquema apple-magnifier responde"))
        }
        return probes
    }
}
'''
    t = t[:inicio] + novo + t[fim:]
p.write_text(t, encoding="utf-8")

# Introspecao: regiões RWX no FF
p = RAIZ / "ios/GuardFF/Probes/Introspecao.swift"
t = p.read_text(encoding="utf-8")
if "regioesRWX" not in t:
    t = t.replace('            mach_port_deallocate(mach_task_self_, task)',
'''            let rwx = regioesRWX(task)
            if rwx > 0 {
                probes.append(Probe(id: "ff_regiao_rwx", family: "introspecao",
                                    state: .suspeito,
                                    detail: "regiões RWX no FF: \\(rwx)"))
            }
            mach_port_deallocate(mach_task_self_, task)''')
    t = t.replace("    private static func baseDoMachO(",
'''    private static func regioesRWX(_ task: mach_port_t) -> Int {
        var total = 0
        var endereco: mach_vm_address_t = 0x100000000
        for _ in 0..<512 {
            var tamanho: mach_vm_size_t = 0
            var info = vm_region_basic_info_data_64_t()
            var contagem = UInt32(MemoryLayout<vm_region_basic_info_data_64_t>.size / 4)
            var objeto: mach_port_t = 0
            let rc = mach_vm_region(task, &endereco, &tamanho, 9, &info, &contagem, &objeto)
            guard rc == KERN_SUCCESS, tamanho > 0 else { break }
            let escrita = info.protection & VM_PROT_WRITE != 0
            let execucao = info.protection & VM_PROT_EXECUTE != 0
            if escrita && execucao { total += 1 }
            endereco += tamanho
        }
        return total
    }

    private static func baseDoMachO(''')
p.write_text(t, encoding="utf-8")

# Coletor: DevModeCheck
p = RAIZ / "ios/GuardFF/Core/Coletor.swift"
t = p.read_text(encoding="utf-8")
if "DevModeCheck.medir" not in t:
    t = t.replace("        probes += VMCheck.medir()", "        probes += VMCheck.medir()\n        probes += DevModeCheck.medir()")
p.write_text(t, encoding="utf-8")

# GuardModel: atualiza lista
p = RAIZ / "ios/GuardFF/Core/GuardModel.swift"
t = p.read_text(encoding="utf-8")
if "ListaBloqueio.atualizar" not in t:
    t = t.replace("        await garantirRegistro()", "        await ListaBloqueio.atualizar(api: api)\n        await garantirRegistro()")
p.write_text(t, encoding="utf-8")

print("ok: cliente v6.23")
