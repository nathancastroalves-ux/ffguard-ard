import XCTest
@testable import Motor

final class MotorTests: XCTestCase {
    func testFamiliaChipPorModelo() {
        XCTAssertEqual(Chip.familia("iPhone12,1"), "A13")
        XCTAssertEqual(Chip.familia("iPhone11,8"), "A12")
        XCTAssertEqual(Chip.familia("iPad11,2"), "A13")
        XCTAssertEqual(Chip.familia("iPad11,1"), "A12")
        XCTAssertEqual(Chip.familia("iPad14,6"), "A16")
        XCTAssertEqual(Chip.familia("iPhone18,1"), "A19")
        XCTAssertEqual(Chip.familia("iPhone99,1"), "desconhecido")
    }

    func testRiscoAltoPorChipEVersao() {
        XCTAssertTrue(Chip.riscoAlto(maquina: "iPhone12,1", ios: "18.7.1"))
        XCTAssertTrue(Chip.riscoAlto(maquina: "iPhone12,1", ios: "26.0.1"))
        XCTAssertTrue(Chip.riscoAlto(maquina: "iPhone14,6", ios: "16.5"))
        XCTAssertFalse(Chip.riscoAlto(maquina: "iPhone12,1", ios: "18.7.2"))
        XCTAssertFalse(Chip.riscoAlto(maquina: "iPhone14,2", ios: "18.3"))
        XCTAssertTrue(Chip.riscoAlto(maquina: "iPhone99,1", ios: "18.0"))
    }

    func testVersaoComparaComoNumero() {
        XCTAssertTrue(Versao.maior("OB56", que: "OB55"))
        XCTAssertTrue(Versao.menor("1.109.3", que: "1.110.1"))
        XCTAssertFalse(Versao.maior("OB55", que: "OB55"))
    }

    func testFaixasContam53EDentroDoArquivo() {
        let plano = Faixas.planejar(textoOffset: 0, textoTamanho: 200_000,
                                    tamanhoArquivo: 220_000, quantidade: 53, semente: 42)
        XCTAssertEqual(plano.count, 53)
        let resumo = Faixas.resumo(plano, tamanhoArquivo: 220_000)
        XCTAssertEqual(resumo.total, 53)
        XCTAssertTrue(resumo.dentroDoArquivo)
        for faixa in plano {
            XCTAssertGreaterThanOrEqual(faixa.offset, 0)
            XCTAssertLessThanOrEqual(faixa.offset + Int64(faixa.length), 200_000)
        }
    }

    func testFaixasSemEspacoDevolveVazio() {
        XCTAssertTrue(Faixas.planejar(textoOffset: 0, textoTamanho: 4096,
                                      tamanhoArquivo: 4096).isEmpty)
    }

    func testProbeFazRoundTrip() throws {
        let probe = Probe(id: "fork_escapou", family: "B", state: .suspeito,
                          detail: "teste", weight: 0.95)
        let dados = try JSONEncoder().encode(probe)
        let voltou = try JSONDecoder().decode(Probe.self, from: dados)
        XCTAssertEqual(voltou, probe)
    }
}
