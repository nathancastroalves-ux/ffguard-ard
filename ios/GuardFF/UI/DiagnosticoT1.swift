import CryptoKit
import Foundation
import SwiftUI
import UIKit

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
                    if !resumo.isEmpty {
                        Text("perfil_vencendo é contexto (0,15) e não é falha do T1.")
                            .font(.system(size: 10))
                            .foregroundStyle(Paleta.amarelo)
                    }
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

/// T1 — 13 passos. Nada de `SecStaticCode`: o parser é leitura de bytes.
enum DiagnosticoT1 {
    private static let magicFAT: UInt32 = 0xCAFEBABE
    private static let magic64: UInt32 = 0xFEEDFACF
    private static let lcSegment64: UInt32 = 0x19
    private static let lcCodeSignature: UInt32 = 0x1D
    private static let csSuperBlob: UInt32 = 0xFADE0CC0
    private static let csCodeDirectory: UInt32 = 0xFADE0C02

    struct Laudo {
        var cdhash: String?
        var hashType: UInt8
        var codeLimit: Int
        var textoOffset: Int64
        var textoTamanho: Int64
        var assinaturaOffset: Int64
        var assinaturaTamanho: Int
        var fatia: String
        var entradasSuperBlob: Int
        var cdOffset: Int
    }

