import Darwin
import Foundation
import SwiftUI
import UIKit

/// S2 — túnel medido por `getifaddrs`. Nenhuma chamada a `NEVPNManager`.
final class TunnelMonitor: ObservableObject {
    @Published private(set) var ativo = false
    @Published private(set) var interface: String?
    private var timer: Timer?

    func iniciar() {
        verificar()
        timer = Timer.scheduledTimer(withTimeInterval: 2, repeats: true) { [weak self] _ in
            self?.verificar()
        }
    }

    func parar() {
        timer?.invalidate()
        timer = nil
    }

    private func verificar() {
        var ponteiro: UnsafeMutablePointer<ifaddrs>?
        guard getifaddrs(&ponteiro) == 0, let inicio = ponteiro else { return }
        defer { freeifaddrs(ponteiro) }

        var achado: String?
        var atual: UnsafeMutablePointer<ifaddrs>? = inicio
        while let interface = atual {
            let nome = String(cString: interface.pointee.ifa_name)
            if nome.hasPrefix("utun"), let endereco = interface.pointee.ifa_addr {
                let familia = endereco.pointee.sa_family
                if familia == sa_family_t(AF_INET) || familia == sa_family_t(AF_INET6) {
                    achado = nome
                    break
                }
            }
            atual = interface.pointee.ifa_next
        }

        let novo = achado
        DispatchQueue.main.async { [weak self] in
            self?.interface = novo
            self?.ativo = novo != nil
        }
    }

    var descricao: String {
        ativo ? "ativo (\(interface ?? "utun"))" : "inativo"
    }
}
