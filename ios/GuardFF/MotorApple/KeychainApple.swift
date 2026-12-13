#if canImport(Security)
import Foundation
import Security
import Motor

/// Keychain real: `AfterFirstUnlock` para sobreviver a reinstall e a reboot.
public final class KeychainApple: KeychainStore {
    private let servico: String

    public init(servico: String = "br.org.ffguard.estado") {
        self.servico = servico
    }

    public func ler(_ chave: String) -> String? {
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
    public func gravar(_ valor: String, _ chave: String) -> Bool {
        let base: [String: Any] = [
            kSecClass as String: kSecClassGenericPassword,
            kSecAttrService as String: servico,
            kSecAttrAccount as String: chave,
        ]
        let atributos: [String: Any] = [
            kSecValueData as String: Data(valor.utf8),
            kSecAttrAccessible as String: kSecAttrAccessibleAfterFirstUnlock,
        ]
        if SecItemUpdate(base as CFDictionary, atributos as CFDictionary) == errSecSuccess {
            return true
        }
        var novo = base
        novo.merge(atributos) { _, novo in novo }
        return SecItemAdd(novo as CFDictionary, nil) == errSecSuccess
    }
}
#endif
