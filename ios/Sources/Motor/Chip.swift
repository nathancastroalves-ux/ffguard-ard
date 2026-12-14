import Foundation

/// Política de risco por chip (v6.2): A12–A17/M até 17.3.1; A12/A13 até 18.7.1
/// e 26.0–26.0.1; desconhecido erra para o lado seguro.
public enum Chip {
    public static let exata: [String: String] = [
        "iPad11,1": "A12", "iPad11,3": "A12", "iPad11,6": "A12", "iPad11,7": "A12",
        "iPad11,2": "A13", "iPad11,4": "A13", "iPad11,8": "A13",
        "iPad12,1": "A13", "iPad12,2": "A13",
        "iPad13,18": "A14", "iPad13,19": "A14",
        "iPad14,1": "A15", "iPad14,2": "A15",
        "iPad14,3": "A16", "iPad14,4": "A16", "iPad14,5": "A16", "iPad14,6": "A16",
    ]

    public static let prefixos: [String: String] = [
        "iPhone11": "A12", "iPhone12": "A13", "iPhone13": "A14", "iPhone14": "A15",
        "iPhone15": "A16", "iPhone16": "A17", "iPhone17": "A18", "iPhone18": "A19",
        "iPad8": "A12",
    ]

    public static func familia(_ maquina: String?) -> String {
        let alvo = (maquina ?? "").trimmingCharacters(in: .whitespaces)
        if let exato = exata[alvo] { return exato }
        for (prefixo, familia) in prefixos where alvo.hasPrefix(prefixo) {
            return familia
        }
        if alvo.hasPrefix("Mac") { return "M" }
        return "desconhecido"
    }

    public static func versao(_ texto: String?) -> (Int, Int, Int) {
        let partes = (texto ?? "").split(whereSeparator: { !$0.isNumber })
            .compactMap { Int($0) }
        let tres = Array(partes.prefix(3))
        return (tres.count > 0 ? tres[0] : 0,
                tres.count > 1 ? tres[1] : 0,
                tres.count > 2 ? tres[2] : 0)
    }

    public static func riscoAlto(maquina: String?, ios: String?) -> Bool {
        let chip = familia(maquina)
        if chip == "desconhecido" { return true }
        let alvo = versao(ios)
        if alvo == (0, 0, 0) { return false }
        if ["A12", "A13", "A14", "A15", "A16", "A17", "M"].contains(chip) && alvo <= (17, 3, 1) {
            return true
        }
        if chip == "A12" || chip == "A13" {
            if alvo <= (18, 7, 1) { return true }
        }
        // cfw.guide (13/12/2026): 26.0.x só em A13; A12 para em 18.7.1.
        if chip == "A13", alvo == (26, 0, 0) || alvo == (26, 0, 1) {
            return true
        }
        return false
    }
}

public enum Versao {
    public static func numeros(_ texto: String?) -> [Int] {
        (texto ?? "").split(whereSeparator: { !$0.isNumber }).compactMap { Int($0) }
    }

    /// Comparação lexicográfica numérica (Swift não compara [Int] com `>`).
    public static func comparar(_ a: [Int], _ b: [Int]) -> Int {
        let total = max(a.count, b.count)
        for i in 0..<total {
            let x = i < a.count ? a[i] : 0
            let y = i < b.count ? b[i] : 0
            if x != y { return x < y ? -1 : 1 }
        }
        return 0
    }

    public static func maior(_ nova: String?, que base: String?) -> Bool {
        comparar(numeros(nova), numeros(base)) > 0
    }

    public static func menor(_ nova: String?, que base: String?) -> Bool {
        comparar(numeros(nova), numeros(base)) < 0
    }
}
