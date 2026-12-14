import ReplayKit
import SwiftUI
import UIKit

enum Paleta {
    static let fundo = Color(red: 0.024, green: 0.027, blue: 0.035)
    static let cartao = Color(red: 0.047, green: 0.051, blue: 0.063)
    static let cartao2 = Color(red: 0.063, green: 0.071, blue: 0.094)
    static let borda = Color(red: 0.110, green: 0.118, blue: 0.145)
    static let texto = Color(red: 0.906, green: 0.914, blue: 0.933)
    static let fraco = Color(red: 0.486, green: 0.502, blue: 0.549)
    static let fraco2 = Color(red: 0.306, green: 0.322, blue: 0.365)
    static let acc = Color(red: 0.498, green: 0.831, blue: 0.961)
    static let verde = Color(red: 0.310, green: 0.831, blue: 0.541)
    static let amarelo = Color(red: 0.949, green: 0.722, blue: 0.294)
    static let vermelho = Color(red: 1.000, green: 0.420, blue: 0.420)

    static func cor(_ estado: ProbeState) -> Color {
        switch estado {
        case .ok: return verde
        case .indeterminado: return amarelo
        case .suspeito: return vermelho
        }
    }

    static func rotulo(_ estado: ProbeState) -> String {
        switch estado {
        case .ok: return "OK"
        case .indeterminado: return "INDETERMINADO"
        case .suspeito: return "SUSPEITO"
        }
    }
}

/// Logo pixelado no estilo Moonward — desenhado, sem asset.
struct PixelLogo: View {
    var cor: Color = Paleta.acc

