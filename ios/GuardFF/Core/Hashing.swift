import CryptoKit
import Foundation

enum Hashing {
    struct Falha: Error, CustomStringConvertible {
        let motivo: String
        var description: String { motivo }
    }

    static func hex(_ digest: SHA256.Digest) -> String {
        digest.map { String(format: "%02x", $0) }.joined()
    }

    static func hex(_ data: Data) -> String {
        data.map { String(format: "%02x", $0) }.joined()
    }

    /// SHA-256 do arquivo inteiro, em blocos de 1 MiB.
    static func arquivo(_ url: URL) throws -> (hex: String, bytes: Int64) {
        let handle = try FileHandle(forReadingFrom: url)
        defer { try? handle.close() }
        var sha = SHA256()
        var total: Int64 = 0
        while true {
            let bloco = try handle.read(upToCount: 1 << 20) ?? Data()
            if bloco.isEmpty { break }
            sha.update(data: bloco)
            total += Int64(bloco.count)
        }
        return (hex(sha.finalize()), total)
    }

    /// SHA-256 de uma faixa. Devolve quantos bytes realmente existiam no arquivo:
    /// menos que `length` significa arquivo menor que o oficial.
    static func faixa(_ url: URL, offset: Int64, length: Int) throws -> (hex: String, lidos: Int) {
        guard length > 0, length <= 8 << 20, offset >= 0 else {
            throw Falha(motivo: "faixa inválida")
        }
        let handle = try FileHandle(forReadingFrom: url)
        defer { try? handle.close() }
        try handle.seek(toOffset: UInt64(offset))
        var sha = SHA256()
        var lidos = 0
        while lidos < length {
            let quer = min(64 * 1024, length - lidos)
            guard let bloco = try handle.read(upToCount: quer), !bloco.isEmpty else { break }
            sha.update(data: bloco)
            lidos += bloco.count
        }
        return (hex(sha.finalize()), lidos)
    }

    /// Primeiros bytes de um símbolo — pega inline hook no prólogo.
    static func prologo(_ simbolo: String, dylib: String = "/usr/lib/system/libsystem_kernel.dylib") -> String? {
        guard let h = dlopen(dylib, RTLD_NOW), let s = dlsym(h, simbolo) else { return nil }
        let p = s.assumingMemoryBound(to: UInt8.self)
        return (0..<16).map { String(format: "%02x", p[$0]) }.joined()
    }
}
