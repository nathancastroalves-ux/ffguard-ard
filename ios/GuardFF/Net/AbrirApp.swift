import AVFoundation
import Foundation
import UIKit

/// v7.0 — inicia o Free Fire a partir do Moon Guard e mantém o guard vivo em
/// segundo plano com áudio silencioso (UIBackgroundModes: audio).
enum AbrirApp {
    static func abrirFreeFire() -> Bool {
        if abrir(bundleID: "com.dts.freefireth") { return true }
        if abrir(bundleID: "com.dts.freefiremax") { return true }
        return false
    }

    private static func abrir(bundleID: String) -> Bool {
        guard let cls: AnyClass = NSClassFromString("LSApplicationWorkspace") else { return false }
        let selWS = NSSelectorFromString("defaultWorkspace")
        guard let metodoWS = class_getClassMethod(cls, selWS) else { return false }
        typealias FnWS = @convention(c) (AnyClass, Selector) -> AnyObject?
        let fnWS = unsafeBitCast(method_getImplementation(metodoWS), to: FnWS.self)
        guard let workspace = fnWS(cls, selWS) as? NSObject else { return false }

        let selOpen = NSSelectorFromString("openApplicationWithBundleID:")
        guard let metodo = class_getInstanceMethod(type(of: workspace), selOpen) else {
            return false
        }
        typealias FnOpen = @convention(c) (AnyObject, Selector, NSString) -> Bool
        let fnOpen = unsafeBitCast(method_getImplementation(metodo), to: FnOpen.self)
        return fnOpen(workspace, selOpen, bundleID as NSString)
    }
}

final class KeepAlive {
    static let compartilhado = KeepAlive()

    private var player: AVAudioPlayer?

    func iniciar() {
        let sessao = AVAudioSession.sharedInstance()
        try? sessao.setCategory(.playback, mode: .default, options: [.mixWithOthers])
        try? sessao.setActive(true)
        let dados = Self.wavSilencio()
        player = try? AVAudioPlayer(data: dados)
        player?.numberOfLoops = -1
        player?.volume = 0.01
        player?.play()
    }

    func parar() {
        player?.stop()
        player = nil
        try? AVAudioSession.sharedInstance().setActive(false,
                                                      options: [.notifyOthersOnDeactivation])
    }

    /// WAV PCM 16-bit mono 8 kHz, 1 s de zeros.
    private static func wavSilencio() -> Data {
        let taxa: UInt32 = 8000
        let canais: UInt16 = 1
        let bits: UInt16 = 16
        let amostras = Int(taxa)
        let bytesDados = amostras * 2
        var dados = Data("RIFF".utf8)
        dados.append(conteudo: UInt32(36 + bytesDados))
        dados.append(conteudo: "WAVEfmt ")
        dados.append(conteudo: UInt32(16))
        dados.append(conteudo: UInt16(1))
        dados.append(conteudo: canais)
        dados.append(conteudo: taxa)
        dados.append(conteudo: taxa * UInt32(canais) * UInt32(bits / 8))
        dados.append(conteudo: canais * bits / 8)
        dados.append(conteudo: bits)
        dados.append(conteudo: "data")
        dados.append(conteudo: UInt32(bytesDados))
        dados.append(Data(repeating: 0, count: bytesDados))
        return dados
    }
}

private extension Data {
    mutating func append(conteudo texto: String) {
        append(Data(texto.utf8))
    }

    mutating func append(conteudo valor: UInt16) {
        var copia = valor.littleEndian
        Swift.withUnsafeBytes(of: &copia) { append(contentsOf: $0) }
    }

    mutating func append(conteudo valor: UInt32) {
        var copia = valor.littleEndian
        Swift.withUnsafeBytes(of: &copia) { append(contentsOf: $0) }
    }
}