    static func executar(deviceID: String, api: APIClient) async -> (jsonl: String, resumo: String) {
        let inicio = Date()
        var etapas: [EtapaT1] = []

        func registrar(_ step: Int, _ status: String, _ valor: String,
                       _ errno: Int32 = 0, _ dur: Int = 0, _ obs: String = "") {
            etapas.append(EtapaT1(step: step,
                                  ts_ms: Int(Date().timeIntervalSince1970 * 1000),
                                  status: status, valor: valor, errno: errno,
                                  dur_us: dur, obs: obs))
        }

        // 1 — modelo, chip, família, risco
        let maquina = maquinaHardware()
        let familia = Chip.familia(maquina)
        let risco = Chip.riscoAlto(maquina: maquina, ios: UIDevice.current.systemVersion)
        registrar(1, "PASS",
                  "modelo=\(UIDevice.current.model) maquina=\(maquina) ios=\(UIDevice.current.systemVersion)",
                  0, 0, "familia=\(familia) risco_alto=\(risco)")

        // 2 — caminho do bundle
        guard let app = AppLookup.freeFire(), let bundle = app.url else {
            registrar(2, "FAIL", "bundle não localizado via LSApplicationWorkspace", 0, 0,
                      "sandbox negou a listagem ou app ausente")
            return await finalizar(etapas, inicio: inicio, deviceID: deviceID, api: api)
        }
        registrar(2, "PASS", bundle.path)

        let plist = NSDictionary(contentsOf: bundle.appendingPathComponent("Info.plist"))
            as? [String: Any]
        let executavel = (plist?["CFBundleExecutable"] as? String)
            ?? bundle.deletingPathExtension().lastPathComponent
        let exe = bundle.appendingPathComponent(executavel)

        // 3 — stat do Mach-O
        var tamanhoArquivo: Int64 = 0
        do {
            let atributos = try FileManager.default.attributesOfItem(atPath: exe.path)
            tamanhoArquivo = (atributos[.size] as? NSNumber)?.int64Value ?? 0
            registrar(3, "PASS", "tamanho=\(tamanhoArquivo)",
                      0, 0, "mtime=\(atributos[.modificationDate] as? Date ?? Date())")
        } catch {
            registrar(3, "FAIL", "stat falhou", errno, 0, "EPERM = sandbox")
            return await finalizar(etapas, inicio: inicio, deviceID: deviceID, api: api)
        }

        // 4–7 — parser: __TEXT, assinatura, SuperBlob, CodeDirectory, cdhash
        var laudo: Laudo?
        do {
            let lido = try analisar(exe, tamanhoArquivo: tamanhoArquivo)
            laudo = lido
            registrar(4, "PASS",
                      "fatia=\(lido.fatia) __TEXT=\(lido.textoOffset)+\(lido.textoTamanho)"
                      + " sig=\(lido.assinaturaOffset)+\(lido.assinaturaTamanho)")
            registrar(5, "PASS", "superblob=0xfade0cc0 entradas=\(lido.entradasSuperBlob)",
                      0, 0, "CodeDirectory em +\(lido.cdOffset)")
            registrar(6, "PASS",
                      "codeLimit=\(lido.codeLimit) hashType=\(lido.hashType)",
                      0, 0, "magic CodeDirectory 0xfade0c02")
            registrar(7, lido.cdhash?.count == 40 ? "PASS" : "FAIL",
                      lido.cdhash ?? "", 0, 0,
                      lido.hashType == 1 ? "SHA-1 truncado em 20 bytes" : "SHA-256 truncado em 20 bytes")
        } catch {
            registrar(4, "FAIL", "parser falhou", 0, 0, "\(error)")
            return await finalizar(etapas, inicio: inicio, deviceID: deviceID, api: api)
        }
        guard let laudo else {
            return await finalizar(etapas, inicio: inicio, deviceID: deviceID, api: api)
        }

        // 8 — comparar com o cdhash do cron
        do {
            let manifesto = try await api.manifesto()
            if let esperado = manifesto.cdhashSha1, !esperado.isEmpty {
                let igual = esperado.uppercased() == (laudo.cdhash ?? "").uppercased()
                registrar(8, igual ? "PASS" : "FAIL", "cron=\(esperado)", 0, 0,
                          igual ? "" : "divergência: cron e aparelho não batem")
            } else {
                registrar(8, "SKIP", "manifesto sem cdhash_sha1", 0, 0,
                          "rode o cron no VPS e repita")
            }
        } catch {
            registrar(8, "SKIP", "sem rede para o manifesto", 0, 0, "\(error)")
        }

        // 9–10 — 53 faixas: 3 fixas + 50 aleatórias; conta hashes de página zerada
        var fixas = 0
        var zeradas = 0
        var amostradas = 0
        let base = laudo.textoOffset
        let tamanho = laudo.textoTamanho
        if tamanho > 8192 {
            var offsets: [Int64] = [
                base,
                base + tamanho / 2,
                base + tamanho - 4097,
            ]
            for _ in 0..<50 {
                let maximo = max(1, tamanho - 4096)
                offsets.append(base + Int64.random(in: 0..<maximo))
            }
            let zeros = Hashing.hex(Data(repeating: 0, count: 4096))
            for (indice, offset) in offsets.enumerated() {
                if let medida = try? Hashing.faixa(exe, offset: offset, length: 4096),
                   medida.lidos > 0 {
                    amostradas += 1
                    if indice < 3 { fixas += 1 }
                    if medida.hex == zeros { zeradas += 1 }
                }
            }
        }
        registrar(9, amostradas == 53 ? "PASS" : "FAIL",
                  "faixas=\(amostradas) fixas=\(fixas)", 0, 0,
                  amostradas == 53 ? "" : "menos de 53 faixas lidas")
        registrar(10, zeradas == 0 ? "PASS" : "FAIL", "zeradas=\(zeradas)", 0, 0,
                  zeradas == 0 ? "" : "faixa zerada indica página não mapeada")

        // 11 — SHA-256 do arquivo inteiro, com duração
        let inicioHash = Date()
        var hashArquivo = ""
        if let inteiro = try? Hashing.arquivo(exe) {
            hashArquivo = inteiro.hex
        }
        let msHash = Int(Date().timeIntervalSince(inicioHash) * 1000)
        registrar(11, hashArquivo.count == 64 ? "PASS" : "FAIL",
                  hashArquivo, 0, msHash * 1000, "ms=\(msHash)")

        // 12 — exportar JSONL (arquivo salvo em Documents)
        let jsonl = montarJSONL(etapas)
        let caminho = salvar(jsonl)
        registrar(12, caminho == nil ? "FAIL" : "PASS",
                  caminho ?? "Documents indisponível", 0, 0, "arquivo=\(caminho ?? "-")")

        // 13 — 5 medições do cdhash
        var hashes: [String] = []
        for _ in 0..<5 {
            if let lido = try? analisar(exe, tamanhoArquivo: tamanhoArquivo),
               let novo = lido.cdhash {
                hashes.append(novo)
            }
        }
        let estavel = hashes.count == 5 && Set(hashes).count == 1
        registrar(13, estavel ? "PASS" : "FAIL",
                  "cdhash5=\(hashes.joined(separator: ","))", 0, 0,
                  estavel ? "" : "cdhash variou; também confira fechando e reabrindo o app")

        // upload fora do ar não é falha: arquivo fica em Documents
        var statusUpload = "SKIP"
        var detalheUpload = "sem rede ou endpoint fora do ar — arquivo em Documents"
        if let jsonlFinal = jsonl.data(using: .utf8),
           let assinado = try? await assinarEEnviar(jsonlFinal, deviceID: deviceID, api: api) {
            statusUpload = assinado ? "PASS" : "SKIP"
            detalheUpload = assinado ? "enviado para /diag/t1" : detalheUpload
        }
        etapas.append(EtapaT1(step: 14,
                              ts_ms: Int(Date().timeIntervalSince1970 * 1000),
                              status: statusUpload, valor: "upload", errno: 0, dur_us: 0,
                              obs: detalheUpload))

        return await finalizar(etapas, inicio: inicio, deviceID: deviceID, api: api)
    }