    var body: some View {
        Canvas { contexto, tamanho in
            let grade: CGFloat = 12
            let celula = tamanho.width / grade
            var pontos: [(Int, Int)] = []
            for x in 4...7 { pontos.append((x, 1)) }
            for x in 3...8 { pontos.append((x, 2)) }
            for x in 2...9 { pontos.append((x, 3)); pontos.append((x, 4)) }
            for x in 3...8 { pontos.append((x, 5)) }
            for x in 4...7 { pontos.append((x, 6)) }
            pontos.append((5, 7)); pontos.append((6, 7))
            for x in 4...7 { pontos.append((x, 9)) }
            for (x, y) in pontos {
                let retangulo = CGRect(x: CGFloat(x) * celula, y: CGFloat(y) * celula,
                                       width: celula, height: celula)
                contexto.fill(Path(retangulo), with: .color(cor))
            }
        }
        .frame(width: 26, height: 26)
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
    @State private var aba = 0

    private let abas = ["STATUS", "PARTIDA", "ANEXO", "AJUSTES"]

    var body: some View {
        ZStack {
            Paleta.fundo.ignoresSafeArea()
            ScrollView {
                VStack(spacing: 12) {
                    topo
                    seletorAbas
                    conteudo
                    rodape
                }
                .padding(.horizontal, 16)
                .padding(.top, 10)
                .padding(.bottom, 26)
            }
        }
        .preferredColorScheme(.dark)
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

    // MARK: - topo

    private var topo: some View {
        HStack(spacing: 10) {
            PixelLogo()
            VStack(alignment: .leading, spacing: 2) {
                HStack(spacing: 0) {
                    Text("MOON").foregroundStyle(Paleta.texto)
                    Text(" GUARD").foregroundStyle(Paleta.acc)
                }
                .font(.custom("Archivo", size: 16).weight(.heavy))
                .tracking(2)
                Text("ANTI-CHEAT · JOGADOR")
                    .font(.custom("JetBrains Mono", size: 8).weight(.medium))
                    .tracking(1.2)
                    .foregroundStyle(Paleta.fraco2)
            }
            Spacer()
            HStack(spacing: 5) {
                Circle()
                    .fill(modelo.tunnel.ativo ? Paleta.verde : Paleta.vermelho)
                    .frame(width: 6, height: 6)
                    .shadow(color: (modelo.tunnel.ativo ? Paleta.verde : Paleta.vermelho).opacity(0.7),
                            radius: 4)
                Text(modelo.tunnel.ativo ? "TÚNEL" : "SEM TÚNEL")
                    .font(.custom("JetBrains Mono", size: 9).weight(.semibold))
                    .foregroundStyle(modelo.tunnel.ativo ? Paleta.verde : Paleta.vermelho)
            }
            Button {
                Task { await modelo.atualizar() }
            } label: {
                Image(systemName: "arrow.clockwise")
                    .font(.system(size: 13, weight: .semibold))
                    .foregroundStyle(Paleta.acc)
                    .frame(width: 30, height: 30)
                    .background(Paleta.cartao)
                    .clipShape(RoundedRectangle(cornerRadius: 8, style: .continuous))
                    .overlay(RoundedRectangle(cornerRadius: 8, style: .continuous)
                        .stroke(Paleta.borda, lineWidth: 1))
            }
            .disabled(modelo.coletando)
        }
    }

    private var seletorAbas: some View {
        HStack(spacing: 4) {
            ForEach(Array(abas.enumerated()), id: \.offset) { indice, titulo in
                Button {
                    withAnimation(.easeOut(duration: 0.15)) { aba = indice }
                } label: {
                    Text(titulo)
                        .font(.custom("JetBrains Mono", size: 9).weight(.semibold))
                        .tracking(0.8)
                        .frame(maxWidth: .infinity)
                        .padding(.vertical, 9)
                        .background(aba == indice ? Paleta.cartao2 : Color.clear)
                        .foregroundStyle(aba == indice ? Paleta.acc : Paleta.fraco)
                        .clipShape(RoundedRectangle(cornerRadius: 7, style: .continuous))
                        .overlay(RoundedRectangle(cornerRadius: 7, style: .continuous)
                            .stroke(aba == indice ? Paleta.acc.opacity(0.35) : Color.clear,
                                    lineWidth: 1))
                }
            }
        }
        .padding(4)
        .background(Paleta.cartao)
        .clipShape(RoundedRectangle(cornerRadius: 9, style: .continuous))
        .overlay(RoundedRectangle(cornerRadius: 9, style: .continuous)
            .stroke(Paleta.borda, lineWidth: 1))
    }

    @ViewBuilder
    private var conteudo: some View {
        switch aba {
        case 0: status
        case 1: partida
        case 2: anexo
        default: ajustes
        }
    }

    // MARK: - status

    private var status: some View {
        VStack(spacing: 12) {
            HStack(spacing: 10) {
                cartaoEstatistica("CONFIANÇA", Paleta.rotulo(modelo.estadoGeral),
                                  Paleta.cor(modelo.estadoGeral),
                                  "limiar 0,85 + 2 métodos")
                cartaoEstatistica("TÚNEL", modelo.tunnel.ativo ? "ATIVO" : "INATIVO",
                                  modelo.tunnel.ativo ? Paleta.verde : Paleta.vermelho,
                                  modelo.tunnel.descricao)
            }
            HStack(spacing: 10) {
                cartaoEstatistica("PROBES", "\(modelo.probes.count)",
                                  Paleta.texto, "\(modelo.probes.filter { $0.state == .suspeito }.count) suspeitos")
                cartaoEstatistica("PARTIDA", modelo.partidaAtual == nil ? "—" : "ATIVA",
                                  modelo.partidaAtual == nil ? Paleta.fraco : Paleta.acc,
                                  modelo.partidaAtual.map { String($0.prefix(12)) } ?? "nenhuma")
            }
            cartaoIndicadores
            botaoPrincipal
            legendaIniciar
            if let resultado = modelo.resultado { cartaoResultado(resultado) }
            if let erro = modelo.erro { cartaoErro(erro) }
        }
    }

    private func cartaoEstatistica(_ titulo: String, _ valor: String,
                                   _ cor: Color, _ sub: String) -> some View {
        VStack(alignment: .leading, spacing: 5) {
            Text(titulo)
                .font(.custom("JetBrains Mono", size: 8).weight(.semibold))
                .tracking(1.2)
                .foregroundStyle(Paleta.fraco2)
            Text(valor)
                .font(.custom("JetBrains Mono", size: 16).weight(.bold))
                .foregroundStyle(cor)
                .lineLimit(1)
                .minimumScaleFactor(0.7)
            Text(sub)
                .font(.custom("JetBrains Mono", size: 8))
                .foregroundStyle(Paleta.fraco)
                .lineLimit(1)
        }
        .frame(maxWidth: .infinity, alignment: .leading)
        .padding(11)
        .background(Paleta.cartao)
        .clipShape(RoundedRectangle(cornerRadius: 9, style: .continuous))
        .overlay(RoundedRectangle(cornerRadius: 9, style: .continuous)
            .stroke(Paleta.borda, lineWidth: 1))
    }

    private var cartaoIndicadores: some View {
        VStack(spacing: 0) {
            HStack {
                Text("INDICADORES")
                    .font(.custom("JetBrains Mono", size: 8).weight(.semibold))
                    .tracking(1.2)
                    .foregroundStyle(Paleta.fraco2)
                Spacer()
                Text(modelo.atualizadoEm.map {
                    $0.formatted(date: .omitted, time: .shortened)
                } ?? "—")
                    .font(.custom("JetBrains Mono", size: 8))
                    .foregroundStyle(Paleta.fraco2)
            }
            .padding(.horizontal, 12)
            .padding(.vertical, 9)
            ForEach(Array(modelo.indicadores.enumerated()), id: \.offset) { indice, item in
                HStack(spacing: 8) {
                    Circle()
                        .fill(Paleta.cor(item.estado))
                        .frame(width: 6, height: 6)
                        .shadow(color: Paleta.cor(item.estado).opacity(0.6), radius: 3)
                    Text(item.titulo)
                        .font(.custom("JetBrains Mono", size: 11))
                        .foregroundStyle(Paleta.texto)
                    Spacer()
                    Text(Paleta.rotulo(item.estado))
                        .font(.custom("JetBrains Mono", size: 8).weight(.semibold))
                        .padding(.horizontal, 7)
                        .padding(.vertical, 3)
                        .background(Paleta.cor(item.estado).opacity(0.12))
                        .foregroundStyle(Paleta.cor(item.estado))
                        .clipShape(Capsule())
                }
                .padding(.horizontal, 12)
                .padding(.vertical, 8)
                if indice < modelo.indicadores.count - 1 {
                    Rectangle().fill(Paleta.borda.opacity(0.6)).frame(height: 1)
                        .padding(.horizontal, 12)
                }
            }
        }
        .background(Paleta.cartao)
        .clipShape(RoundedRectangle(cornerRadius: 10, style: .continuous))
        .overlay(RoundedRectangle(cornerRadius: 10, style: .continuous)
            .stroke(Paleta.borda, lineWidth: 1))
    }

    private var botaoPrincipal: some View {
        Button {
            Task { await modelo.entrarNaFila() }
        } label: {
            HStack(spacing: 8) {
                if modelo.enviando || modelo.coletando {
                    ProgressView().tint(Paleta.fundo)
                }
                Text(modelo.enviando ? "ENVIANDO…" : "INICIAR")
                    .font(.custom("JetBrains Mono", size: 13).weight(.heavy))
                    .tracking(1.4)
            }
            .frame(maxWidth: .infinity)
            .padding(.vertical, 15)
            .background(modelo.podeEntrar ? Paleta.acc : Paleta.cartao2)
            .foregroundStyle(modelo.podeEntrar ? Paleta.fundo : Paleta.fraco2)
            .clipShape(RoundedRectangle(cornerRadius: 9, style: .continuous))
            .overlay(RoundedRectangle(cornerRadius: 9, style: .continuous)
                .stroke(modelo.podeEntrar ? Paleta.acc.opacity(0.5) : Paleta.borda, lineWidth: 1))
        }
        .disabled(!modelo.podeEntrar)
    }

    private var legendaIniciar: some View {
        Text("abre o Free Fire · fica em segundo plano · não feche, senão é W.O.")
            .font(.custom("JetBrains Mono", size: 8))
            .foregroundStyle(Paleta.fraco2)
            .multilineTextAlignment(.center)
            .frame(maxWidth: .infinity)
    }

    private func cartaoErro(_ texto: String) -> some View {
        HStack(alignment: .top, spacing: 8) {
            Text("!")
                .font(.custom("JetBrains Mono", size: 10).weight(.heavy))
                .foregroundStyle(Paleta.vermelho)
            Text(texto)
                .font(.custom("JetBrains Mono", size: 10))
                .foregroundStyle(Paleta.vermelho.opacity(0.9))
                .frame(maxWidth: .infinity, alignment: .leading)
        }
        .padding(11)
        .background(Paleta.vermelho.opacity(0.08))
        .clipShape(RoundedRectangle(cornerRadius: 9, style: .continuous))
        .overlay(RoundedRectangle(cornerRadius: 9, style: .continuous)
            .stroke(Paleta.vermelho.opacity(0.3), lineWidth: 1))
    }

    private func cartaoResultado(_ resultado: VereditoResp) -> some View {
        let decisao = resultado.estado.lowercased()
        let cor: Color = decisao == "banido" ? Paleta.vermelho
            : (decisao == "em_checagem" ? Paleta.amarelo : Paleta.verde)
        let titulo: String = decisao == "banido" ? "BANIDO — W.O."
            : (decisao == "em_checagem" ? "EM CHECAGEM" : "LIBERADA")

        return VStack(alignment: .leading, spacing: 7) {
            HStack {
                Text(titulo)
                    .font(.custom("JetBrains Mono", size: 11).weight(.heavy))
                    .tracking(1)
                    .foregroundStyle(cor)
                Spacer()
                Text(String(format: "%.3f", resultado.confidence))
                    .font(.custom("JetBrains Mono", size: 12).weight(.semibold))
                    .foregroundStyle(cor)
            }
            if let motivo = resultado.motivo, !motivo.isEmpty {
                Text(motivo)
                    .font(.custom("JetBrains Mono", size: 10))
                    .foregroundStyle(Paleta.fraco)
            }
            if let partida = resultado.matchId {
                Text("match " + partida)
                    .font(.custom("JetBrains Mono", size: 9))
                    .foregroundStyle(Paleta.fraco2)
            }
        }
        .frame(maxWidth: .infinity, alignment: .leading)
        .padding(12)
        .background(cor.opacity(0.08))
        .clipShape(RoundedRectangle(cornerRadius: 10, style: .continuous))
        .overlay(RoundedRectangle(cornerRadius: 10, style: .continuous)
            .stroke(cor.opacity(0.35), lineWidth: 1))
    }

    // MARK: - partida

    private var partida: some View {
        VStack(spacing: 12) {
            if let atual = modelo.partidaAtual {
                VStack(alignment: .leading, spacing: 9) {
                    Text("PARTIDA EM ANDAMENTO")
                        .font(.custom("JetBrains Mono", size: 8).weight(.semibold))
                        .tracking(1.2)
                        .foregroundStyle(Paleta.fraco2)
                    Text(atual)
                        .font(.custom("JetBrains Mono", size: 12))
                        .foregroundStyle(Paleta.acc)
                        .textSelection(.enabled)
                    Text("Gravação e admissão sob regra do servidor. Encerre ao fim da partida para a reamostragem obrigatória.")
                        .font(.custom("JetBrains Mono", size: 10))
                        .foregroundStyle(Paleta.fraco)
                }
                .frame(maxWidth: .infinity, alignment: .leading)
                .padding(12)
                .background(Paleta.cartao)
                .clipShape(RoundedRectangle(cornerRadius: 10, style: .continuous))
                .overlay(RoundedRectangle(cornerRadius: 10, style: .continuous)
                    .stroke(Paleta.borda, lineWidth: 1))
                Button {
                    Task { await modelo.encerrarPartida() }
                } label: {
                    Text(modelo.enviando ? "REENVIANDO…" : "ENCERRAR PARTIDA")
                        .font(.custom("JetBrains Mono", size: 11).weight(.heavy))
                        .tracking(1)
                        .frame(maxWidth: .infinity)
                        .padding(.vertical, 14)
                        .background(Paleta.cartao2)
                        .foregroundStyle(Paleta.texto)
                        .clipShape(RoundedRectangle(cornerRadius: 9, style: .continuous))
                        .overlay(RoundedRectangle(cornerRadius: 9, style: .continuous)
                            .stroke(Paleta.borda, lineWidth: 1))
                }
                .disabled(modelo.enviando)
            } else {
                vazio("Nenhuma partida em andamento", "Entre na fila para abrir admissão.")
            }
            if let resultado = modelo.resultado { cartaoResultado(resultado) }
        }
    }

    // MARK: - anexo

    private var anexo: some View {
        VStack(spacing: 12) {
            botaoAnexo("PRINT DO LOBBY", "Foto do lobby com OCR — prova de tela",
                       icone: "photo.badge.plus") { mostrarLobby = true }
            botaoAnexo(gravador.gravando ? "PARAR GRAVAÇÃO" : "GRAVAR PARTIDA",
                       "ReplayKit · disputa e revisão",
                       icone: gravador.gravando ? "stop.circle" : "record.circle") {
                gravador.alternar()
            }
            botaoAnexo("RELATÓRIO", "Último veredito assinado pelo servidor",
                       icone: "doc.text") { mostrarRelatorio = true }
                .opacity(modelo.relatorio.isEmpty ? 0.45 : 1)
                .disabled(modelo.relatorio.isEmpty)
        }
    }

    private func botaoAnexo(_ titulo: String, _ sub: String, icone: String,
                            acao: @escaping () -> Void) -> some View {
        Button(action: acao) {
            HStack(spacing: 11) {
                Image(systemName: icone)
                    .font(.system(size: 16, weight: .semibold))
                    .foregroundStyle(Paleta.acc)
                    .frame(width: 30)
                VStack(alignment: .leading, spacing: 2) {
                    Text(titulo)
                        .font(.custom("JetBrains Mono", size: 11).weight(.heavy))
                        .tracking(1)
                        .foregroundStyle(Paleta.texto)
                    Text(sub)
                        .font(.custom("JetBrains Mono", size: 9))
                        .foregroundStyle(Paleta.fraco)
                }
                Spacer()
                Image(systemName: "chevron.right")
                    .font(.system(size: 10, weight: .semibold))
                    .foregroundStyle(Paleta.fraco2)
            }
            .padding(12)
            .background(Paleta.cartao)
            .clipShape(RoundedRectangle(cornerRadius: 10, style: .continuous))
            .overlay(RoundedRectangle(cornerRadius: 10, style: .continuous)
                .stroke(Paleta.borda, lineWidth: 1))
        }
    }

    // MARK: - ajustes

    private var ajustes: some View {
        VStack(spacing: 12) {
            cartaoInfo("SESSÃO", [
                ("jogador", modelo.jogador.isEmpty ? "sem vínculo" : modelo.jogador),
                ("túnel", modelo.tunnel.descricao),
                ("tier", (Bundle.main.object(forInfoDictionaryKey: "FFGuardTier") as? String) ?? "mobile"),
                ("declaração", (Bundle.main.object(forInfoDictionaryKey: "FFGuardDeclaracao") as? String) ?? "mobile"),
            ])
            if let horas = modelo.perfilHoras {
                HStack(spacing: 8) {
                    Image(systemName: horas < 48 ? "exclamationmark.triangle.fill" : "checkmark.seal.fill")
                        .font(.system(size: 12))
                        .foregroundStyle(horas < 48 ? Paleta.amarelo : Paleta.verde)
                    Text(String(format: "assinatura do guard expira em %.0f h", horas))
                        .font(.custom("JetBrains Mono", size: 10))
                        .foregroundStyle(horas < 48 ? Paleta.amarelo : Paleta.fraco)
                    Spacer()
                }
                .padding(11)
                .background((horas < 48 ? Paleta.amarelo : Paleta.verde).opacity(0.08))
                .clipShape(RoundedRectangle(cornerRadius: 9, style: .continuous))
            }
            VStack(spacing: 8) {
                if (Bundle.main.object(forInfoDictionaryKey: "DiagT1") as? Bool) == true {
                    botaoAnexo("DIAGNÓSTICO T1", "13 passos · cdhash × cron",
                               icone: "checklist") { mostrarT1 = true }
                }
                if (Bundle.main.object(forInfoDictionaryKey: "DiagT12") as? Bool) == true {
                    botaoAnexo("DIAGNÓSTICO T12", "camada 0/1 · bancada",
                               icone: "waveform.path.ecg") { mostrarT12 = true }
                }
                botaoAnexo("DIAGNÓSTICO 13.1", "sandbox e leitura do bundle",
                           icone: "stethoscope") {
                    textoDiagnostico = SandboxCheck.executar()
                    mostrarDiagnostico = true
                }
            }
            Text("MOON GUARD · decisão server-side · evidência com hash · v\(Bundle.main.infoDictionary?["CFBundleShortVersionString"] as? String ?? "1.0")")
                .font(.custom("JetBrains Mono", size: 8))
                .foregroundStyle(Paleta.fraco2)
                .multilineTextAlignment(.center)
                .padding(.top, 4)
        }
    }

    private func cartaoInfo(_ titulo: String, _ linhas: [(String, String)]) -> some View {
        VStack(alignment: .leading, spacing: 7) {
            Text(titulo)
                .font(.custom("JetBrains Mono", size: 8).weight(.semibold))
                .tracking(1.2)
                .foregroundStyle(Paleta.fraco2)
            ForEach(linhas.indices, id: \.self) { indice in
                let linha = linhas[indice]
                HStack {
                    Text(linha.0)
                        .font(.custom("JetBrains Mono", size: 9))
                        .foregroundStyle(Paleta.fraco)
                    Spacer()
                    Text(linha.1)
                        .font(.custom("JetBrains Mono", size: 9).weight(.semibold))
                        .foregroundStyle(Paleta.texto)
                        .lineLimit(1)
                }
            }
        }
        .frame(maxWidth: .infinity, alignment: .leading)
        .padding(12)
        .background(Paleta.cartao)
        .clipShape(RoundedRectangle(cornerRadius: 10, style: .continuous))
        .overlay(RoundedRectangle(cornerRadius: 10, style: .continuous)
            .stroke(Paleta.borda, lineWidth: 1))
    }

    private func vazio(_ titulo: String, _ sub: String) -> some View {
        VStack(spacing: 5) {
            Text(titulo)
                .font(.custom("JetBrains Mono", size: 11).weight(.semibold))
                .foregroundStyle(Paleta.fraco)
            Text(sub)
                .font(.custom("JetBrains Mono", size: 9))
                .foregroundStyle(Paleta.fraco2)
        }
        .frame(maxWidth: .infinity)
        .padding(.vertical, 26)
        .background(Paleta.cartao)
        .clipShape(RoundedRectangle(cornerRadius: 10, style: .continuous))
        .overlay(RoundedRectangle(cornerRadius: 10, style: .continuous)
            .stroke(Paleta.borda, lineWidth: 1))
    }

    private var rodape: some View {
        VStack(spacing: 3) {
            Text(modelo.atualizadoEm.map {
                "medido às " + $0.formatted(date: .omitted, time: .standard)
            } ?? "aguardando primeira medição")
                .font(.custom("JetBrains Mono", size: 8))
                .foregroundStyle(Paleta.fraco2)
            Text("iOS 18+ · o servidor decide · MOON GUARD")
                .font(.custom("JetBrains Mono", size: 8))
                .foregroundStyle(Paleta.fraco2.opacity(0.7))
        }
        .padding(.top, 6)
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
                    .font(.custom("JetBrains Mono", size: 11))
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
