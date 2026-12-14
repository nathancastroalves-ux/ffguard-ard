import ReplayKit
import SwiftUI
import UIKit

enum Paleta {
    static let fundo = Color(red: 0.043, green: 0.059, blue: 0.078)
    static let cartao = Color(red: 0.071, green: 0.102, blue: 0.137)
    static let borda = Color(red: 0.118, green: 0.157, blue: 0.200)
    static let texto = Color(red: 0.910, green: 0.933, blue: 0.961)
    static let fraco = Color(red: 0.545, green: 0.612, blue: 0.690)
    static let verde = Color(red: 0.208, green: 0.816, blue: 0.498)
    static let amarelo = Color(red: 0.910, green: 0.694, blue: 0.235)
    static let vermelho = Color(red: 0.910, green: 0.361, blue: 0.361)

    static func cor(_ estado: ProbeState) -> Color {
        switch estado {
        case .ok: return verde
        case .indeterminado: return amarelo
        case .suspeito: return vermelho
        }
    }

    static func rotulo(_ estado: ProbeState) -> String {
        switch estado {
        case .ok: return "ok"
        case .indeterminado: return "indeterminado"
        case .suspeito: return "suspeito"
        }
    }
}

struct GuardView: View {
    @StateObject private var modelo = GuardModel()
    @StateObject private var gravador = Gravador()
    @State private var mostrarRelatorio = false
    @State private var mostrarDiagnostico = false
    @State private var mostrarLobby = false
    @State private var mostrarT1 = false
    @State private var mostrarT12 = false
    @State private var textoDiagnostico = ""

    var body: some View {
        NavigationStack {
            ScrollView {
                VStack(spacing: 12) {
                    cabecalho
                    cartaoIndicadores
                    botaoPrincipal
                    if let resultado = modelo.resultado { cartaoResultado(resultado) }
                    if modelo.partidaAtual != nil { botaoEncerrar }
                    if let erro = modelo.erro { cartaoErro(erro) }
                    rodape
                }
                .padding(16)
            }
            .background(Paleta.fundo.ignoresSafeArea())
            .navigationTitle("Guard FF")
            .navigationBarTitleDisplayMode(.inline)
            .toolbar {
                ToolbarItem(placement: .topBarLeading) {
                    Button {
                        Task { await modelo.atualizar() }
                    } label: {
                        Image(systemName: "arrow.clockwise")
                    }
                    .disabled(modelo.coletando)
                }
                ToolbarItem(placement: .topBarTrailing) {
                    Menu {
                        Button {
                            mostrarRelatorio = true
                        } label: {
                            Label("Relatório", systemImage: "doc.text")
                        }
                        .disabled(modelo.relatorio.isEmpty)

                        Button {
                            mostrarLobby = true
                        } label: {
                            Label("Print do lobby", systemImage: "photo.badge.plus")
                        }

                        if (Bundle.main.object(forInfoDictionaryKey: "DiagT12") as? Bool) == true {
                            Button {
                                mostrarT12 = true
                            } label: {
                                Label("Diagnóstico T12", systemImage: "waveform.path.ecg")
                            }
                        }
                        if (Bundle.main.object(forInfoDictionaryKey: "DiagT1") as? Bool) == true {
                            Button {
                                mostrarT1 = true
                            } label: {
                                Label("Diagnóstico T1", systemImage: "checklist")
                            }
                        }

                        Button {
                            textoDiagnostico = SandboxCheck.executar()
                            mostrarDiagnostico = true
                        } label: {
                            Label("Diagnóstico 13.1", systemImage: "stethoscope")
                        }

                        Button {
                            gravador.alternar()
                        } label: {
                            Label(
                                gravador.gravando ? "Parar gravação" : "Gravar partida",
                                systemImage: gravador.gravando ? "stop.circle" : "record.circle"
                            )
                        }
                    } label: {
                        Image(systemName: "ellipsis.circle")
                    }
                }
            }
        }
        .task { await modelo.atualizar() }
        .sheet(isPresented: $mostrarRelatorio) {
            RelatorioView(texto: modelo.relatorio)
        }
        .sheet(isPresented: $mostrarDiagnostico) {
            RelatorioView(texto: textoDiagnostico, titulo: "Diagnóstico 13.1")
        }
        .sheet(isPresented: $mostrarLobby) {
            AnexoLobby(modelo: modelo)
        }
        .sheet(isPresented: $mostrarT1) {
            DiagnosticoT1View(modelo: modelo)
        }
        .sheet(isPresented: $mostrarT12) {
            DiagnosticoT12View(modelo: modelo)
        }
        .sheet(item: $gravador.preview) { item in
            PreviewGravacao(controller: item.controller)
        }
    }

