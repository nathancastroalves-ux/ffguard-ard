import Foundation
import Testing
import Motor

/// Testes em swift-testing (F4). Só o que é do cliente e puro.
struct MotorTests {
    @Test("cdhash de 20 bytes vira 40 hex maiúsculo")
    func cdhashVinteBytes() {
        let dados = Data((0..<32).map { UInt8($0) })
        let hash = Hex.cdhash(dados)
        #expect(hash.count == 40)
        #expect(hash == hash.uppercased())
        #expect(hash.hasPrefix("000102"))
        // 32 bytes de entrada continuam truncando em 20
        #expect(Hex.cdhash(Data(repeating: 0xAB, count: 32)) == String(repeating: "AB", count: 20))
    }

    @Test("faixas são determinísticas com semente fixa")
    func faixasDeterministicas() {
        let a = Faixas.planejar(textoOffset: 0, textoTamanho: 200_000,
                                tamanhoArquivo: 220_000, quantidade: 53, semente: 7)
        let b = Faixas.planejar(textoOffset: 0, textoTamanho: 200_000,
                                tamanhoArquivo: 220_000, quantidade: 53, semente: 7)
        #expect(a == b)
        #expect(a.count == 53)
        #expect(a[0].offset == 0)
        #expect(a.allSatisfy { $0.offset + Int64($0.length) <= 200_000 })
    }

    @Test("marco first_seen é idempotente")
    func marcoIdempotente() {
        let primeiro = Marco.firstSeen(atual: 1_000, armazenado: nil)
        #expect(primeiro.novo)
        #expect(primeiro.valor == 1_000)
        let segundo = Marco.firstSeen(atual: 2_000, armazenado: primeiro.valor)
        #expect(!segundo.novo)
        #expect(segundo.valor == 1_000)
    }

    @Test("perfil vencendo: 6 h dispara, 24 h não")
    func perfilSoleira12h() {
        let agora = Date(timeIntervalSince1970: 1_000_000)
        let seis = Perfil.avaliar(.expiracao(agora.addingTimeInterval(6 * 3600)), agora: agora)
        #expect(seis?.state == .suspeito)
        let vinteQuatro = Perfil.avaliar(.expiracao(agora.addingTimeInterval(24 * 3600)), agora: agora)
        #expect(vinteQuatro == nil)
    }

    @Test("perfil vencendo: data passada dispara")
    func perfilVencido() {
        let agora = Date(timeIntervalSince1970: 1_000_000)
        let probe = Perfil.avaliar(.expiracao(agora.addingTimeInterval(-3600)), agora: agora)
        #expect(probe?.state == .suspeito)
        #expect(probe?.id == "perfil_vencendo")
    }

    @Test("perfil vencendo: data futura distante não dispara")
    func perfilFuturo() {
        let agora = Date(timeIntervalSince1970: 1_000_000)
        let probe = Perfil.avaliar(.expiracao(agora.addingTimeInterval(7 * 86400)), agora: agora)
        #expect(probe == nil)
    }

    @Test("perfil vencendo: ausente não gera probe; ilegível vira indeterminado")
    func perfilAusenteEIlegivel() {
        #expect(Perfil.avaliar(.semPerfil) == nil)
        let ilegivel = Perfil.avaliar(.ilegivel)
        #expect(ilegivel?.state == .indeterminado)
    }

    @Test("chip e risco seguem a política v6.2")
    func chipERisco() {
        #expect(Chip.familia("iPhone12,1") == "A13")
        #expect(Chip.familia("iPad11,1") == "A12")
        #expect(Chip.familia("iPhone18,1") == "A19")
        #expect(Chip.riscoAlto(maquina: "iPhone12,1", ios: "18.7.1"))
        #expect(!Chip.riscoAlto(maquina: "iPhone14,2", ios: "18.3"))
        #expect(Chip.riscoAlto(maquina: "iPhone99,1", ios: "18.0"))
        // A12 para em 18.7.1; 26.0.x é só A13
        #expect(!Chip.riscoAlto(maquina: "iPhone11,8", ios: "26.0.1"))
        #expect(Chip.riscoAlto(maquina: "iPhone12,1", ios: "26.0.1"))
    }

    @Test("versão compara como número")
    func versaoNumerica() {
        #expect(Versao.maior("OB56", que: "OB55"))
        #expect(Versao.menor("1.109.3", que: "1.110.1"))
        #expect(!Versao.maior("OB55", que: "OB55"))
    }
}
