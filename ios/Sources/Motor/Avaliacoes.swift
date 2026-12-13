import Foundation

/// Hash de cdhash: 20 bytes → 40 caracteres, maiúsculo. Digest de 32 bytes não é
/// cdhash e não passa por aqui.
public enum Hex {
    public static func cdhash(_ dados: Data) -> String {
        dados.prefix(20).map { String(format: "%02X", $0) }.joined()
    }
}

/// P7 — decisão do perfil de provisionamento. Puro, testável sem aparelho.
public enum Perfil {
    public enum Leitura: Equatable, Sendable {
        case semPerfil                 // build da App Store: sem embedded.mobileprovision
        case ilegivel                  // arquivo existe, intervalo/parse falhou
        case expiracao(Date)
    }

    public static func avaliar(_ leitura: Leitura, agora: Date = Date()) -> Probe? {
        switch leitura {
        case .semPerfil:
            return nil
        case .ilegivel:
            return Probe(id: "perfil_vencendo", family: "higiene", state: .indeterminado,
                         detail: "embedded.mobileprovision ilegível")
        case .expiracao(let expira):
            let horas = expira.timeIntervalSince(agora) / 3600
            guard horas < 48 else { return nil }
            return Probe(id: "perfil_vencendo", family: "higiene", state: .suspeito,
                         detail: String(format: "assinatura expira em %.0f h", horas))
        }
    }
}

/// Marco de primeiro contato idempotente (B1: first_seen_guard / first_seen_bundle).
public enum Marco {
    public static func firstSeen(atual: Double, armazenado: Double?) -> (valor: Double, novo: Bool) {
        if let armazenado { return (armazenado, false) }
        return (atual, true)
    }
}