    private var cabecalho: some View {
        HStack(alignment: .center) {
            VStack(alignment: .leading, spacing: 3) {
                Text("Modo guarda")
                    .font(.system(size: 21, weight: .semibold))
                    .foregroundStyle(Paleta.texto)
                Text(modelo.jogador.isEmpty ? "sem jogador vinculado" : "jogador \(modelo.jogador.prefix(8))")
                    .font(.system(size: 12))
                    .foregroundStyle(Paleta.fraco)
            }
            Spacer()
            Text(modelo.tunnel.ativo ? "TÚNEL ATIVO" : modelo.tunnel.descricao.uppercased())
                .font(.system(size: 10, weight: .bold))
                .padding(.horizontal, 10)
                .padding(.vertical, 6)
                .background((modelo.tunnel.ativo ? Paleta.verde : Paleta.vermelho).opacity(0.15))
                .foregroundStyle(modelo.tunnel.ativo ? Paleta.verde : Paleta.vermelho)
                .clipShape(Capsule())
        }
        .overlay(alignment: .bottomLeading) {
            if let horas = modelo.perfilHoras, horas < 48 {
                Text(String(format: "assinatura expira em %.0f h — renove fora da partida", horas))
                    .font(.system(size: 10, weight: .medium))
                    .foregroundStyle(Paleta.amarelo)
                    .offset(y: 16)
            }
        }
        .padding(.bottom, 4)
    }

    private var cartaoIndicadores: some View {
        VStack(spacing: 0) {
            ForEach(Array(modelo.indicadores.enumerated()), id: \.offset) { indice, item in
                HStack(spacing: 10) {
                    Circle()
                        .fill(Paleta.cor(item.estado))
                        .frame(width: 8, height: 8)
                    Text(item.titulo)
                        .font(.system(size: 14))
                        .foregroundStyle(Paleta.texto)
                    Spacer()
                    Text(Paleta.rotulo(item.estado))
                        .font(.system(size: 11, weight: .medium))
                        .foregroundStyle(Paleta.cor(item.estado))
                }
                .padding(.vertical, 8)
                if indice < modelo.indicadores.count - 1 {
                    Divider().overlay(Paleta.borda)
                }
            }
        }
        .padding(.horizontal, 14)
        .padding(.vertical, 6)
        .background(Paleta.cartao)
        .clipShape(RoundedRectangle(cornerRadius: 14, style: .continuous))
        .overlay(
            RoundedRectangle(cornerRadius: 14, style: .continuous)
                .stroke(Paleta.borda, lineWidth: 1)
        )
    }

    private var botaoPrincipal: some View {
        Button {
            Task { await modelo.entrarNaFila() }
        } label: {
            HStack(spacing: 8) {
                if modelo.enviando || modelo.coletando {
                    ProgressView().tint(Paleta.fundo)
                }
                Text(modelo.enviando ? "ENVIANDO…" : "ENTRAR NA FILA")
                    .font(.system(size: 16, weight: .bold))
                    .tracking(0.6)
            }
            .frame(maxWidth: .infinity)
            .padding(.vertical, 18)
            .background(modelo.podeEntrar ? Paleta.verde : Color(red: 0.102, green: 0.137, blue: 0.180))
            .foregroundStyle(modelo.podeEntrar ? Color(red: 0.016, green: 0.078, blue: 0.047) : Paleta.fraco)
            .clipShape(RoundedRectangle(cornerRadius: 14, style: .continuous))
        }
        .disabled(!modelo.podeEntrar)
        .padding(.top, 4)
    }

