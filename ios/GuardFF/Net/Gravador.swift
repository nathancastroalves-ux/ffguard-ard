import Foundation
import ReplayKit

struct PreviewItem: Identifiable {
    let id = UUID()
    let controller: RPPreviewViewController
}

/// Gravação da partida via ReplayKit, exigida quando o árbitro pede.
/// Ao parar, o preview aparece e o jogador salva em Fotos.
final class Gravador: NSObject, ObservableObject, RPPreviewViewControllerDelegate {
    @Published private(set) var gravando = false
    @Published var preview: PreviewItem?
    @Published var erro: String?

    private let gravador = RPScreenRecorder.shared()

    func alternar() {
        if gravando { parar() } else { comecar() }
    }

    func comecar() {
        guard gravador.isAvailable else {
            erro = "Gravação indisponível neste aparelho."
            return
        }
        erro = nil
        gravador.isMicrophoneEnabled = true
        gravador.startRecording { [weak self] falha in
            DispatchQueue.main.async {
                self?.erro = falha?.localizedDescription
                self?.gravando = falha == nil
            }
        }
    }

    func parar() {
        gravador.stopRecording { [weak self] controle, falha in
            DispatchQueue.main.async {
                guard let self else { return }
                self.gravando = false
                self.erro = falha?.localizedDescription
                guard let controle else { return }
                controle.previewControllerDelegate = self
                self.preview = PreviewItem(controller: controle)
            }
        }
    }

    func previewControllerDidFinish(_ previewController: RPPreviewViewController) {
        DispatchQueue.main.async { [weak self] in
            self?.preview = nil
        }
    }
}
