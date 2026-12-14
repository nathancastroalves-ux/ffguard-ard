import Foundation

enum APIErro: LocalizedError {
    case http(Int, String)
    case transporte(String)

    var errorDescription: String? {
        switch self {
        case .http(let codigo, let detalhe): return "servidor \(codigo): \(detalhe)"
        case .transporte(let motivo): return motivo
        }
    }
}

private struct ErroResp: Decodable {
    let detail: String?
}

struct RegistroReq: Encodable {
    let deviceId: String
    let playerId: String
    let pubkey: String
    let ios: String
    let modelo: String
    let firstSeenBundle: Int?
    let firstSeenVersion: String?

    enum CodingKeys: String, CodingKey {
        case deviceId = "device_id"
        case playerId = "player_id"
        case pubkey, ios, modelo
        case firstSeenBundle = "first_seen_bundle"
        case firstSeenVersion = "first_seen_version"
    }
}

struct HeartbeatReq: Encodable {
    let deviceId: String
    let playerId: String?
    let fp: String
    let modelo: String
    let origem: String
    let rttMs: Double?
    let corpoB64: String?
    let sig: String?
    let relogioMs: Int?
    let assinaturaHorasRestantes: Double?
    let guardCdhash: String?
    let traced: Bool?

    enum CodingKeys: String, CodingKey {
        case deviceId = "device_id"
        case playerId = "player_id"
        case fp, modelo, origem
        case rttMs = "rtt_ms"
        case corpoB64 = "corpo_b64"
        case sig
        case relogioMs = "relogio_ms"
        case assinaturaHorasRestantes = "assinatura_horas_restantes"
        case guardCdhash = "guard_cdhash"
        case traced
    }
}

struct PreflightReq: Encodable {
    let playerId: String
    let deviceId: String
    let versao: String
    let corpoB64: String
    let sig: String

    enum CodingKeys: String, CodingKey {
        case playerId = "player_id"
        case deviceId = "device_id"
        case versao
        case corpoB64 = "corpo_b64"
        case sig
    }
}

struct PreflightResp: Decodable {
    let preflightId: String
    let ttlS: Int
}

struct StartReq: Encodable {
    let playerId: String
    let deviceId: String
    let versao: String
    let tier: String
    let declaracao: String
    let amostraTs: Int
    let preflightId: String
    let bootUptimeMin: Double?
    let bundleIdadeMin: Double?
    let acIdadeMin: Double?
    let capacidadeMemoria: String
    let origemGuard: String
    let viaGuard: Bool

    enum CodingKeys: String, CodingKey {
        case playerId = "player_id"
        case deviceId = "device_id"
        case versao, tier, declaracao
        case amostraTs = "amostra_ts"
        case preflightId = "preflight_id"
        case bootUptimeMin = "boot_uptime_min"
        case bundleIdadeMin = "bundle_idade_min"
        case acIdadeMin = "ac_idade_min"
        case capacidadeMemoria = "capacidade_memoria"
        case origemGuard = "origem_guard"
        case viaGuard = "via_guard"
    }
}

struct DesafioReq: Encodable {
    let deviceId: String
    let playerId: String?
    let corpoB64: String
    let sig: String

    enum CodingKeys: String, CodingKey {
        case deviceId = "device_id"
        case playerId = "player_id"
        case corpoB64 = "corpo_b64"
        case sig
    }
}

struct DesafioResp: Decodable {
    let desafioId: String
    let idx: Int
    let offset: Int
    let length: Int
    let expiraS: Int
}

struct RespostaDesafioReq: Encodable {
    let desafioId: String
    let deviceId: String
    let sha256: String
    let corpoB64: String
    let sig: String

    enum CodingKeys: String, CodingKey {
        case desafioId = "desafio_id"
        case deviceId = "device_id"
        case sha256
        case corpoB64 = "corpo_b64"
        case sig
    }
}

struct RespostaDesafioResp: Decodable {
    let ok: Bool
    let idx: Int
}

struct ProbeJSON: Encodable {
    let id: String
    let family: String
    let state: String
    let detail: String
    let origem: String
}