    private func cartaoErro(_ texto: String) -> some View {
        Text(texto)
            .font(.system(size: 13))
            .foregroundStyle(Paleta.vermelho)
            .frame(maxWidth: .infinity, alignment: .leading)
            .padding(12)
            .background(Paleta.vermelho.opacity(0.10))
            .clipShape(RoundedRectangle(cornerRadius: 10, style: .continuous))
    }

    private func cartaoResultado(_ resultado: VereditoResp) -> some View {
        let decisao = resultado.estado.lowercased()
        let cor: Color = decisao == "banido" ? Paleta.vermelho
            : (decisao == "em_checagem" ? Paleta.amarelo : Paleta.verde)
        let titulo: String = decisao == "banido" ? "BANIDO — W.O."
            : (decisao == "em_checagem" ? "EM CHECAGEM" : "LIBERADA")

        return VStack(alignment: .leading, spacing: 8) {
            HStack {
                Text(titulo)
                    .font(.system(size: 15, weight: .bold))
                    .foregroundStyle(cor)
                Spacer()
                Text(String(format: "%.2f", resultado.confidence))
                    .font(.system(size: 13, weight: .semibold, design: .monospaced))
                    .foregroundStyle(cor)
            }
            if let motivo = resultado.motivo, !motivo.isEmpty {
                Text(motivo)
                    .font(.system(size: 12))
                    .foregroundStyle(Paleta.fraco)
            }
            if let partida = resultado.matchId {
                Text("partida \(partida)")
                    .font(.system(size: 11, design: .monospaced))
                    .foregroundStyle(Paleta.fraco)
            }
        }
        .frame(maxWidth: .infinity, alignment: .leading)
        .padding(14)
        .background(cor.opacity(0.10))
        .clipShape(RoundedRectangle(cornerRadius: 12, style: .continuous))
    }

    private var botaoEncerrar: some View {
        Button {
            Task { await modelo.encerrarPartida() }
        } label: {
            Text(modelo.enviando ? "REENVIANDO…" : "ENCERRAR PARTIDA")
                .font(.system(size: 15, weight: .semibold))
                .frame(maxWidth: .infinity)
                .padding(.vertical, 14)
                .background(Paleta.cartao)
                .foregroundStyle(Paleta.texto)
                .clipShape(RoundedRectangle(cornerRadius: 12, style: .continuous))
                .overlay(
                    RoundedRectangle(cornerRadius: 12, style: .continuous)
                        .stroke(Paleta.borda, lineWidth: 1)
                )
        }
        .disabled(modelo.enviando)
    }

    private var rodape: some View {
        VStack(spacing: 4) {
            if let quando = modelo.atualizadoEm {
                Text("medido às " + quando.formatted(date: .omitted, time: .standard))
                    .font(.system(size: 11))
                    .foregroundStyle(Paleta.fraco)
            }
            Text("iOS 18+ · o servidor decide · Guard FF")
                .font(.system(size: 10))
                .foregroundStyle(Paleta.fraco.opacity(0.7))
        }
        .padding(.top, 10)
    }
}

struct RelatorioView: View {
    let texto: String
    var titulo: String = "Relatório"
    @Environment(\.dismiss) private var dismiss

    var body: some View {
        NavigationStack {
            ScrollView {
                Text(texto.isEmpty ? "sem relatório" : texto)
                    .font(.system(size: 11, design: .monospaced))
                    .foregroundStyle(Paleta.texto)
                    .textSelection(.enabled)
                    .frame(maxWidth: .infinity, alignment: .leading)
                    .padding(14)
            }
            .background(Paleta.fundo.ignoresSafeArea())
            .navigationTitle(titulo)
            .navigationBarTitleDisplayMode(.inline)
            .toolbar {
                ToolbarItem(placement: .cancellationAction) {
                    Button("Fechar") { dismiss() }
                }
                ToolbarItem(placement: .confirmationAction) {
                    Button("Copiar") { UIPasteboard.general.string = texto }
                }
            }
        }
    }
}

struct PreviewGravacao: UIViewControllerRepresentable {
    let controller: RPPreviewViewController

    func makeUIViewController(context: Context) -> RPPreviewViewController { controller }

    func updateUIViewController(_ uiViewController: RPPreviewViewController, context: Context) {}
}
