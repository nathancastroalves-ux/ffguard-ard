import Foundation

/// Fato medido no aparelho. O cliente só mede; quem compara é o servidor.
struct Fatos {
    var bundleID: String = "com.dts.freefireth"
    var versao: String = "?"
    var team: String?
    var identificador: String?
    var scInfo: Bool = false
    var binario: String?
    var hashArquivo: String?
    var tamanho: Int64?
    var cdhash: String?
    var uuid: String?
    var cryptid: UInt32?
    var cryptidUnity: UInt32?
    var codedirectory: Bool = false
    var ios: String = "?"
    var modelo: String = "?"
    var maquina: String = "?"
    var gpu: String = "?"
    var memsMB: Int = 0
    var discoGB: Int = 0
    var bateria: Double = -1
    var carregando: Bool = false
    var capturada: Bool = false
    var emulador: Bool = false
    var prologo: [String: String] = [:]
    var imagens: [String] = []
    var apps: [String] = []
    var bindingOK: Bool = false
    var fp: String = ""
    var rttMs: Double = 0
    var eventosTela: [[String: Any]] = []
    var devmodeIncerto: Bool = false
    var bootMin: Double = 0
    var bundleMin: Double?
    var acMin: Double?
    var perfilExpiraEm: Date?
    var capacidadeMemoria: String = "impossivel"
    var origemGuard: String = "appstore"
    var guardCdhash: String?
}

struct Coleta {
    var probes: [Probe]
    var fatos: Fatos
}

struct RegistroResp: Decodable {
    let ok: Bool
    let vip: String?
}

struct HeartbeatResp: Decodable {
    let tunel: Bool
    let ip: String?
    let jogador: String?
    let partida: String?
    let desafio: Bool?
}

struct StartResp: Decodable {
    let matchId: String
    let nonce: String
    let ranges: [RangeSpec]
    let versaoEsperada: String
}

struct VereditoResp: Decodable {
    let estado: String
    let confidence: Double
    let motivo: String?
    let relatorio: String?
    let matchId: String?
}
