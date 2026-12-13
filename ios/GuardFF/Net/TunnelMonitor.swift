import Foundation
import NetworkExtension

/// Estado do túnel do perfil. Ler `NEVPNManager` não exige entitlement; só criar
/// configuração exigiria.
final class TunnelMonitor: ObservableObject {
    @Published private(set) var status: NEVPNStatus = .invalid
    private let manager = NEVPNManager.shared()
    private var observador: NSObjectProtocol?

    func iniciar() {
        manager.loadFromPreferences { [weak self] _ in
            self?.atualizar()
        }
        observador = NotificationCenter.default.addObserver(
            forName: .NEVPNStatusDidChange,
            object: nil,
            queue: .main
        ) { [weak self] _ in
            self?.atualizar()
        }
    }

    private func atualizar() {
        let novo = manager.connection.status
        DispatchQueue.main.async { [weak self] in
            self?.status = novo
        }
    }

    var ativo: Bool { status == .connected }

    var descricao: String {
        switch status {
        case .connected: return "ativo"
        case .connecting: return "conectando"
        case .reasserting: return "reconectando"
        case .disconnecting: return "desconectando"
        case .disconnected: return "inativo"
        case .invalid: return "sem perfil"
        @unknown default: return "desconhecido"
        }
    }
}
