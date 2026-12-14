import Combine
import CryptoKit
import Foundation
import UIKit

final class GuardModel: ObservableObject {
    @Published private(set) var probes: [Probe] = []
    @Published private(set) var coletando = false
    @Published private(set) var enviando = false
    @Published private(set) var resultado: VereditoResp?
    @Published private(set) var relatorio = ""
    @Published private(set) var atualizadoEm: Date?
    @Published private(set) var jogador = ""
    @Published private(set) var partidaAtual: String?
    @Published var erro: String?

    let tunnel = TunnelMonitor()

    private let binding = DeviceBinding.compartilhado
    private let api: APIClient
    private let deviceID: String
    private var fatos = Fatos()
    private var registrado = false
    private var observadorTunel: AnyCancellable?
    private var inicioPartida: Date?
    private var timerHeartbeat: Timer?

    init() {
        let base = (Bundle.main.object(forInfoDictionaryKey: "FFGuardAPIBase") as? String)
            ?? "https://ffguard.exemplo.br/api"
        api = APIClient(base: URL(string: base) ?? URL(string: "https://ffguard.exemplo.br/api")!)

        if let salvo = EstadoPersistente.ler("device_id") {
            deviceID = salvo
        } else {
            let novo = EstadoPersistente.deviceID()
            deviceID = novo
        }
        jogador = (Bundle.main.object(forInfoDictionaryKey: "FFGuardPlayerID") as? String) ?? ""
#if targetEnvironment(simulator)
        // O NetworkExtension não sobe no simulador e derruba o host de testes.
#else
        tunnel.iniciar()
#endif
        // repassa a mudança de estado do túnel para a tela
        observadorTunel = tunnel.objectWillChange.sink { [weak self] _ in
            self?.objectWillChange.send()
        }
    }

    var perfilHoras: Double? { fatos.perfilExpiraEm.map { $0.timeIntervalSinceNow / 3600 } }

    var podeEntrar: Bool { tunnel.ativo && !enviando && !coletando }

    var estadoGeral: ProbeState {
        if probes.contains(where: { $0.state == .suspeito }) { return .suspeito }
        if probes.contains(where: { $0.state == .indeterminado }) { return .indeterminado }
        return probes.isEmpty ? .indeterminado : .ok
    }

    /// Sete indicadores da tela única.
    var indicadores: [(titulo: String, estado: ProbeState)] {
        func estado(_ ids: [String]) -> ProbeState {
            let alvo = probes.filter { ids.contains($0.id) }
            if alvo.contains(where: { $0.state == .suspeito }) { return .suspeito }
            if alvo.contains(where: { $0.state == .indeterminado }) { return .indeterminado }
            return .ok
        }
        return [
            ("Binário do jogo", estado(["bundle_ausente", "sc_info_ausente", "binario_ilegivel", "hash_indisponivel"])),
            ("Assinatura do app", estado(["assinatura_ilegivel"])),
            ("Jailbreak", estado(["fork_escapou", "var_jb_presente", "scheme_jb_2mais"])),
            ("Injeção e depurador", estado(["dylib_injetada", "debugger_ptraced", "porta_27042",
                                            "texto_gravavel", "texto_rwx", "imagem_fora_sistema",
                                            "frida_export", "frida_thread", "app_hookado"])),
            ("Ambiente", estado(["ambiente_emulador", "hw_incoerente", "bateria_ausente"])),
            ("Inventário", estado(["app_blocklist"])),
            ("Tela e acessibilidade", estado(["tela_capturada", "acessibilidade_ativa"])),
        ]
    }

    @MainActor
    func atualizar() async {
        guard !coletando else { return }
        coletando = true
        defer { coletando = false }

        let coleta = await Coletor.executar()
        fatos = coleta.fatos
        probes = coleta.probes
        await ListaBloqueio.atualizar(api: api)
        atualizadoEm = Date()
        erro = nil

        do {
            try await garantirRegistro()
        } catch {
            erro = error.localizedDescription
            // Túnel ativo e API inacessível: portal cativo (hotel, aeroporto).
            if tunnel.ativo {
                probes.append(Probe(
                    id: "portal_cativo", family: "D", state: .indeterminado,
                    detail: "túnel ativo mas servidor inacessível — use 4G ou autentique o portal"
                ))
            }
        }

        // RTT adicionado pelo túnel: VPS longe do servidor de jogo mata o produto.
        let inicio = Date()
        if (try? await api.meuIP()) != nil {
            fatos.rttMs = Date().timeIntervalSince(inicio) * 1000
        }

        // Build de calibração (token no Info.plist) publica a baseline de UUIDs.
        if let token = Bundle.main.object(forInfoDictionaryKey: "FFGuardBaselineToken") as? String,
           !token.isEmpty, !fatos.imagens.isEmpty {
            try? await api.publicarBaseline(
                BaselineReq(ios: fatos.ios, versao: fatos.versao, imagens: fatos.imagens),
                token: token
            )
        }
    }

