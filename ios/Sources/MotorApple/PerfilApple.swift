#if canImport(Foundation)
import Foundation
import Motor

/// P7 — lê `embedded.mobileprovision` do bundle e devolve a ExpirationDate.
/// Build da App Store não tem o arquivo: devolve nil, sem log de erro.
public final class PerfilApple: ProvisionProfile {
    public init() {}

    public func expiracao(bundle: URL) -> Date? {
        let url = bundle.appendingPathComponent("embedded.mobileprovision")
        guard let dados = try? Data(contentsOf: url) else { return nil }
        // O arquivo é CMS: o plist fica entre "<?xml" e "</plist>".
        guard let inicio = dados.range(of: Data("<?xml".utf8)),
              let fim = dados.range(of: Data("</plist>".utf8)) else { return nil }
        let plist = dados.subdata(in: inicio.lowerBound..<fim.upperBound)
        guard let objeto = try? PropertyListSerialization.propertyList(
            from: plist, options: [], format: nil
        ) as? [String: Any] else { return nil }
        return objeto["ExpirationDate"] as? Date
    }
}
#endif
