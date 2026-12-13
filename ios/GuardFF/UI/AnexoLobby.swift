import PhotosUI
import SwiftUI
import UIKit
import Vision

/// Envia o print do lobby: OCR local (Vision) + upload multipart.
/// O texto reconhecido vai junto; o servidor marca `ocr_modifier` se aparecer banner
/// de mod menu no print.
struct AnexoLobby: View {
    @ObservedObject var modelo: GuardModel
    @Environment(\.dismiss) private var dismiss
    @State private var item: PhotosPickerItem?
    @State private var ocupado = false
    @State private var resultado: String?

    var body: some View {
        NavigationStack {
            VStack(spacing: 16) {
                PhotosPicker(selection: $item, matching: .images) {
                    Label("Escolher print do lobby", systemImage: "photo.on.rectangle")
                        .font(.system(size: 15, weight: .semibold))
                        .frame(maxWidth: .infinity)
                        .padding(.vertical, 14)
                        .background(Paleta.cartao)
                        .clipShape(RoundedRectangle(cornerRadius: 12, style: .continuous))
                }

                if ocupado { ProgressView() }
                if let resultado {
                    Text(resultado)
                        .font(.system(size: 13))
                        .foregroundStyle(Paleta.fraco)
                }
                Spacer()
            }
            .padding(18)
            .background(Paleta.fundo.ignoresSafeArea())
            .navigationTitle("Print do lobby")
            .navigationBarTitleDisplayMode(.inline)
            .toolbar {
                ToolbarItem(placement: .cancellationAction) {
                    Button("Fechar") { dismiss() }
                }
            }
            .onChange(of: item) { _, novo in
                guard let novo else { return }
                Task { await enviar(novo) }
            }
        }
    }

    private func enviar(_ escolhido: PhotosPickerItem) async {
        ocupado = true
        defer { ocupado = false }
        guard let dados = try? await escolhido.loadTransferable(type: Data.self),
              let imagem = UIImage(data: dados) else {
            resultado = "não consegui ler a imagem"
            return
        }
        let texto = LeitorLobby.texto(de: imagem)
        let jpeg = imagem.jpegData(compressionQuality: 0.7) ?? dados
        let largura = Int(imagem.size.width * imagem.scale)
        do {
            let resposta = try await modelo.enviarLobby(jpeg: jpeg, ocr: texto, largura: largura)
            if let achado = resposta.ocr, !achado.isEmpty {
                resultado = "enviado. OCR encontrou \"\(achado)\" — marcado para o árbitro."
            } else {
                resultado = "enviado. Hash \(resposta.sha256.prefix(16))…"
            }
        } catch {
            resultado = error.localizedDescription
        }
    }
}

/// OCR on-device com Vision. Roda no aparelho; nada de imagem crua para servidor de IA.
enum LeitorLobby {
    static func texto(de imagem: UIImage) -> String {
        guard let cg = imagem.cgImage else { return "" }
        let pedido = VNRecognizeTextRequest()
        pedido.recognitionLevel = .accurate
        pedido.usesLanguageCorrection = false
        pedido.recognitionLanguages = ["pt-BR", "en-US"]
        let manipulador = VNImageRequestHandler(cgImage: cg, options: [:])
        try? manipulador.perform([pedido])
        let linhas = (pedido.results ?? []).compactMap { $0.topCandidates(1).first?.string }
        return linhas.joined(separator: " ")
    }
}