    @MainActor
    func rodarT1() async -> (jsonl: String, resumo: String) {
        await DiagnosticoT1.executar(deviceID: deviceID, api: api)
    }

    @MainActor
    func rodarT12() async -> (jsonl: String, resumo: String) {
        await DiagnosticoT12.executar(deviceID: deviceID, api: api)
    }

    @MainActor
    func encerrarPartida() async {
        guard let matchId = partidaAtual else { return }
        enviando = true
        defer { enviando = false }
        do {
            let coleta = await Coletor.executar()
            fatos = coleta.fatos
            probes = coleta.probes
            let corpo = FimReq(
                matchId: matchId,
                deviceId: deviceID,
                amostraTs: Int(Date().timeIntervalSince1970),
                probes: probes.map {
                    ProbeJSON(id: $0.id, family: $0.family, state: $0.state.rawValue,
                              detail: $0.detail, origem: "app")
                },
                eventosTela: fatos.eventosTela.compactMap { evento in
                    guard let tipo = evento["tipo"] as? String,
                          let ts = evento["ts"] as? Int else { return nil }
                    return EventoJSON(tipo: tipo, ts: ts)
                },
                devmodeIncerto: fatos.devmodeIncerto,
                perfilExpirado: fatos.perfilExpiraEm.map { $0 < Date() } ?? false,
                duracaoMs: inicioPartida.map { Int(Date().timeIntervalSince($0) * 1000) }
            )
            resultado = try await api.encerrarPartida(corpo)
            partidaAtual = nil
        timerHeartbeat?.invalidate()
        timerHeartbeat = nil
        KeepAlive.compartilhado.parar()
        } catch {
            erro = error.localizedDescription
        }
    }

    func enviarLobby(jpeg: Data, ocr: String, largura: Int) async throws -> PrintResp {        let carimbo = ISO8601DateFormatter().string(from: Date())
        return try await api.enviarPrint(
            deviceId: deviceID, playerId: jogador, jpeg: jpeg, ocr: ocr,
            capturadoEm: carimbo, largura: largura
        )
    }

    private func garantirRegistro() async throws {
        guard !registrado else { return }
        guard let pub = binding.chavePublicaX963() else {
            throw APIErro.transporte("Secure Enclave indisponível")
        }
        _ = try await api.registrar(RegistroReq(
            deviceId: deviceID,
            playerId: jogador,
            pubkey: pub.base64EncodedString(),
            ios: UIDevice.current.systemVersion,
            modelo: fatos.modelo,
            firstSeenBundle: EstadoPersistente.primeiraCriacaoBundle().map { Int($0) },
            firstSeenVersion: EstadoPersistente.primeiraVersaoBundle()
        ))
        registrado = true
    }

