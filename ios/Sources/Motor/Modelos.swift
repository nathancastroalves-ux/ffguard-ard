import Foundation

/// Estado de um probe. `indeterminado` nunca é tratado como limpo.
public enum ProbeState: String, Codable, Sendable {
    case ok
    case suspeito
    case indeterminado
}

public struct Probe: Identifiable, Codable, Hashable, Sendable {
    public let id: String
    public let family: String
    public let state: ProbeState
    public let detail: String
    public var weight: Double

    public init(id: String, family: String, state: ProbeState,
                detail: String, weight: Double = 0) {
        self.id = id
        self.family = family
        self.state = state
        self.detail = detail
        self.weight = weight
    }
}

public struct RangeSpec: Codable, Hashable, Sendable {
    public let idx: Int
    public let offset: Int64
    public let length: Int
    public let eofGuard: Bool

    public init(idx: Int, offset: Int64, length: Int, eofGuard: Bool) {
        self.idx = idx
        self.offset = offset
        self.length = length
        self.eofGuard = eofGuard
    }
}

public struct RangeMedido: Codable, Hashable, Sendable {
    public let idx: Int
    public let sha256: String
    public let bytes: Int

    public init(idx: Int, sha256: String, bytes: Int) {
        self.idx = idx
        self.sha256 = sha256
        self.bytes = bytes
    }
}
