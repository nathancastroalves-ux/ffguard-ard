import Foundation
import MotorApple

/// P7 — perfil de provisionamento vencendo. Contexto puro: 0,15 e nunca W.O.
enum PerfilGuard {
    static func medir(bundle: URL = Bundle.main.bundleURL) -> (probes: [Probe], expiraEm: Date?) {
        let leitor = PerfilApple()
        guard let expira = leitor.expiracao(bundle: bundle) else {
            // Build da App Store não tem embedded.mobileprovision: sem probe, sem log.
            return ([], nil)
        }
        let horas = expira.timeIntervalSinceNow / 3600
        guard horas < 48 else { return ([], expira) }
        return ([Probe(id: "perfil_vencendo", family: "higiene", state: .suspeito,
                       detail: String(format: "assinatura expira em %.0f h", horas))], expira)
    }
}
