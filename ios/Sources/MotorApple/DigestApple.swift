#if canImport(CryptoKit)
import CryptoKit
import Foundation
import Motor

public final class DigestApple: DigestEngine {
    public init() {}
    public func sha256(_ dados: Data) -> String {
        SHA256.hash(data: dados).map { String(format: "%02x", $0) }.joined()
    }
}
#endif
