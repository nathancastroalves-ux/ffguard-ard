import CryptoKit
import Foundation
import Security
import UIKit

/// P0 v6.14 — ameaças que o arquivo do jogo ainda não cobria.
enum UnityIntegrity {
    /// Hash do `UnityFramework` inteiro. O servidor compara com o manifesto do
    /// build; patch de il2cpp em disco muda este hash.
    static func medir(bundle: URL?) -> [Probe] {
        guard let bundle else {
            return [Probe(id: "unity_ausente", family: "A", state: .indeterminado,
                          detail: "bundle do FF desconhecido")]
        }
        let url = bundle.appendingPathComponent(
            "Frameworks/UnityFramework.framework/UnityFramework"
        )
        guard FileManager.default.fileExists(atPath: url.path) else {
            return [Probe(id: "unity_ausente", family: "A", state: .indeterminado,
                          detail: "sem UnityFramework neste bundle")]
        }
        guard let medido = try? Hashing.arquivo(url) else {
            return [Probe(id: "unity_ausente", family: "A", state: .indeterminado,
                          detail: "não consegui ler o UnityFramework")]
        }
        return [Probe(id: "unity_sha256", family: "A", state: .ok,
                      detail: medido.hex)]
    }
}

/// v6.23 — inventário contra o catálogo do servidor (`ListaBloqueio`), com fallback
/// local. Quem decide é o servidor; aqui só medimos.
enum CheatApps {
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
                                detail: achados.map(\.bundleID).prefix(4)
                                    .joined(separator: ", ")))
        }
        if achados.contains(where: { $0.bundleID.lowercased().contains("livecontainer") }) {
            probes.append(Probe(id: "livecontainer_instalado", family: "inventario",
                                state: .suspeito, detail: "LiveContainer instalado"))
        }

        // TrollStore troca o esquema apple-magnifier para instalar IPA.
        if let url = URL(string: "apple-magnifier://"),
           UIApplication.shared.canOpenURL(url) {
            probes.append(Probe(id: "trollstore_presente", family: "inventario",
                                state: .suspeito,
                                detail: "esquema apple-magnifier responde"))
        }
        return probes
    }
}

/// TLS pinning opcional: só ativa quando `FFGuardPins` traz hashes SPKI em base64.
final class Pinning: NSObject, URLSessionDelegate {
    static let compartilhado = Pinning()

    private let pins: Set<Data> = {
        guard let lista = Bundle.main.object(forInfoDictionaryKey: "FFGuardPins") as? [String]
        else { return [] }
        return Set(lista.compactMap { Data(base64Encoded: $0) })
    }()

    func urlSession(_ session: URLSession,
                    didReceive challenge: URLAuthenticationChallenge,
                    completionHandler: @escaping (URLSession.AuthChallengeDisposition,
                                                  URLCredential?) -> Void) {
        guard !pins.isEmpty,
              challenge.protectionSpace.authenticationMethod == NSURLAuthenticationMethodServerTrust,
              let trust = challenge.protectionSpace.serverTrust,
              let certificado = SecTrustGetCertificateAtIndex(trust, 0) else {
            completionHandler(.performDefaultHandling, nil)
            return
        }
        let dados = SecCertificateCopyData(certificado) as Data
        let hash = Data(SHA256.hash(data: dados))
        if pins.contains(hash) {
            completionHandler(.useCredential, URLCredential(trust: trust))
        } else {
            completionHandler(.cancelAuthenticationChallenge, nil)
        }
    }
}