    // MARK: - parser

    private static func analisar(_ url: URL, tamanhoArquivo: Int64) throws -> Laudo {
        let handle = try FileHandle(forReadingFrom: url)
        defer { try? handle.close() }

        guard let cabecalho = try? handle.read(upToCount: 4096), cabecalho.count >= 32 else {
            throw Hashing.Falha(motivo: "cabeçalho ilegível")
        }
        var base: Int64 = 0
        var fatia = "arm64"
        var dados = cabecalho

        if u32(dados, 0, be: true) == magicFAT {
            let fatias = u32(dados, 4, be: true)
            var escolhida = false
            for i in 0..<Int(fatias) {
                let posicao = 8 + i * 20
                guard posicao + 20 <= dados.count else { break }
                let deslocamento = Int64(u32(dados, posicao + 8, be: true))
                let tamanho = u32(dados, posicao + 12, be: true)
                guard deslocamento >= 0, tamanho > 0 else { continue }
                try? handle.seek(toOffset: UInt64(deslocamento))
                guard let cabeca = try? handle.read(upToCount: 4096),
                      cabeca.count >= 32, u32(cabeca, 0, be: false) == magic64 else { continue }
                base = deslocamento
                dados = cabeca
                fatia = "fatia \(i)"
                escolhida = true
                break
            }
            guard escolhida else { throw Hashing.Falha(motivo: "nenhuma fatia Mach-O 64") }
        } else if u32(dados, 0, be: false) != magic64 {
            throw Hashing.Falha(motivo: "não é Mach-O 64")
        }

        let ncmds = Int(u32(dados, 16, be: false))
        let tamanhoComandos = Int(u32(dados, 20, be: false))
        let limite = min(dados.count, 32 + tamanhoComandos)

        var textoOffset: Int64 = 0
        var textoTamanho: Int64 = 0
        var assinaturaOffset: Int64 = 0
        var assinaturaTamanho = 0
        var posicao = 32
        for _ in 0..<min(ncmds, 8192) {
            guard posicao + 8 <= limite else { break }
            let cmd = u32(dados, posicao, be: false)
            let cmdsize = Int(u32(dados, posicao + 4, be: false))
            guard cmdsize >= 8, posicao + cmdsize <= dados.count else { break }

            if cmd == lcSegment64, posicao + 56 <= dados.count {
                let bruto = dados[(posicao + 8)..<(posicao + 24)]
                let nome = String(decoding: bruto.prefix { $0 != 0 }, as: UTF8.self)
                if nome == "__TEXT" {
                    textoOffset = base + Int64(u64(dados, posicao + 40))
                    textoTamanho = Int64(u64(dados, posicao + 48))
                }
            } else if cmd == lcCodeSignature, posicao + 16 <= dados.count {
                assinaturaOffset = base + Int64(u32(dados, posicao + 8, be: false))
                assinaturaTamanho = Int(u32(dados, posicao + 12, be: false))
            }
            posicao += cmdsize
        }
        guard textoOffset > 0, textoTamanho > 4096 else {
            throw Hashing.Falha(motivo: "sem __TEXT")
        }
        guard assinaturaOffset > 0, assinaturaTamanho > 12 else {
            throw Hashing.Falha(motivo: "sem LC_CODE_SIGNATURE")
        }

        try handle.seek(toOffset: UInt64(assinaturaOffset))
        guard let blob = try handle.read(upToCount: min(assinaturaTamanho, 8 << 20)),
              blob.count >= 12, u32(blob, 0, be: true) == csSuperBlob else {
            throw Hashing.Falha(motivo: "SuperBlob inválido")
        }
        let quantidade = Int(u32(blob, 8, be: true))
        var cdOffset = -1
        for i in 0..<min(quantidade, 32) {
            let entrada = 12 + i * 8
            guard entrada + 8 <= blob.count else { break }
            let tipo = u32(blob, entrada, be: true)
            let deslocamento = Int(u32(blob, entrada + 4, be: true))
            if tipo == 0, deslocamento >= 0, deslocamento + 44 <= blob.count {
                cdOffset = deslocamento
                break
            }
        }
        guard cdOffset >= 0, u32(blob, cdOffset, be: true) == csCodeDirectory else {
            throw Hashing.Falha(motivo: "CodeDirectory ausente")
        }
        let codeLimit = Int(u32(blob, cdOffset + 32, be: true))
        let hashType = blob[cdOffset + 37]
        guard codeLimit > 0, Int64(cdOffset) + 8 + Int64(codeLimit) <= tamanhoArquivo else {
            throw Hashing.Falha(motivo: "codeLimit > filesize")
        }

        try handle.seek(toOffset: 0)
        guard let assinados = try handle.read(upToCount: min(codeLimit, 256 << 20)),
              assinados.count == codeLimit else {
            throw Hashing.Falha(motivo: "não li codeLimit bytes")
        }
        let digest: String
        switch hashType {
        case 1:
            digest = Insecure.SHA1.hash(data: assinados).map { String(format: "%02X", $0) }.joined()
        case 2:
            digest = SHA256.hash(data: assinados).map { String(format: "%02X", $0) }.joined()
        default:
            throw Hashing.Falha(motivo: "hashType desconhecido: \(hashType)")
        }
        let cdhash = String(digest.prefix(40))

        return Laudo(cdhash: cdhash, hashType: hashType, codeLimit: codeLimit,
                     textoOffset: textoOffset, textoTamanho: textoTamanho,
                     assinaturaOffset: assinaturaOffset,
                     assinaturaTamanho: assinaturaTamanho, fatia: fatia,
                     entradasSuperBlob: quantidade, cdOffset: cdOffset)
    }