struct EventoJSON: Encodable {
    let tipo: String
    let ts: Int
}

struct FimReq: Encodable {
    let matchId: String
    let deviceId: String
    let amostraTs: Int
    let probes: [ProbeJSON]
    let eventosTela: [EventoJSON]
    let devmodeIncerto: Bool
    let perfilExpirado: Bool
    let duracaoMs: Int?

    enum CodingKeys: String, CodingKey {
        case matchId = "match_id"
        case deviceId = "device_id"
        case amostraTs = "amostra_ts"
        case probes
        case eventosTela = "eventos_tela"
        case devmodeIncerto = "devmode_incerto"
        case perfilExpirado = "perfil_expirado"
        case duracaoMs = "duracao_ms"
    }
}

struct VereditoReq: Encodable {
    let matchId: String
    let deviceId: String
    let bodyB64: String
    let sig: String

    enum CodingKeys: String, CodingKey {
        case matchId = "match_id"
        case deviceId = "device_id"
        case bodyB64 = "body_b64"
        case sig
    }
}

struct IPResp: Decodable {
    let ip: String
    let familia: String
    let noPool: Bool
}

struct PrintResp: Decodable {
    let ok: Bool
    let sha256: String
    let ocr: String?
}

struct BaselineReq: Encodable {
    let ios: String
    let versao: String
    let imagens: [String]
}

struct DiagReq: Encodable {
    let deviceId: String
    let linhas: String
    let corpoB64: String?
    let sig: String?

    enum CodingKeys: String, CodingKey {
        case deviceId = "device_id"
        case linhas
        case corpoB64 = "corpo_b64"
        case sig
    }
}

struct APIClient {
    let base: URL
    var sessao: URLSession = URLSession(configuration: .default,
                                        delegate: Pinning.compartilhado,
                                        delegateQueue: nil)

    func get<R: Decodable>(_ rota: String, tipo: R.Type) async throws -> R {
        var req = URLRequest(url: base.appendingPathComponent(rota))
        req.timeoutInterval = 15
        req.setValue("GuardFF/1.0", forHTTPHeaderField: "user-agent")
        let (dados, resposta): (Data, URLResponse)
        do {
            (dados, resposta) = try await sessao.data(for: req)
        } catch {
            throw APIErro.transporte("sem rede: \(error.localizedDescription)")
        }
        guard let http = resposta as? HTTPURLResponse else {
            throw APIErro.transporte("resposta inválida")
        }
        guard (200..<300).contains(http.statusCode) else {
            throw APIErro.http(http.statusCode, "falha na consulta")
        }
        let decoder = JSONDecoder()
        decoder.keyDecodingStrategy = .convertFromSnakeCase
        return try decoder.decode(R.self, from: dados)
    }

    func meuIP() async throws -> IPResp {
        try await get("ip", tipo: IPResp.self)
    }

    /// Upload do print do lobby com o texto do OCR no mesmo formulário.
    /// `capturadoEm` e `largura` provam que o print é da sessão, não de outra tela.
    func enviarPrint(deviceId: String, playerId: String, jpeg: Data, ocr: String,
                     capturadoEm: String, largura: Int) async throws -> PrintResp {
        let limite = "----GuardFF\(UUID().uuidString)"
        var corpo = Data()

        func campo(_ nome: String, _ valor: String) {
            corpo.append(Data("--\(limite)\r\nContent-Disposition: form-data; name=\"\(nome)\"\r\n\r\n\(valor)\r\n".utf8))
        }
        campo("device_id", deviceId)
        campo("player_id", playerId)
        campo("ocr", ocr)
        campo("capturado_em", capturadoEm)
        campo("largura", String(largura))
        corpo.append(Data(("--\(limite)\r\nContent-Disposition: form-data; name=\"imagem\";"
                           + " filename=\"lobby.jpg\"\r\nContent-Type: image/jpeg\r\n\r\n").utf8))
        corpo.append(jpeg)
        corpo.append(Data("\r\n--\(limite)--\r\n".utf8))

        var req = URLRequest(url: base.appendingPathComponent("print"))
        req.httpMethod = "POST"
        req.timeoutInterval = 30
        req.setValue("multipart/form-data; boundary=\(limite)", forHTTPHeaderField: "content-type")
        req.httpBody = corpo

        let (dados, resposta) = try await sessao.data(for: req)
        guard let http = resposta as? HTTPURLResponse, (200..<300).contains(http.statusCode) else {
            throw APIErro.http((resposta as? HTTPURLResponse)?.statusCode ?? 0, "falha no upload")
        }
        let decoder = JSONDecoder()
        decoder.keyDecodingStrategy = .convertFromSnakeCase
        return try decoder.decode(PrintResp.self, from: dados)
    }

