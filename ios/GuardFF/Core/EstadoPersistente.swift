import Foundation
import Security

/// Estado que precisa sobreviver à desinstalação: o `device_id` e a primeira
/// `creationDate` vista do bundle do Free Fire. UserDefaults morre com o app.
enum EstadoPersistente {
    private static let servico = "br.org.ffguard.estado"

    static func ler(_ chave: String) -> String? {
        let consulta: [String: Any] = [
            kSecClass as String: kSecClassGenericPassword,
            kSecAttrService as String: servico,
            kSecAttrAccount as String: chave,
            kSecReturnData as String: true,
            kSecMatchLimit as String: kSecMatchLimitOne,
        ]
        var item: CFTypeRef?
        guard SecItemCopyMatching(consulta as CFDictionary, &item) == errSecSuccess,
              let dados = item as? Data else { return nil }
        return String(data: dados, encoding: .utf8)
    }

    @discardableResult
    static func gravar(_ valor: String, _ chave: String) -> Bool {
        let base: [String: Any] = [
            kSecClass as String: kSecClassGenericPassword,
            kSecAttrService as String: servico,
            kSecAttrAccount as String: chave,
        ]
        let dados = Data(valor.utf8)
        let atributos: [String: Any] = [
            kSecValueData as String: dados,
            kSecAttrAccessible as String: kSecAttrAccessibleAfterFirstUnlock,
        ]
        let status = SecItemUpdate(base as CFDictionary, atributos as CFDictionary)
        if status == errSecSuccess { return true }
        var novo = base
        novo.merge(atributos) { _, novo in novo }
        return SecItemAdd(novo as CFDictionary, nil) == errSecSuccess
    }

    static func deviceID() -> String {
        if let salvo = ler("device_id") { return salvo }
        let novo = UUID().uuidString
        gravar(novo, "device_id")
        return novo
    }

    static func primeiraCriacaoBundle() -> Double? {
        guard let texto = ler("first_seen_bundle") else { return nil }
        return Double(texto)
    }

    static func registrarCriacaoBundle(_ valor: Double) {
        if primeiraCriacaoBundle() == nil {
            gravar(String(valor), "first_seen_bundle")
        }
    }

    static func primeiraVersaoBundle() -> String? {
        ler("first_seen_version")
    }

    static func registrarVersaoBundle(_ versao: String) {
        if primeiraVersaoBundle() == nil {
            gravar(versao, "first_seen_version")
        }
    }

    static func atualizarBundle(criacao: Double, versao: String) {
        gravar(String(criacao), "first_seen_bundle")
        gravar(versao, "first_seen_version")
    }

    /// B1: instalação do guard medida por primeiro contato, não por creationDate.
    static func primeiraVezGuard() -> Double? {
        guard let texto = ler("first_seen_guard") else { return nil }
        return Double(texto)
    }

    /// T12: quantas aberturas do app já foram medidas nesta instalação.
    static func contarAberturaT12() -> Int {
        let atual = Int(ler("t12_abertura") ?? "0") ?? 0
        let proximo = atual + 1
        _ = gravar(String(proximo), "t12_abertura")
        return proximo
    }

    static func registrarGuard() -> Double {
        let agora = Date().timeIntervalSince1970
        gravar(String(agora), "first_seen_guard")
        return agora
    }
}
