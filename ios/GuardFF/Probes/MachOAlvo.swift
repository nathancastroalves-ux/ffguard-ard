import CryptoKit
import Foundation

/// Lê o Mach-O do Free Fire direto do arquivo: cdhash, UUID, `cryptid` e presença
/// de CodeDirectory.
///
/// Existe porque `SecStaticCode` sobre bundle de terceiro pode ser negado pelo
/// sandbox. Isto é leitura de bytes: funciona em qualquer iOS, em qualquer sandbox
/// que permita abrir o arquivo. Sem isso a Camada A morre quando o Security falha.
enum MachOAlvo {
    struct Laudo {
        var cdhashSHA1: String?
        var cdhashSHA256_20: String?
        var uuid: String?
        var cryptid: UInt32?
        var temCodeDirectory: Bool
        var fatia: String
    }

    private static let magic64: UInt32 = 0xFEEDFACF
    private static let magicFAT: UInt32 = 0xCAFEBABE
    private static let LC_SEGMENT_64: UInt32 = 0x19
    private static let LC_CODE_SIGNATURE: UInt32 = 0x1D
    private static let LC_UUID: UInt32 = 0x1B
    private static let LC_ENCRYPTION_INFO_64: UInt32 = 0x2C
    private static let CSMAGIC_SUPERBLOB: UInt32 = 0xFADE0CC0
    private static let CSMAGIC_CODEDIRECTORY: UInt32 = 0xFADE0C02

    static func inspecionar(_ url: URL) throws -> Laudo {
        let handle = try FileHandle(forReadingFrom: url)
        defer { try? handle.close() }

        guard let cabecalho = try ler(handle, em: 0, quantidade: 4096), cabecalho.count >= 32 else {
            throw Falha.motivo("arquivo curto")
        }
        let magia = u32be(cabecalho, 0)
        if magia == magicFAT {
            let fatias = u32be(cabecalho, 4)
            for i in 0..<Int(fatias) {
                let base = 8 + i * 20
                guard base + 20 <= cabecalho.count else { break }
                let deslocamento = UInt64(u32be(cabecalho, base + 8))
                let tamanho = u32be(cabecalho, base + 12)
                guard let fatia = try ler(handle, em: deslocamento, quantidade: Int(min(tamanho, 4096))),
                      fatia.count >= 4, u32le(fatia, 0) == magic64 else { continue }
                return try analisar(handle, base: deslocamento)
            }
            throw Falha.motivo("nenhuma fatia arm64")
        }
        return try analisar(handle, base: 0)
    }

    private static func analisar(_ handle: FileHandle, base: UInt64) throws -> Laudo {
        guard let inicio = try ler(handle, em: base, quantidade: 4096), inicio.count >= 32 else {
            throw Falha.motivo("cabeçalho ilegível")
        }
        guard u32le(inicio, 0) == magic64 else { throw Falha.motivo("não é Mach-O 64") }

        let ncmds = Int(u32le(inicio, 16))
        let tamanhoComandos = Int(u32le(inicio, 20))
        guard ncmds > 0, tamanhoComandos > 0, tamanhoComandos < 4 << 20 else {
            throw Falha.motivo("load commands inválidos")
        }
        guard let comandos = try ler(handle, em: base + 32, quantidade: tamanhoComandos),
              comandos.count == tamanhoComandos else {
            throw Falha.motivo("load commands truncados")
        }

        var laudo = Laudo(temCodeDirectory: false, fatia: base == 0 ? "thin" : "fat[arm64]")
        var assinatura: (offset: UInt32, tamanho: UInt32)?

        var posicao = 0
        for _ in 0..<ncmds {
            guard posicao + 8 <= comandos.count else { break }
            let cmd = u32le(comandos, posicao)
            let cmdsize = Int(u32le(comandos, posicao + 4))
            guard cmdsize >= 8, posicao + cmdsize <= comandos.count else { break }

            if cmd == LC_UUID, cmdsize >= 24 {
                let bytes = comandos.subdata(in: (posicao + 8)..<(posicao + 24))
                laudo.uuid = bytes.map { String(format: "%02x", $0) }.joined()
            } else if cmd == LC_CODE_SIGNATURE, cmdsize >= 16 {
                assinatura = (u32le(comandos, posicao + 8), u32le(comandos, posicao + 12))
            } else if cmd == LC_ENCRYPTION_INFO_64, cmdsize >= 20 {
                laudo.cryptid = u32le(comandos, posicao + 16)
            }
            posicao += cmdsize
        }

        if let assinatura, assinatura.tamanho > 0, assinatura.tamanho < 64 << 20 {
            if let blob = try ler(handle, em: base + UInt64(assinatura.offset),
                                  quantidade: Int(assinatura.tamanho)) {
                aplicarAssinatura(blob, em: &laudo)
            }
        }
        return laudo
    }

    /// SuperBlob → índice → CodeDirectory. cdhash = hash do blob do CodeDirectory.
    private static func aplicarAssinatura(_ blob: Data, em laudo: inout Laudo) {
        guard blob.count >= 12, u32be(blob, 0) == CSMAGIC_SUPERBLOB else { return }
        let quantidade = Int(u32be(blob, 8))
        for i in 0..<min(quantidade, 16) {
            let base = 12 + i * 8
            guard base + 8 <= blob.count else { return }
            let deslocamento = Int(u32be(blob, base + 4))
            guard deslocamento + 44 <= blob.count else { continue }
            guard u32be(blob, deslocamento) == CSMAGIC_CODEDIRECTORY else { continue }
            laudo.temCodeDirectory = true

            let tamanho = min(Int(u32be(blob, deslocamento + 4)), blob.count - deslocamento)
            let diretorio = blob.subdata(in: deslocamento..<(deslocamento + tamanho))
            let tipoHash = diretorio[37]

            if tipoHash == 1 {
                laudo.cdhashSHA1 = Insecure.SHA1.hash(data: diretorio)
                    .map { String(format: "%02x", $0) }.joined()
            } else {
                let hex = SHA256.hash(data: diretorio).map { String(format: "%02x", $0) }.joined()
                laudo.cdhashSHA256_20 = String(hex.prefix(40))
            }
            return
        }
    }

    private static func ler(_ handle: FileHandle, em: UInt64, quantidade: Int) throws -> Data? {
        guard quantidade > 0 else { return nil }
        try handle.seek(toOffset: em)
        return try handle.read(upToCount: quantidade)
    }

    private static func u32be(_ dados: Data, _ posicao: Int) -> UInt32 {
        guard posicao + 4 <= dados.count else { return 0 }
        let base = dados.startIndex + posicao
        return (UInt32(dados[base]) << 24) | (UInt32(dados[base + 1]) << 16)
            | (UInt32(dados[base + 2]) << 8) | UInt32(dados[base + 3])
    }

    private static func u32le(_ dados: Data, _ posicao: Int) -> UInt32 {
        guard posicao + 4 <= dados.count else { return 0 }
        let base = dados.startIndex + posicao
        return (UInt32(dados[base + 3]) << 24) | (UInt32(dados[base + 2]) << 16)
            | (UInt32(dados[base + 1]) << 8) | UInt32(dados[base])
    }

    enum Falha: Error, CustomStringConvertible {
        case motivo(String)
        var description: String {
            switch self {
            case .motivo(let texto): return texto
            }
        }
    }
}