    /// Baseline de UUIDs, gerada em aparelho limpo pela org. Exige token.
    func publicarBaseline(_ corpo: BaselineReq, token: String) async throws {
        var req = URLRequest(url: base.appendingPathComponent("baseline/imagens"))
        req.httpMethod = "POST"
        req.timeoutInterval = 30
        req.setValue("application/json", forHTTPHeaderField: "content-type")
        req.setValue(token, forHTTPHeaderField: "x-token")
        req.httpBody = try JSONEncoder().encode(corpo)
        let (_, resposta) = try await sessao.data(for: req)
        guard let http = resposta as? HTTPURLResponse, (200..<300).contains(http.statusCode) else {
            throw APIErro.http((resposta as? HTTPURLResponse)?.statusCode ?? 0, "baseline recusada")
        }
    }

    func post<C: Encodable, R: Decodable>(_ rota: String, corpo: C, tipo: R.Type) async throws -> R {
        var req = URLRequest(url: base.appendingPathComponent(rota))
        req.httpMethod = "POST"
        req.timeoutInterval = 20
        req.setValue("application/json", forHTTPHeaderField: "content-type")
        req.setValue("GuardFF/1.0", forHTTPHeaderField: "user-agent")
        let encoder = JSONEncoder()
        req.httpBody = try encoder.encode(corpo)

        let (dados, resposta): (Data, URLResponse)
        do {
            (dados, resposta) = try await sessao.data(for: req)
        } catch {
            throw APIErro.transporte("sem rede: \(error.localizedDescription)")
        }
        guard let http = resposta as? HTTPURLResponse else {
            throw APIErro.transporte("resposta inválida")
        }
        guard (200..<300).contains(http.statusCode) else {
            let detalhe = (try? JSONDecoder().decode(ErroResp.self, from: dados))?.detail
            throw APIErro.http(http.statusCode, detalhe ?? "sem detalhe")
        }
        let decoder = JSONDecoder()
        decoder.keyDecodingStrategy = .convertFromSnakeCase
        return try decoder.decode(R.self, from: dados)
    }

    func registrar(_ corpo: RegistroReq) async throws -> RegistroResp {
        try await post("registrar", corpo: corpo, tipo: RegistroResp.self)
    }

    func heartbeat(_ corpo: HeartbeatReq) async throws -> HeartbeatResp {
        try await post("heartbeat", corpo: corpo, tipo: HeartbeatResp.self)
    }

    struct ManifestoResp: Decodable {
        let completo: Bool
        let versao: String?
        let cdhashSha1: String?
        let cdhashSha256_20: String?
    }

    struct BundlesResp: Decodable {
        let ids: [String]
    }

    func bundles() async throws -> BundlesResp {
        try await get("bundles", tipo: BundlesResp.self)
    }

    func manifesto() async throws -> ManifestoResp {
        try await get("manifesto", tipo: ManifestoResp.self)
    }

    func desafio(deviceId: String, playerId: String, corpoB64: String,
                 sig: String) async throws -> DesafioResp {
        try await post("desafio",
                       corpo: DesafioReq(deviceId: deviceId, playerId: playerId,
                                         corpoB64: corpoB64, sig: sig),
                       tipo: DesafioResp.self)
    }