    @MainActor
    func entrarNaFila() async {
        erro = nil
        resultado = nil

        guard tunnel.ativo else {
            erro = "Túnel inativo. Ligue o Moon Guard em Ajustes → VPN e tente de novo."
            return
        }
        if probes.isEmpty { await atualizar() }

        enviando = true
        defer { enviando = false }

        do {
            try await garantirRegistro()

            // Heartbeat assinado: sem ele a fila não abre (sem app não há integridade).
            let heartbeat = try await enviarHeartbeat()

            guard heartbeat.tunel else {
                erro = "O servidor não viu a conexão pelo túnel. Verifique se o perfil está ativo."
                return
            }

            // IPv6 fora do túnel derruba todas as regras de rede: medir antes de jogar.
            if let ipInfo = try? await api.meuIP(), ipInfo.noPool {
                probes.append(Probe(
                    id: "saida_fora_do_tunel", family: "D", state: .suspeito,
                    detail: "servidor viu \(ipInfo.ip) (\(ipInfo.familia)) fora do pool do túnel"
                ))
            }

            await cumprirDesafio()

            // Corpo assinado reaproveitado no preflight (o heartbeat usa outro ts).
            let corpoAdmissao = [
                "device_id": deviceID,
                "player_id": jogador,
                "ts": Int(Date().timeIntervalSince1970),
            ] as [String: Any]
            let dadosAdmissao = try JSONSerialization.data(withJSONObject: corpoAdmissao)
            let b64HB = dadosAdmissao.base64EncodedString()
            guard let sigHB = binding.assinar(Data(b64HB.utf8)) else {
                erro = "Não consegui assinar a admissão."
                return
            }

            // G1: pré-partida assinada antes de qualquer start.
            let admissao = try await api.preflight(PreflightReq(
                playerId: jogador,
                deviceId: deviceID,
                versao: fatos.versao,
                corpoB64: b64HB,
                sig: sigHB.base64EncodedString()
            ))

            // Amostragem fresca: coleta tudo agora, conta 3 s e só então libera.
            let novaColeta = await Coletor.executar()
            fatos = novaColeta.fatos
            probes = novaColeta.probes
            try? await Task.sleep(nanoseconds: 3_000_000_000)
            let amostraTs = Int(Date().timeIntervalSince1970)

            let inicio = try await api.iniciarPartida(StartReq(
                playerId: jogador,
                deviceId: deviceID,
                versao: fatos.versao,
                tier: (Bundle.main.object(forInfoDictionaryKey: "FFGuardTier") as? String) ?? "mobile",
                declaracao: (Bundle.main.object(forInfoDictionaryKey: "FFGuardDeclaracao") as? String) ?? "mobile",
                amostraTs: amostraTs,
                preflightId: admissao.preflightId,
                bootUptimeMin: fatos.bootMin,
                bundleIdadeMin: fatos.bundleMin,
                acIdadeMin: fatos.acMin,
                capacidadeMemoria: fatos.capacidadeMemoria,
                origemGuard: fatos.origemGuard,
                viaGuard: true
            ))
            partidaAtual = inicio.matchId
            inicioPartida = Date()
            _ = AbrirApp.abrirFreeFire()
            KeepAlive.compartilhado.iniciar()
            iniciarHeartbeatDePartida()

            guard let caminho = fatos.binario else {
                erro = "Binário do Free Fire indisponível para leitura. Veja docs/PENDENCIAS.md §1."
                return
            }
            let ranges = try await medirRanges(inicio.ranges, caminho: URL(fileURLWithPath: caminho))

            let corpo = montarCorpo(inicio: inicio, ranges: ranges)
            let dados = try JSONSerialization.data(withJSONObject: corpo)
            let corpoB64 = dados.base64EncodedString()

            guard let assinatura = binding.assinar(Data(corpoB64.utf8)) else {
                erro = "Não consegui assinar o relatório."
                return
            }

            let resposta = try await api.veredito(VereditoReq(
                matchId: inicio.matchId,
                deviceId: deviceID,
                bodyB64: corpoB64,
                sig: assinatura.base64EncodedString()
            ))
            resultado = resposta
            relatorio = Self.formatar(corpo: corpo, assinatura: assinatura.base64EncodedString())
        } catch {
            erro = error.localizedDescription
        }
    }

    private func medirRanges(_ specs: [RangeSpec], caminho: URL) async throws -> [RangeMedido] {
        try await withThrowingTaskGroup(of: RangeMedido.self) { grupo in
            for spec in specs {
                grupo.addTask {
                    let medido = try Hashing.faixa(caminho, offset: spec.offset, length: spec.length)
                    return RangeMedido(idx: spec.idx, sha256: medido.hex, bytes: medido.lidos)
                }
            }
            var saida: [RangeMedido] = []
            for try await item in grupo { saida.append(item) }
            return saida.sorted { $0.idx < $1.idx }
        }
    }

    private func montarCorpo(inicio: StartResp, ranges: [RangeMedido]) -> [String: Any] {
        let probesJSON: [[String: Any]] = probes.map { probe in
            [
                "id": probe.id,
                "family": probe.family,
                "state": probe.state.rawValue,
                "detail": probe.detail,
                "origem": "app",
            ]
        }
        let rangesJSON: [[String: Any]] = ranges.map { range in
            ["idx": range.idx, "sha256": range.sha256, "bytes": range.bytes]
        }
        var corpo: [String: Any] = [
            "match_id": inicio.matchId,
            "nonce": inicio.nonce,
            "device_id": deviceID,
            "player_id": jogador,
            "versao": fatos.versao,
            "versao_esperada": inicio.versaoEsperada,
            "ios": UIDevice.current.systemVersion,
            "modelo": fatos.modelo,
            "maquina": fatos.maquina,
            "gpu": fatos.gpu,
            "mems_mb": fatos.memsMB,
            "disco_gb": fatos.discoGB,
            "bundle": fatos.bundleID,
            "hash_arquivo": fatos.hashArquivo ?? "",
            "tamanho": fatos.tamanho ?? 0,
            "cdhash": fatos.cdhash ?? "",
            "uuid": fatos.uuid ?? "",
            "cryptid": fatos.cryptid.map { Int($0) } ?? -1,
            "cryptid_unity": fatos.cryptidUnity.map { Int($0) } ?? -1,
            "codedirectory": fatos.codedirectory,
            "fp": fatos.fp,
            "team": fatos.team ?? "",
            "sc_info": fatos.scInfo,
            "prologo": fatos.prologo,
            "imagens": fatos.imagens,
            "apps": fatos.apps,
            "eventos_tela": fatos.eventosTela,
            "cursor_print": false,
            "devmode_incerto": fatos.devmodeIncerto,
            "boot_uptime_min": fatos.bootMin,
            "bundle_idade_min": fatos.bundleMin ?? 0,
            "ac_idade_min": fatos.acMin ?? 0,
            "probes": probesJSON,
            "ranges": rangesJSON,
            "ts": Int(Date().timeIntervalSince1970),
        ]
        corpo["tela_capturada"] = fatos.capturada
        return corpo
    }

