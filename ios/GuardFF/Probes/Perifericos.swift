import Foundation
import GameController
import UIKit

/// Classe "ajuda externa": mouse/teclado externo, captura, segunda tela.
/// Nenhum destes probes bane sozinho — o servidor decide por tier declarado.
enum Perifericos {
    private static var eventos: [[String: Any]] = []
    private static var observando = false

    static func iniciarObservadores() {
        guard !observando else { return }
        observando = true
        let centro = NotificationCenter.default
        centro.addObserver(forName: UIScreen.capturedDidChangeNotification,
                           object: nil, queue: .main) { _ in registrar("captura") }
        centro.addObserver(forName: UIScreen.didConnectNotification,
                           object: nil, queue: .main) { _ in registrar("tela_conectada") }
        centro.addObserver(forName: UIScreen.didDisconnectNotification,
                           object: nil, queue: .main) { _ in registrar("tela_desconectada") }
        centro.addObserver(forName: UIApplication.userDidTakeScreenshotNotification,
                           object: nil, queue: .main) { _ in registrar("screenshot") }
    }

    private static func registrar(_ tipo: String) {
        eventos.append(["tipo": tipo, "ts": Int(Date().timeIntervalSince1970)])
        if eventos.count > 64 { eventos.removeFirst(eventos.count - 64) }
    }

    static func eventosRecentes() -> [[String: Any]] { eventos }

    static func medir() -> (probes: [Probe], devmodeIncerto: Bool) {
        iniciarObservadores()
        var probes: [Probe] = []

        if GCController.controllers().count > 0 {
            probes.append(Probe(id: "controle_externo", family: "periferico_externo",
                                state: .suspeito, detail: "GCController conectado"))
        }

        if GCMouse.mice().count > 0 {
            probes.append(Probe(id: "mouse_externo", family: "periferico_externo",
                                state: .suspeito, detail: "GCMouse ativo"))
        }
        if GCKeyboard.coalescedKeyboard != nil {
            probes.append(Probe(id: "teclado_externo", family: "periferico_externo",
                                state: .suspeito, detail: "GCKeyboard ativo"))
        }
        if UIScreen.screens.count > 1 {
            probes.append(Probe(id: "segunda_tela", family: "periferico_externo",
                                state: .suspeito,
                                detail: "\(UIScreen.screens.count) telas conectadas"))
        }
        if UIScreen.main.isCaptured {
            probes.append(Probe(id: "tela_capturada", family: "periferico_externo",
                                state: .suspeito, detail: "isCaptured = true"))
        }
        if UIAccessibility.isAssistiveTouchRunning {
            probes.append(Probe(id: "assistivetouch_ativo", family: "periferico_externo",
                                state: .suspeito, detail: "AssistiveTouch ligado"))
        }
        if UIAccessibility.isSwitchControlRunning {
            probes.append(Probe(id: "switch_control", family: "periferico_externo",
                                state: .suspeito, detail: "Switch Control ligado"))
        }
        if UIDevice.current.batteryState == .charging || UIDevice.current.batteryState == .full {
            probes.append(Probe(id: "carga_na_partida", family: "periferico_externo",
                                state: .suspeito, detail: "aparelho carregando"))
        }
        let incerto = !devModeLigado()
        if !incerto {
            probes.append(Probe(id: "devmode_ligado", family: "periferico_externo",
                                state: .suspeito, detail: "marcador de Developer Mode presente"))
        }
        return (probes, incerto)
    }

    /// Melhor esforço: a Apple não expõe Developer Mode. Só afirmamos quando um
    /// marcador conhecido existe; ausência não vira probe.
    private static func devModeLigado() -> Bool {
        let marcadores = [
            "/var/mobile/Library/DeveloperMode",
            "/private/var/db/DeveloperMode",
            "/var/db/DeveloperMode",
        ]
        return marcadores.contains { FileManager.default.fileExists(atPath: $0) }
    }
}
