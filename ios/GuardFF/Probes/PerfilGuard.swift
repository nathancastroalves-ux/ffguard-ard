import Foundation

/// P7 — perfil de provisionamento vencendo. Contexto puro: 0,15 e nunca W.O.
enum PerfilGuard {
    static func medir(bundle: URL = Bundle.main.bundleURL) -> (probes: [Probe], expiraEm: Date?) {
        let leitura = PerfilApple().ler(bundle: bundle)
        let probe = Perfil.avaliar(leitura)
        var expira: Date?
        if case .expiracao(let data) = leitura { expira = data }
        return (probe.map { [$0] } ?? [], expira)
    }
}
