import Foundation
import Metal
import UIKit

/// Camada C — ambiente e inventário.
enum Environment {
    private static func sysctlTexto(_ nome: String) -> String? {
        var tamanho = 0
        guard sysctlbyname(nome, nil, &tamanho, nil, 0) == 0, tamanho > 0 else { return nil }
        var buffer = [CChar](repeating: 0, count: tamanho)
        guard sysctlbyname(nome, &buffer, &tamanho, nil, 0) == 0 else { return nil }
        return String(cString: buffer)
    }

    private static func sysctlInteiro(_ nome: String) -> Int64? {
        var valor: Int64 = 0
        var tamanho = MemoryLayout<Int64>.size
        guard sysctlbyname(nome, &valor, &tamanho, nil, 0) == 0 else { return nil }
        return valor
    }

    static func hardware(into fatos: inout Fatos) -> [Probe] {
        var probes: [Probe] = []

        fatos.maquina = sysctlTexto("hw.machine") ?? "?"
        fatos.modelo = sysctlTexto("hw.model") ?? fatos.maquina
        fatos.memsMB = Int((sysctlInteiro("hw.memsize") ?? 0) / (1024 * 1024))
        fatos.gpu = MTLCreateSystemDefaultDevice()?.name ?? "?"

        let base = URL(fileURLWithPath: NSHomeDirectory())
        if let valores = try? base.resourceValues(forKeys: [.volumeTotalCapacityKey]),
           let capacidade = valores.volumeTotalCapacity {
            fatos.discoGB = capacidade / (1024 * 1024 * 1024)
        }

        let ambiente = ProcessInfo.processInfo.environment
        let emulador = ambiente["SIMULATOR_UDID"] != nil
            || ambiente["SIMULATOR_DEVICE_NAME"] != nil
        let naMao = ProcessInfo.processInfo.isiOSAppOnMac
        let catalisador = ProcessInfo.processInfo.isMacCatalystApp

        fatos.emulador = emulador || naMao || catalisador
        if fatos.emulador {
            probes.append(Probe(
                id: "ambiente_emulador", family: "C", state: .suspeito,
                detail: "emulador/Mac: sim=\(emulador) mac=\(naMao) catalyst=\(catalisador)"
            ))
        }

        if fatos.memsMB > 0 && fatos.memsMB % 256 != 0 {
            probes.append(Probe(
                id: "hw_incoerente", family: "C", state: .indeterminado,
                detail: "hw.memsize \(fatos.memsMB) MB não é múltiplo de 256"
            ))
        }

        return probes
    }

    @MainActor
    static func ui(into fatos: inout Fatos) -> [Probe] {
        var probes: [Probe] = []

        UIDevice.current.isBatteryMonitoringEnabled = true
        fatos.bateria = Double(UIDevice.current.batteryLevel)
        fatos.carregando = UIDevice.current.batteryState == .charging
            || UIDevice.current.batteryState == .full

        // Cloud phone costuma reportar bateria desconhecida (-1) e sempre em carga.
        if fatos.bateria < 0 {
            probes.append(Probe(
                id: "bateria_ausente", family: "C", state: .indeterminado,
                detail: "batteryLevel = -1"
            ))
        }

        fatos.capturada = UIScreen.main.isCaptured
        // Perifericos.medir() é a fonte única dos probes de captura/acessibilidade.

        return probes
    }
}

/// Inventário de apps que dão suporte a trapaça. Casa por nome e por bundle id —
/// o bundle id muda com frequência, o nome não.
enum Inventory {
    static let tokens: [String] = [
        "proxypin", "shadowrocket", "quantumult", "surge", "loon", "stream", "thor",
        "igamegod", "filza", "trollstore", "esig", "esign", "gbox", "altstore",
        "sidestore", "frida", "cycript", "appsync", "crackerxi", "imazing",
    ]

    static func medir(_ apps: [AppInstalado]) -> (probes: [Probe], ids: [String]) {
        let ids = apps.map(\.bundleID).sorted()
        var achados: [String] = []
        for app in apps {
            let alvo = (app.bundleID + " " + app.nome).lowercased()
            if tokens.contains(where: { alvo.contains($0) }) {
                achados.append("\(app.nome) [\(app.bundleID)]")
            }
        }
        var probes: [Probe] = []
        if !achados.isEmpty {
            probes.append(Probe(
                id: "app_blocklist", family: "C", state: .suspeito,
                detail: achados.joined(separator: "; ")
            ))
        }
        return (probes, ids)
    }
}
