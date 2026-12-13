import Foundation
import Security

/// Binding de aparelho — chave P-256 no Secure Enclave, criada na primeira execução.
///
/// É a identidade primária do jogador. App Attest exigiria entitlement de conta Apple
/// paga; o binding não. O servidor guarda a chave pública e valida cada veredito.
final class DeviceBinding {
    static let compartilhado = DeviceBinding()

    private let tag = "br.org.ffguard.binding".data(using: .utf8)!
    private var cache: SecKey?

    private var atributosBase: [String: Any] {
        [
            kSecClass as String: kSecClassKey,
            kSecAttrApplicationTag as String: tag,
            kSecAttrKeyType as String: kSecAttrKeyTypeECSECPrimeRandom,
        ]
    }

    func chavePrivada() -> SecKey? {
        if let cache { return cache }
        if let existente = buscar() {
            cache = existente
            return existente
        }
        guard let nova = criar() else { return nil }
        cache = nova
        return nova
    }

    private func buscar() -> SecKey? {
        var consulta = atributosBase
        consulta[kSecReturnRef as String] = true
        consulta[kSecMatchLimit as String] = kSecMatchLimitOne
        var item: CFTypeRef?
        guard SecItemCopyMatching(consulta as CFDictionary, &item) == errSecSuccess,
              let item else { return nil }
        return unsafeBitCast(item, to: SecKey.self)
    }

    private func criar() -> SecKey? {
        let atributos: [String: Any] = [
            kSecAttrKeyType as String: kSecAttrKeyTypeECSECPrimeRandom,
            kSecAttrKeySizeInBits as String: 256,
            kSecAttrTokenID as String: kSecAttrTokenIDSecureEnclave,
            kSecPrivateKeyAttrs as String: [
                kSecAttrIsPermanent as String: true,
                kSecAttrApplicationTag as String: tag,
            ],
        ]
        var erro: Unmanaged<CFError>?
        guard let chave = SecKeyCreateRandomKey(atributos as CFDictionary, &erro) else {
            return nil
        }
        return chave
    }

    func chavePublicaX963() -> Data? {
        guard let privada = chavePrivada(), let publica = SecKeyCopyPublicKey(privada) else {
            return nil
        }
        return SecKeyCopyExternalRepresentation(publica, nil) as Data?
    }

    /// Assina a mensagem com SHA-256 por dentro (ECDSA P-256, DER).
    func assinar(_ dados: Data) -> Data? {
        guard let privada = chavePrivada() else { return nil }
        var erro: Unmanaged<CFError>?
        guard let assinatura = SecKeyCreateSignature(
            privada,
            SecKeyAlgorithm.ecdsaSignatureMessageX962SHA256,
            dados as CFData,
            &erro
        ) else { return nil }
        return assinatura as Data
    }
}
