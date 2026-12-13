#if canImport(Foundation)
import Foundation
import Motor

/// P7 — lê `embedded.mobileprovision`. Só parseia o intervalo "<?xml" … "</plist>";
/// fora dele, `.ilegivel` (indeterminado), nunca ausência silenciosa.
public final class PerfilApple {
    public init() {}

    public func ler(bundle: URL) -> Perfil.Leitura {
        let url = bundle.appendingPathComponent("embedded.mobileprovision")
        guard let dados = try? Data(contentsOf: url) else { return .semPerfil }

        guard let inicio = dados.range(of: Data("<?xml".utf8)),
              let fim = dados.range(of: Data("</plist>".utf8)),
              inicio.lowerBound < fim.upperBound else { return .ilegivel }

        let plist = dados.subdata(in: inicio.lowerBound..<fim.upperBound)
        guard let objeto = try? PropertyListSerialization.propertyList(
            from: plist, options: [], format: nil
        ) as? [String: Any],
              let expira = objeto["ExpirationDate"] as? Date else { return .ilegivel }
        return .expiracao(expira)
    }
}
#endif
