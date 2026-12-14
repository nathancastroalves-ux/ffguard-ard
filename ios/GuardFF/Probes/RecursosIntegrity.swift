import CryptoKit
import Foundation

/// v6.20 — integridade amostrada dos recursos (`Data/`). Mod menu de textura/ESP
/// costuma alterar asset, não só código.
enum RecursosIntegrity {
    static func medir(bundle: URL?) -> [Probe] {
        guard let bundle else { return [] }
        let raiz = bundle.appendingPathComponent("Data")
        guard let enumerador = FileManager.default.enumerator(
            at: raiz,
            includingPropertiesForKeys: [.isRegularFileKey, .fileSizeKey],
            options: [.skipsHiddenFiles]
        ) else {
            return [Probe(id: "recursos_ausente", family: "A", state: .indeterminado,
                          detail: "sem diretório Data/")]
        }

        var arquivos: [(String, UInt64, Data)] = []
        for case let url as URL in enumerador {
            guard let valores = try? url.resourceValues(
                forKeys: [.isRegularFileKey, .fileSizeKey]
            ), valores.isRegularFile == true else { continue }
            let relativo = url.path.replacingOccurrences(of: raiz.path + "/", with: "")
            let tamanho = UInt64(valores.fileSize ?? 0)
            let cabeca: Data = {
                guard let dados = try? Data(contentsOf: url, options: .mappedIfSafe) else {
                    return Data()
                }
                return Data(dados.prefix(4096))
            }()
            arquivos.append((relativo, tamanho, cabeca))
            if arquivos.count >= 40 { break }
        }
        guard !arquivos.isEmpty else {
            return [Probe(id: "recursos_ausente", family: "A", state: .indeterminado,
                          detail: "Data/ sem arquivos legíveis")]
        }

        let hex = hash(arquivos)
        return [Probe(id: "recursos_sha256", family: "A", state: .ok, detail: hex)]
    }

    /// Mesma composição do cron Python: nome relativo + tamanho LE + 4096 bytes.
    static func hash(_ arquivos: [(String, UInt64, Data)]) -> String {
        var hasher = SHA256()
        for (nome, tamanho, cabeca) in arquivos.sorted(by: { $0.0 < $1.0 }) {
            hasher.update(data: Data(nome.utf8))
            var le = tamanho.littleEndian
            withUnsafeBytes(of: &le) { hasher.update(data: Data($0)) }
            hasher.update(data: cabeca)
        }
        return hasher.finalize().map { String(format: "%02x", $0) }.joined()
    }
}

/// v6.20 — assinatura de máquina virtual (Corellium, iOS virtualizado, cloud).
enum VMCheck {
    static func medir() -> [Probe] {
        var marcas: [String] = []
        if inteiro("kern.hv_vmm_present") == 1 {
            marcas.append("hv_vmm_present=1")
        }
        let modelo = texto("hw.model") ?? ""
        let baixo = modelo.lowercased()
        if baixo.contains("virtual") || baixo.contains("vmware") || baixo.contains("qemu") {
            marcas.append("hw.model=\(modelo)")
        }
        for caminho in ["/usr/libexec/corelliumd", "/usr/lib/libCorellium.dylib",
                        "/Library/MobileSubstrate/DynamicLibraries/vm.dylib"] {
            if FileManager.default.fileExists(atPath: caminho) {
                marcas.append(caminho)
            }
        }
        guard !marcas.isEmpty else { return [] }
        return [Probe(id: "vm_assinatura", family: "C", state: .suspeito,
                      detail: marcas.joined(separator: ", "))]
    }

    private static func inteiro(_ nome: String) -> Int32? {
        var valor: Int32 = 0
        var tamanho = MemoryLayout<Int32>.size
        guard sysctlbyname(nome, &valor, &tamanho, nil, 0) == 0 else { return nil }
        return valor
    }

    private static func texto(_ nome: String) -> String? {
        var tamanho = 0
        guard sysctlbyname(nome, nil, &tamanho, nil, 0) == 0, tamanho > 0 else { return nil }
        var buffer = [CChar](repeating: 0, count: tamanho)
        guard sysctlbyname(nome, &buffer, &tamanho, nil, 0) == 0 else { return nil }
        return String(cString: buffer)
    }
}
