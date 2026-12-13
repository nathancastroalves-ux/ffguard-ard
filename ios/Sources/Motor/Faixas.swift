import Foundation

/// Planejamento das faixas do desafio anti-forjaria. Puro: quem lê o arquivo é o app.
public enum Faixas {
    public struct Plano: Equatable, Sendable {
        public let total: Int
        public let comGuarda: Int
        public let dentroDoArquivo: Bool
    }

    /// 3 fixas (início, meio, fim) + `quantidade - 3` aleatórias dentro do `__TEXT`.
    public static func planejar(textoOffset: Int64, textoTamanho: Int64,
                                tamanhoArquivo: Int64,
                                quantidade: Int = 53,
                                semente: UInt64 = 0) -> [RangeSpec] {
        guard textoTamanho > 8192, quantidade >= 3 else { return [] }
        var gerador = Gerador(semente: semente)
        var faixas: [RangeSpec] = []
        let comprimento = 4096

        let fixos: [Int64] = [
            textoOffset,
            textoOffset + textoTamanho / 2,
            textoOffset + textoTamanho - Int64(comprimento) - 1,
        ]
        for (indice, offset) in fixos.enumerated() {
            faixas.append(RangeSpec(idx: indice, offset: offset,
                                    length: comprimento, eofGuard: false))
        }
        let maximo = textoTamanho - Int64(comprimento)
        while faixas.count < quantidade {
            let deslocamento = Int64(gerador.proximo() % UInt64(max(1, maximo)))
            let offset = textoOffset + deslocamento
            let dentro = offset + Int64(comprimento) <= tamanhoArquivo
            faixas.append(RangeSpec(idx: faixas.count, offset: offset,
                                    length: comprimento, eofGuard: !dentro))
        }
        return faixas
    }

    public static func resumo(_ faixas: [RangeSpec], tamanhoArquivo: Int64) -> Plano {
        let guarda = faixas.filter { $0.eofGuard }.count
        let dentro = faixas.allSatisfy { $0.offset + Int64($0.length) <= tamanhoArquivo }
        return Plano(total: faixas.count, comGuarda: guarda, dentroDoArquivo: dentro)
    }

    /// Gerador determinístico (xorshift) — os testes não dependem de SystemRandom.
    private struct Gerador {
        var estado: UInt64
        init(semente: UInt64) { estado = semente == 0 ? 0x9E3779B97F4A7C15 : semente }
        mutating func proximo() -> UInt64 {
            estado ^= estado << 13
            estado ^= estado >> 7
            estado ^= estado << 17
            return estado
        }
    }
}