    private static func formatar(corpo: [String: Any], assinatura: String) -> String {
        var completo = corpo
        completo["assinatura"] = assinatura
        guard let dados = try? JSONSerialization.data(
            withJSONObject: completo, options: [.prettyPrinted, .sortedKeys]
        ) else { return "{}" }
        return String(data: dados, encoding: .utf8) ?? "{}"
    }

    var resumoRelatorio: String {
        let digest = SHA256.hash(data: Data(relatorio.utf8))
        return Hashing.hex(digest)
    }


    /// v6.18 — heartbeat reutilizável: pré-partida e loop de partida.
    private func enviarHeartbeat() async throws -> HeartbeatResp {
        let corpoHB = [
            "device_id": deviceID,
            "player_id": jogador,
            "ts": Int(Date().timeIntervalSince1970),
        ] as [String: Any]
        let dadosHB = try JSONSerialization.data(withJSONObject: corpoHB)
        let b64HB = dadosHB.base64EncodedString()
        guard let sigHB = binding.assinar(Data(b64HB.utf8)) else {
            throw APIErro.transporte("não consegui assinar o heartbeat")
        }
        return try await api.heartbeat(HeartbeatReq(
            deviceId: deviceID,
            playerId: jogador.isEmpty ? nil : jogador,
            fp: fatos.fp,
            modelo: fatos.modelo,
            origem: "app",
            rttMs: nil,
            corpoB64: b64HB,
            sig: sigHB.base64EncodedString(),
            relogioMs: Int(Date().timeIntervalSince1970 * 1000),
            assinaturaHorasRestantes: perfilHoras,
            guardCdhash: fatos.guardCdhash,
            traced: Jailbreak.depuradorPresente()
        ))
    }

    private func iniciarHeartbeatDePartida() {
        timerHeartbeat?.invalidate()
        timerHeartbeat = Timer.scheduledTimer(withTimeInterval: 25, repeats: true) { [weak self] _ in
            guard let self else { return }
            Task {
                if let resposta = try? await self.enviarHeartbeat(), resposta.desafio == true {
                    await self.cumprirDesafio()
                }
            }
        }
    }

    /// v6.18 — desafio de offset: também é chamado no meio da partida pelo heartbeat.
    private func cumprirDesafio() async {
            if let caminho = fatos.binario {
                let corpoD = ["device_id": deviceID, "player_id": jogador,
                              "ts": String(Int(Date().timeIntervalSince1970))]
                if let dadosD = try? JSONSerialization.data(withJSONObject: corpoD,
                                                            options: [.sortedKeys]) {
                    let b64D = dadosD.base64EncodedString()
                    if let sigD = binding.assinar(Data(b64D.utf8)),
                       let desafio = try? await api.desafio(deviceId: deviceID,
                                                            playerId: jogador,
                                                            corpoB64: b64D,
                                                            sig: sigD.base64EncodedString()) {
                        let url = URL(fileURLWithPath: caminho)
                        if let medida = try? Hashing.faixa(url,
                                                           offset: Int64(desafio.offset),
                                                           length: desafio.length) {
                            let corpoR = ["desafio_id": desafio.desafioId,
                                          "device_id": deviceID,
                                          "sha256": medida.hex,
                                          "ts": String(Int(Date().timeIntervalSince1970))]
                            if let dadosR = try? JSONSerialization.data(withJSONObject: corpoR,
                                                                        options: [.sortedKeys]) {
                                let b64R = dadosR.base64EncodedString()
                                if let sigR = binding.assinar(Data(b64R.utf8)) {
                                    _ = try? await api.responderDesafio(
                                        desafioId: desafio.desafioId,
                                        deviceId: deviceID,
                                        sha256: medida.hex,
                                        corpoB64: b64R,
                                        sig: sigR.base64EncodedString()
                                    )
                                }
                            }
                        }
                    }
                }
            }


    }
}