    // MARK: - saída

    private static func montarJSONL(_ etapas: [EtapaT1]) -> String {
        let encoder = JSONEncoder()
        return etapas.compactMap { etapa in
            (try? encoder.encode(etapa)).flatMap { String(data: $0, encoding: .utf8) }
        }.joined(separator: "\n") + "\n"
    }

    private static func salvar(_ jsonl: String) -> String? {
        let documentos = FileManager.default.urls(for: .documentDirectory, in: .userDomainMask)[0]
        let nome = "t1-\(Int(Date().timeIntervalSince1970)).jsonl"
        let url = documentos.appendingPathComponent(nome)
        do {
            try jsonl.data(using: .utf8)?.write(to: url, options: .atomic)
            return url.path
        } catch {
            return nil
        }
    }

    private static func assinarEEnviar(_ dados: Data, deviceID: String,
                                       api: APIClient) async throws -> Bool {
        let token = (Bundle.main.object(forInfoDictionaryKey: "FFGuardDiagToken") as? String) ?? ""
        guard !token.isEmpty else { return false }
        try await api.enviarDiag(DiagReq(deviceId: deviceID,
                                         linhas: String(data: dados, encoding: .utf8) ?? "",
                                         corpoB64: nil, sig: nil),
                                 token: token)
        return true
    }

    private static func finalizar(_ etapas: [EtapaT1], inicio: Date, deviceID: String,
                                  api: APIClient) async -> (jsonl: String, resumo: String) {
        let jsonl = montarJSONL(etapas) + "# device=\(deviceID)\n"
        _ = salvar(jsonl)
        let pass = etapas.filter { $0.status == "PASS" }.count
        let fail = etapas.filter { $0.status == "FAIL" }.count
        let skip = etapas.filter { $0.status == "SKIP" }.count
        let ms = Int(Date().timeIntervalSince(inicio) * 1000)
        let resumo = "\(pass) PASS · \(fail) FAIL · \(skip) SKIP · \(ms) ms"
        _ = api
        return (jsonl, resumo)
    }

    // MARK: - bytes

    private static func u32(_ dados: Data, _ offset: Int, be: Bool) -> UInt32 {
        guard offset >= 0, offset + 4 <= dados.count else { return 0 }
        let base = dados.startIndex + offset
        let b0 = UInt32(dados[base])
        let b1 = UInt32(dados[base + 1])
        let b2 = UInt32(dados[base + 2])
        let b3 = UInt32(dados[base + 3])
        return be ? (b0 << 24 | b1 << 16 | b2 << 8 | b3)
                  : (b3 << 24 | b2 << 16 | b1 << 8 | b0)
    }

    private static func u64(_ dados: Data, _ offset: Int) -> UInt64 {
        guard offset >= 0, offset + 8 <= dados.count else { return 0 }
        let base = dados.startIndex + offset
        var valor: UInt64 = 0
        for i in 0..<8 {
            valor |= UInt64(dados[base + i]) << (8 * UInt64(i))
        }
        return valor
    }

    private static func maquinaHardware() -> String {
        var tamanho = 0
        sysctlbyname("hw.machine", nil, &tamanho, nil, 0)
        var buffer = [CChar](repeating: 0, count: tamanho)
        sysctlbyname("hw.machine", &buffer, &tamanho, nil, 0)
        return String(cString: buffer)
    }
}