    func responderDesafio(desafioId: String, deviceId: String, sha256: String,
                          corpoB64: String, sig: String) async throws -> RespostaDesafioResp {
        try await post("desafio/responder",
                       corpo: RespostaDesafioReq(desafioId: desafioId, deviceId: deviceId,
                                                 sha256: sha256, corpoB64: corpoB64,
                                                 sig: sig),
                       tipo: RespostaDesafioResp.self)
    }

    func iniciarPartida(_ corpo: StartReq) async throws -> StartResp {
        try await post("match/start", corpo: corpo, tipo: StartResp.self)
    }

    /// URL de /match/preflight fica na raiz (não sob /api) no servidor.
    func preflight(_ corpo: PreflightReq) async throws -> PreflightResp {
        var req = URLRequest(url: URL(string: base.absoluteString.replacingOccurrences(
            of: "/api", with: ""))!.appendingPathComponent("match/preflight"))
        req.httpMethod = "POST"
        req.timeoutInterval = 20
        req.setValue("application/json", forHTTPHeaderField: "content-type")
        req.httpBody = try JSONEncoder().encode(corpo)
        let (dados, resposta) = try await sessao.data(for: req)
        guard let http = resposta as? HTTPURLResponse, (200..<300).contains(http.statusCode) else {
            let detalhe = (try? JSONDecoder().decode(ErroResp.self, from: dados))?.detail
            throw APIErro.http((resposta as? HTTPURLResponse)?.statusCode ?? 0,
                               detalhe ?? "admissão recusada")
        }
        let decoder = JSONDecoder()
        decoder.keyDecodingStrategy = .convertFromSnakeCase
        return try decoder.decode(PreflightResp.self, from: dados)
    }

    func veredito(_ corpo: VereditoReq) async throws -> VereditoResp {
        try await post("verdict", corpo: corpo, tipo: VereditoResp.self)
    }

    func encerrarPartida(_ corpo: FimReq) async throws -> VereditoResp {
        try await post("match/end", corpo: corpo, tipo: VereditoResp.self)
    }

    func enviarT12(deviceId: String, ios: String, maquina: String,
                   abertura: Int, linhas: String) async throws {
        let token = (Bundle.main.object(forInfoDictionaryKey: "FFGuardDiagToken") as? String) ?? ""
        guard !token.isEmpty else { return }
        var req = URLRequest(url: URL(string: base.absoluteString.replacingOccurrences(
            of: "/api", with: ""))!.appendingPathComponent("diag/t12"))
        req.httpMethod = "POST"
        req.timeoutInterval = 30
        req.setValue("application/json", forHTTPHeaderField: "content-type")
        req.setValue(token, forHTTPHeaderField: "x-diag-token")
        let corpo: [String: Any] = ["device_id": deviceId, "ios": ios,
                                    "maquina": maquina, "abertura": abertura,
                                    "linhas": linhas]
        req.httpBody = try JSONSerialization.data(withJSONObject: corpo)
        let (_, resposta) = try await sessao.data(for: req)
        guard let http = resposta as? HTTPURLResponse, (200..<300).contains(http.statusCode) else {
            throw APIErro.http((resposta as? HTTPURLResponse)?.statusCode ?? 0, "t12 recusado")
        }
    }

    func enviarDiag(_ corpo: DiagReq, token: String) async throws {
        var req = URLRequest(url: URL(string: base.absoluteString.replacingOccurrences(
            of: "/api", with: ""))!.appendingPathComponent("diag/t1"))
        req.httpMethod = "POST"
        req.timeoutInterval = 30
        req.setValue("application/json", forHTTPHeaderField: "content-type")
        req.setValue(token, forHTTPHeaderField: "x-diag-token")
        req.httpBody = try JSONEncoder().encode(corpo)
        let (_, resposta) = try await sessao.data(for: req)
        guard let http = resposta as? HTTPURLResponse, (200..<300).contains(http.statusCode) else {
            throw APIErro.http((resposta as? HTTPURLResponse)?.statusCode ?? 0, "diag recusado")
        }
    }
}
