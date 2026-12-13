import XCTest
@testable import GuardFF

final class ProbeTests: XCTestCase {
    func testFaixaLeBytesExatos() throws {
        let url = FileManager.default.temporaryDirectory
            .appendingPathComponent("faixa-\(UUID().uuidString).bin")
        defer { try? FileManager.default.removeItem(at: url) }

        var dados = Data()
        for i in 0..<16384 { dados.append(UInt8(i & 0xFF)) }
        try dados.write(to: url)

        let medida = try Hashing.faixa(url, offset: 4096, length: 4096)
        XCTAssertEqual(medida.lidos, 4096)
        XCTAssertEqual(medida.hex.count, 64)
    }

    func testFaixaCurtaReportaMenosBytes() throws {
        let url = FileManager.default.temporaryDirectory
            .appendingPathComponent("curta-\(UUID().uuidString).bin")
        defer { try? FileManager.default.removeItem(at: url) }
        try Data(repeating: 7, count: 1024).write(to: url)

        let medida = try Hashing.faixa(url, offset: 512, length: 4096)
        XCTAssertLessThan(medida.lidos, 4096)
    }

    func testProbeFazRoundTrip() throws {
        let probe = Probe(id: "fork_escapou", family: "B", state: .suspeito,
                          detail: "teste", weight: 0.95)
        let dados = try JSONEncoder().encode(probe)
        let voltou = try JSONDecoder().decode(Probe.self, from: dados)
        XCTAssertEqual(voltou.id, probe.id)
        XCTAssertEqual(voltou.state, .suspeito)
        XCTAssertEqual(voltou.weight, 0.95, accuracy: 0.0001)
    }

    func testProbeStateCru() {
        // Keychain exige entitlement de app host; o teste de gravação roda no aparelho.
        XCTAssertEqual(ProbeState.ok.rawValue, "ok")
        XCTAssertEqual(ProbeState.suspeito.rawValue, "suspeito")
        XCTAssertEqual(ProbeState.indeterminado.rawValue, "indeterminado")
    }
}
