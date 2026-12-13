import CryptoKit
import Foundation
import Security
import SwiftUI
import UIKit

/// T1 — diagnóstico de sandbox e cdhash. Build com `DiagT1 = YES`, tela própria.
/// Grava um JSONL por execução e envia assinado para `/diag/t1`.
struct EtapaT1: Codable {
    var step: Int
    var ts_ms: Int
    var status: String
    var valor: String
    var errno: Int32
    var dur_us: Int
    var obs: String
}

struct DiagnosticoT1View: View {
    @ObservedObject var modelo: GuardModel
    @Environment(\.dismiss) private var dismiss
    @State private var texto = "aguardando"
    @State private var resumo = ""
    @State private var rodando = false

    var body: some View {
        NavigationStack {
            ScrollView {
                VStack(alignment: .leading, spacing: 12) {
                    Text(resumo.isEmpty ? "T1 — sandbox e cdhash" : resumo)
                        .font(.system(size: 13, weight: .semibold))
                        .foregroundStyle(Paleta.texto)
                    Text(texto)
                        .font(.system(size: 10, design: .monospaced))
                        .foregroundStyle(Paleta.fraco)
                        .textSelection(.enabled)
                        .frame(maxWidth: .infinity, alignment: .leading)
                }
                .padding(14)
            }
            .background(Paleta.fundo.ignoresSafeArea())
            .navigationTitle("Diagnóstico T1")
            .navigationBarTitleDisplayMode(.inline)
            .toolbar {
                ToolbarItem(placement: .cancellationAction) {
                    Button("Fechar") { dismiss() }
                }
                ToolbarItem(placement: .confirmationAction) {
                    Button(rodando ? "…" : "Executar") {
                        rodando = true
                        Task {
                            let saida = await modelo.rodarT1()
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

enum DiagnosticoT1 {
    static let familia: [String: String] = [
        "iPhone11": "A12", "iPhone12": "A13", "iPhone13": "A14", "iPhone14": "A15",
        "iPhone15": "A16", "iPhone16": "A17", "iPhone17": "A18", "iPhone18": "A19",
    ]

    static func executar(deviceID: String, api: APIClient) async -> (jsonl: String, resumo: String) {
        var etapas: [EtapaT1] = []
        let inicioTotal = Date()

        func registrar(_ step: Int, _ status: String, _ valor: String,
                       _ errno: Int32 = 0, _ dur: Int = 0, _ obs: String = "") {
            etapas.append(EtapaT1(step: step,
                                  ts_ms: Int(Date().timeIntervalSince1970 * 1000),
                                  status: status, valor: valor, errno: errno,
                                  dur_us: dur, obs: obs))
        }

        // 1 — identidade do aparelho
        let maquina = maquinaHardware()
        let chip = familia[(maquina as NSString).substring(to: min(8, maquina.count))] ?? "desconhecido"
        registrar(1, "PASS",
                  "modelo=\(UIDevice.current.model) maquina=\(maquina) ios=\(UIDevice.current.systemVersion)"
                  + " chip=\(chip) risco_alto=\(riscoAlto(maquina: maquina))",
                  0, 0, "identificador=\(UIDevice.current.identifierForVendor?.uuidString.prefix(8) ?? "-")")

        guard let app = AppLookup.freeFire(), let bundle = app.url else {
            registrar(2, "FAIL", "bundle não localizado via LSApplicationWorkspace", 0, 0, "sandbox ou app ausente")
            return finalizar(etapas, deviceID: deviceID, api: api, inicio: inicioTotal)
        }
        registrar(2, "PASS", bundle.path)

        // 3 — SecStaticCodeCreateWithPath
        var code: SecStaticCode?
        let criado = SecStaticCodeCreateWithPath(bundle as CFURL, SecCSFlags(rawValue: 0), &code)
        registrar(3, criado == errSecSuccess ? "PASS" : "FAIL",
                  "OSStatus=\(criado)", criado,
                  0, criado == -67062 ? "errSecCSUnsigned: bundle sem assinatura válida" : "")
        guard criado == errSecSuccess, let code else {
            return finalizar(etapas, deviceID: deviceID, api: api, inicio: inicioTotal)
        }

        // 4–5 — signing information e cdhash em hex maiúsculo
        var info: CFDictionary?
        let copiou = SecCodeCopySigningInformation(
            code, SecCSFlags(rawValue: UInt32(kSecCSSigningInformation)), &info
        )
        var cdhashHex = ""
        if let d = info as? [String: Any] {
            if let unico = d[kSecCodeInfoUnique as String] as? Data {
                cdhashHex = unico.prefix(20).map { String(format: "%02X", $0) }.joined()
            }
            let team = (d[kSecCodeInfoTeamIdentifier as String] as? String) ?? "-"
            let cdhashes = (d["cdhashes"] as? [Data])?.map { $0.prefix(20).map { String(format: "%02X", $0) }.joined() }
            registrar(4, "PASS", "team=\(team) cdhashes=\(cdhashes?.count ?? 0)",
                      copiou, 0, cdhashes?.joined(separator: ",") ?? "")
        } else {
            registrar(4, "FAIL", "sem signing information", copiou)
        }
        registrar(5, cdhashHex.count == 40 ? "PASS" : "FAIL",
                  cdhashHex, 0, 0, cdhashHex.isEmpty ? "kSecCodeInfoUnique ausente" : "")

        // 6 — stat do Mach-O
        let plistURL = bundle.appendingPathComponent("Info.plist")
        let plist = NSDictionary(contentsOf: plistURL) as? [String: Any]
        let executavel = (plist?["CFBundleExecutable"] as? String)
            ?? bundle.deletingPathExtension().lastPathComponent
        let exeURL = bundle.appendingPathComponent(executavel)
        var tamanhoArquivo: Int64 = 0
        if let atributos = try? FileManager.default.attributesOfItem(atPath: exeURL.path),
           let tamanho = atributos[.size] as? Int64 {
            tamanhoArquivo = tamanho
            registrar(6, "PASS", "tamanho=\(tamanho)", 0, 0,
                      "mtime=\(atributos[.modificationDate] as? Date ?? Date())")
        } else {
            registrar(6, "FAIL", "stat falhou", errno, 0, "errno 1 EPERM = negação de sandbox")
        }

        // 7 — parser próprio: __TEXT e LC_CODE_SIGNATURE
        guard let cabecalho = try? Data(contentsOf: exeURL, options: .mappedIfSafe).prefix(65536) else {
            registrar(7, "FAIL", "não consegui ler o cabeçalho", errno)
            return finalizar(etapas, deviceID: deviceID, api: api, inicio: inicioTotal)
        }
        let dados = Data(cabecalho)
        let ncmds = inteiro32(dados, 16)
        var posicao = 32
        var textoTamanho: UInt64 = 0
        var textoOffset: UInt64 = 0
        var assinaturaOffset: UInt32 = 0
        var assinaturaTamanho: UInt32 = 0
        for _ in 0..<min(Int(ncmds), 4096) {
            guard posicao + 8 <= dados.count else { break }
            let cmd = inteiro32(dados, posicao)
            let cmdsize = Int(inteiro32(dados, posicao + 4))
            guard cmdsize >= 8 else { break }
            if cmd == 0x19, posicao + 56 <= dados.count {
                let nome = String(decoding: dados[(posicao + 8)..<(posicao + 24)].prefix { $0 != 0 }, as: UTF8.self)
                if nome == "__TEXT" {
                    textoOffset = UInt64(inteiro64(dados, posicao + 32))
                    textoTamanho = UInt64(inteiro64(dados, posicao + 48))
                }
            } else if cmd == 0x1D, posicao + 16 <= dados.count {
                assinaturaOffset = inteiro32(dados, posicao + 8)
                assinaturaTamanho = inteiro32(dados, posicao + 12)
            }
            posicao += cmdsize
        }
        registrar(7, textoTamanho > 0 ? "PASS" : "FAIL",
                  "__TEXT fileoff=\(textoOffset) filesize=\(textoTamanho) sig=\(assinaturaOffset)+\(assinaturaTamanho)",
                  0, 0, textoTamanho > 0 ? "" : "parser não achou __TEXT")

        // 8 — CodeDirectory e cdhash recalculado
        if assinaturaTamanho > 0,
           let blob = try? Data(contentsOf: exeURL, options: .mappedIfSafe),
           Int(assinaturaOffset) + Int(assinaturaTamanho) <= blob.count {
            let assinatura = blob.subdata(in: Int(assinaturaOffset)..<(Int(assinaturaOffset) + Int(assinaturaTamanho)))
            if assinatura.count >= 12, inteiro32BE(assinatura, 0) == 0xFADE0CC0 {
                let quantidade = Int(inteiro32BE(assinatura, 8))
                var achou = false
                for i in 0..<min(quantidade, 16) {
                    let base = 12 + i * 8
                    guard base + 8 <= assinatura.count else { break }
                    let deslocamento = Int(inteiro32BE(assinatura, base + 4))
                    guard deslocamento + 44 <= assinatura.count,
                          inteiro32BE(assinatura, deslocamento) == 0xFADE0C02 else { continue }
                    achou = true
                    let codeLimit = Int(inteiro32BE(assinatura, deslocamento + 32))
                    let hashType = assinatura[deslocamento + 37]
                    let limite = min(codeLimit, blob.count)
                    let digest = SHA256.hash(data: blob.prefix(limite))
                    let calculado = digest.prefix(20).map { String(format: "%02X", $0) }.joined()
                    let igual = calculado == cdhashHex
                    registrar(8, igual ? "PASS" : "FAIL",
                              "codeLimit=\(codeLimit) hashType=\(hashType) cdhash=\(calculado)",
                              0, 0, igual ? "" : "cdhash calculado difere do Security"
                              + (codeLimit > Int(tamanhoArquivo) ? " — codeLimit > filesize: parser errado" : ""))
                    break
                }
                if !achou {
                    registrar(8, "FAIL", "CodeDirectory 0xfade0c02 ausente", 0, 0, "magic não encontrado")
                }
            } else {
                registrar(8, "FAIL", "SuperBlob inválido", 0, 0, "magic 0xfade0cc0 não encontrado")
            }
        } else {
            registrar(8, "FAIL", "assinatura ilegível", 0, 0, "sandbox ou offset inválido")
        }

        // 9 — 53 faixas dentro do __TEXT
        var lidas = 0
        var duracaoTotal = 0
        var zeradas = 0
        let faixas = planejarFaixas(textoOffset: textoOffset, textoTamanho: textoTamanho)
        for (indice, faixa) in faixas.enumerated() {
            let inicio = Date()
            if let medida = try? Hashing.faixa(exeURL, offset: Int64(faixa.offset), length: faixa.length) {
                let dur = Int(Date().timeIntervalSince(inicio) * 1_000_000)
                duracaoTotal += dur
                lidas += 1
                let zeros = SHA256.hash(data: Data(repeating: 0, count: faixa.length))
                let hashZeros = zeros.prefix(20).map { String(format: "%02X", $0) }.joined()
                if medida.hex.uppercased().hasPrefix(hashZeros.prefix(40)) { zeradas += 1 }
                registrar(9, "PASS", "faixa[\(indice)] off=\(faixa.offset) len=\(faixa.length) "
                          + "sha=\(medida.hex.prefix(16))", 0, dur, "")
            } else {
                registrar(9, "FAIL", "faixa[\(indice)] falhou", errno, 0, "leitura parcial")
            }
        }
        registrar(9, lidas == faixas.count ? "PASS" : "FAIL",
                  "lidas=\(lidas)/\(faixas.count) dur_total_us=\(duracaoTotal)",
                  0, duracaoTotal, "")

        // 10 — faixas com hash de página zerada
        registrar(10, zeradas == 0 ? "PASS" : "FAIL", "zeradas=\(zeradas)", 0, 0,
                  zeradas > 0 ? "leitura silenciosa de zeros" : "")

        // 11 — SHA-256 do executável inteiro
        let inicioHash = Date()
        if let total = try? Hashing.arquivo(exeURL) {
            registrar(11, "PASS", "sha256=\(total.hex)",
                      0, Int(Date().timeIntervalSince(inicioHash) * 1_000_000),
                      "bytes=\(total.bytes)")
        } else {
            registrar(11, "FAIL", "hash do arquivo falhou", errno)
        }

        // 12 — grava e envia
        let jsonl = serializar(etapas)
        let documentos = FileManager.default.urls(for: .documentDirectory, in: .userDomainMask)[0]
        let arquivo = documentos.appendingPathComponent(
            "t1_\(deviceID)_\(UUID().uuidString).jsonl"
        )
        try? jsonl.write(to: arquivo, atomically: true, encoding: .utf8)
        let aprovadas = etapas.filter { $0.status == "PASS" }.count
        let total = etapas.filter { $0.step != 12 }.count
        registrar(12, aprovadas == total ? "PASS" : "FAIL",
                  "pass=\(aprovadas)/\(total) arquivo=\(arquivo.lastPathComponent)",
                  0, Int(Date().timeIntervalSince(inicioTotal) * 1_000_000), "")

        let final = serializar(etapas)
        let base64 = Data(final.utf8).base64EncodedString()
        let assinatura = DeviceBinding.compartilhado.assinar(Data(base64.utf8))
        do {
            let token = (Bundle.main.object(forInfoDictionaryKey: "FFGuardDiagToken") as? String) ?? ""
            try await api.enviarDiag(DiagReq(
                deviceId: deviceID,
                linhas: final,
                corpoB64: assinatura == nil ? nil : base64,
                sig: assinatura?.base64EncodedString()
            ), token: token)
        } catch {
            // envio é best-effort; o JSONL local é a prova
        }
        let resumo = "T1: \(aprovadas)/\(total) PASS, \(lidas)/\(faixas.count) faixas, "
            + "\(zeradas) zeradas, \(Int(Date().timeIntervalSince(inicioTotal) * 1000)) ms"
        return (final, resumo)
    }

    // MARK: - utilidades

    private struct Faixa { let offset: UInt64; let length: Int }

    private static func planejarFaixas(textoOffset: UInt64, textoTamanho: UInt64) -> [Faixa] {
        guard textoTamanho > 8192 else { return [] }
        var faixas: [Faixa] = [
            Faixa(offset: textoOffset, length: 4096),
            Faixa(offset: textoOffset + textoTamanho / 2, length: 4096),
            Faixa(offset: textoOffset + textoTamanho - 4097, length: 4096),
        ]
        var gerador = SystemRandomNumberGenerator()
        while faixas.count < 53 {
            let maximo = textoTamanho - 4096
            let deslocamento = UInt64.random(in: 0..<maximo, using: &gerador)
            faixas.append(Faixa(offset: textoOffset + deslocamento, length: 4096))
        }
        return faixas
    }

    private static func serializar(_ etapas: [EtapaT1]) -> String {
        let codificador = JSONEncoder()
        return etapas.compactMap { etapa in
            (try? codificador.encode(etapa)).flatMap { String(data: $0, encoding: .utf8) }
        }.joined(separator: "\n")
    }

    private static func finalizar(_ etapas: [EtapaT1], deviceID: String,
                                  api: APIClient, inicio: Date) -> (jsonl: String, resumo: String) {
        let jsonl = serializar(etapas)
        let aprovadas = etapas.filter { $0.status == "PASS" }.count
        return (jsonl, "T1 interrompido: \(aprovadas) PASS em \(Int(Date().timeIntervalSince(inicio) * 1000)) ms")
    }

    private static func maquinaHardware() -> String {
        var tamanho = 0
        sysctlbyname("hw.machine", nil, &tamanho, nil, 0)
        var buffer = [CChar](repeating: 0, count: max(tamanho, 1))
        sysctlbyname("hw.machine", &buffer, &tamanho, nil, 0)
        return String(cString: buffer)
    }

    private static func riscoAlto(maquina: String) -> Bool {
        let chip = familia[(maquina as NSString).substring(to: min(8, maquina.count))] ?? ""
        let partes = UIDevice.current.systemVersion.split(separator: ".").compactMap { Int($0) }
        guard partes.count >= 2 else { return false }
        let versao = (partes[0], partes[1], partes.count > 2 ? partes[2] : 0)
        if ["A12", "A13", "A14", "A15", "A16", "A17"].contains(chip) && versao <= (17, 3, 1) { return true }
        if ["A12", "A13"].contains(chip) {
            if versao <= (18, 7, 1) { return true }
            if versao == (26, 0, 0) || versao == (26, 0, 1) { return true }
        }
        return false
    }

    private static func inteiro32(_ dados: Data, _ posicao: Int) -> Int32 {
        guard posicao + 4 <= dados.count else { return 0 }
        let base = dados.startIndex + posicao
        return Int32(bitPattern: UInt32(dados[base]) | (UInt32(dados[base + 1]) << 8)
                     | (UInt32(dados[base + 2]) << 16) | (UInt32(dados[base + 3]) << 24))
    }

    private static func inteiro64(_ dados: Data, _ posicao: Int) -> Int64 {
        guard posicao + 8 <= dados.count else { return 0 }
        var valor: UInt64 = 0
        for i in 0..<8 {
            valor |= UInt64(dados[dados.startIndex + posicao + i]) << (8 * UInt64(i))
        }
        return Int64(bitPattern: valor)
    }

    private static func inteiro32BE(_ dados: Data, _ posicao: Int) -> UInt32 {
        guard posicao + 4 <= dados.count else { return 0 }
        let base = dados.startIndex + posicao
        return (UInt32(dados[base]) << 24) | (UInt32(dados[base + 1]) << 16)
            | (UInt32(dados[base + 2]) << 8) | UInt32(dados[base + 3])
    }
}
