import Foundation
import SwiftUI
import UIKit

struct DiagnosticoT12View: View {
    @ObservedObject var modelo: GuardModel
    @Environment(\.dismiss) private var dismiss
    @State private var texto = "aguardando"
    @State private var resumo = ""
    @State private var rodando = false

    var body: some View {
        NavigationStack {
            ScrollView {
                VStack(alignment: .leading, spacing: 12) {
                    Text(resumo.isEmpty ? "T12 — introspecção por camada" : resumo)
                        .font(.system(size: 13, weight: .semibold))
                        .foregroundStyle(Paleta.texto)
                    Text("Abra o Free Fire antes, volte para cá e execute. Cada execução é uma abertura; faça 30 por faixa de iOS.")
                        .font(.system(size: 10))
                        .foregroundStyle(Paleta.amarelo)
                    Text(texto)
                        .font(.system(size: 10, design: .monospaced))
                        .foregroundStyle(Paleta.fraco)
                        .textSelection(.enabled)
                        .frame(maxWidth: .infinity, alignment: .leading)
                }
                .padding(14)
            }
            .background(Paleta.fundo.ignoresSafeArea())
            .navigationTitle("Diagnóstico T12")
            .navigationBarTitleDisplayMode(.inline)
            .toolbar {
                ToolbarItem(placement: .cancellationAction) {
                    Button("Fechar") { dismiss() }
                }
                ToolbarItem(placement: .confirmationAction) {
                    Button(rodando ? "…" : "Executar") {
                        rodando = true
                        Task {
                            let saida = await modelo.rodarT12()
                            resumo = saida.resumo
                            texto = saida.jsonl
                            rodando = false
                        }
                    }
                    .disabled(rodando)
                }
            }
        }
    }
}

/// T12 — bancada de introspecção. Roda camada 0 e 1, grava JSONL por abertura e
/// envia para /diag/t12 (SKIP se o endpoint estiver fora).
enum DiagnosticoT12 {
    static func executar(deviceID: String, api: APIClient) async -> (jsonl: String, resumo: String) {
        let abertura = EstadoPersistente.contarAberturaT12()
        let inicio = Date()
        let resultado = await Task.detached(priority: .userInitiated) {
            Introspecao.medir(cdhashDisco: nil)
        }.value
        let duracao = Int(Date().timeIntervalSince(inicio) * 1000)

        var linhas: [String] = []
        func anotar(_ dicionario: [String: Any]) {
            if let dados = try? JSONSerialization.data(withJSONObject: dicionario,
                                                       options: [.sortedKeys]),
               let texto = String(data: dados, encoding: .utf8) {
                linhas.append(texto)
            }
        }
        anotar(["step": "resumo", "abertura": abertura,
                "capacidade": resultado.capacidade,
                "memoria_legivel": resultado.memoriaLegivel,
                "pid": resultado.pid, "errno": resultado.errno, "ms": duracao])
        for probe in resultado.probes {
            anotar(["step": probe.id, "status": probe.state.rawValue,
                    "detail": probe.detail, "family": probe.family,
                    "ts": Int(Date().timeIntervalSince1970 * 1000)])
        }
        let jsonl = linhas.joined(separator: "\n") + "\n"
        let caminho = salvar(jsonl, abertura: abertura)

        var status = "local"
        do {
            try await api.enviarT12(deviceId: deviceID,
                                    ios: UIDevice.current.systemVersion,
                                    maquina: maquinaHardware(),
                                    abertura: abertura, linhas: jsonl)
            status = "enviado"
        } catch {
            status = "SKIP: endpoint fora — arquivo em Documents"
        }

        let pass = resultado.probes.filter { $0.state == .ok }.count
        let resumo = "abertura \(abertura) · camada \(resultado.capacidade) · "
            + "\(pass)/\(resultado.probes.count) ok · \(duracao) ms · \(status)"
        _ = caminho
        return (jsonl + "# arquivo: \(caminho ?? "Documents")\n", resumo)
    }

    private static func salvar(_ jsonl: String, abertura: Int) -> String? {
        let documentos = FileManager.default.urls(for: .documentDirectory, in: .userDomainMask)[0]
        let url = documentos.appendingPathComponent("t12-\(abertura).jsonl")
        do {
            try jsonl.data(using: .utf8)?.write(to: url, options: .atomic)
            return url.path
        } catch {
            return nil
        }
    }

    private static func maquinaHardware() -> String {
        var tamanho = 0
        sysctlbyname("hw.machine", nil, &tamanho, nil, 0)
        var buffer = [CChar](repeating: 0, count: tamanho)
        sysctlbyname("hw.machine", &buffer, &tamanho, nil, 0)
        return String(cString: buffer)
    }
}
