import Foundation

/// v6.23 — Developer Mode / serviço de desenvolvimento. Informativo: peso baixo, nunca
/// decide sozinho. Sinais mudam entre versões; o T12 mede o que responde em cada faixa.
enum DevModeCheck {
    static func medir() -> [Probe] {
        var marcas: [String] = []
        if let valor = inteiro("kern.developer_mode"), valor != 0 {
            marcas.append("kern.developer_mode=\(valor)")
        }
        for caminho in ["/Developer", "/private/var/run/developer_mode",
                        "/var/db/developer_mode", "/private/var/mobile/Library/Developer"] {
            if FileManager.default.fileExists(atPath: caminho) {
                marcas.append(caminho)
            }
        }
        guard !marcas.isEmpty else { return [] }
        return [Probe(id: "devmode_ativo", family: "C", state: .suspeito,
                      detail: marcas.prefix(3).joined(separator: ", "))]
    }

    private static func inteiro(_ nome: String) -> Int32? {
        var valor: Int32 = 0
        var tamanho = MemoryLayout<Int32>.size
        guard sysctlbyname(nome, &valor, &tamanho, nil, 0) == 0 else { return nil }
        return valor
    }
}

/// v6.23 — catálogo de bundles proibidos vem do servidor; fallback local se a rede cair.
enum ListaBloqueio {
    static private(set) var ids: [String] = [
        "com.kdt.livecontainer", "com.stikstore.livecontainer",
        "com.iosgods.igamegod", "com.iosgods.igamegod.jailed",
        "com.opa334.trollstore", "com.trollstore",
        "com.esign.esign", "com.feather.app", "com.scarlet.app",
    ]

    static func atualizar(api: APIClient) async {
        if let resposta = try? await api.bundles(), !resposta.ids.isEmpty {
            ids = Array(Set(ids + resposta.ids)).sorted()
        }
    }
}
