import Foundation

/// Fronteiras do motor com o sistema. Implementações reais em MotorApple;
/// fakes nos testes. Nada aqui importa UIKit, Security ou Darwin.
public protocol KeychainStore: AnyObject {
    func ler(_ chave: String) -> String?
    @discardableResult func gravar(_ valor: String, _ chave: String) -> Bool
}

public protocol ClockSource: AnyObject {
    var agora: Date { get }
}

public protocol DigestEngine: AnyObject {
    func sha256(_ dados: Data) -> String
}

public protocol SysctlProbe: AnyObject {
    func bootUptimeMin() -> Double?
}

public protocol IfaddrsProbe: AnyObject {
    func usbHostNcm() -> Bool
    func usbHostConfiavel() -> Bool
}

/// Protocolo da assinatura do perfil de provisionamento (P7).
public protocol ProvisionProfile: AnyObject {
    /// Data de expiração do `embedded.mobileprovision`; nil quando não há perfil
    /// (build da App Store) ou quando o arquivo é ilegível.
    func expiracao(bundle: URL) -> Date?
}
