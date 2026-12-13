#if canImport(Darwin)
import Darwin
import Foundation
import Motor

public final class SysctlApple: SysctlProbe {
    public init() {}
    public func bootUptimeMin() -> Double? {
        var info = timeval()
        var tamanho = MemoryLayout<timeval>.size
        guard sysctlbyname("kern.boottime", &info, &tamanho, nil, 0) == 0 else { return nil }
        let boot = Double(info.tv_sec) + Double(info.tv_usec) / 1_000_000
        return max(0, (Date().timeIntervalSince1970 - boot) / 60)
    }
}

/// Dois sinais separados: `en*` com link-local (NCM) e `anpi*` (host pareado).
public final class IfaddrsApple: IfaddrsProbe {
    public init() {}

    public func usbHostNcm() -> Bool { varrer { $0.hasPrefix("en") } }
    public func usbHostConfiavel() -> Bool { varrer { $0.hasPrefix("anpi") } }

    private func varrer(_ filtro: (String) -> Bool) -> Bool {
        var ponteiro: UnsafeMutablePointer<ifaddrs>?
        guard getifaddrs(&ponteiro) == 0, let inicio = ponteiro else { return false }
        defer { freeifaddrs(ponteiro) }
        var atual: UnsafeMutablePointer<ifaddrs>? = inicio
        while let interface = atual {
            let nome = String(cString: interface.pointee.ifa_name)
            if filtro(nome), let endereco = interface.pointee.ifa_addr {
                if endereco.pointee.sa_family == sa_family_t(AF_INET6) {
                    let sin6 = endereco.withMemoryRebound(to: sockaddr_in6.self, capacity: 1) {
                        $0.pointee
                    }
                    let bytes = withUnsafeBytes(of: sin6.sin6_addr) { Array($0) }
                    if bytes.count >= 2, bytes[0] == 0xfe, (bytes[1] & 0xc0) == 0x80 {
                        return true
                    }
                } else if endereco.pointee.sa_family == sa_family_t(AF_INET) {
                    let sin = endereco.withMemoryRebound(to: sockaddr_in.self, capacity: 1) {
                        $0.pointee
                    }
                    let bytes = withUnsafeBytes(of: sin.sin_addr.s_addr) { Array($0) }
                    if bytes.count >= 2, bytes[0] == 169, bytes[1] == 254 { return true }
                }
            }
            atual = interface.pointee.ifa_next
        }
        return false
    }
}
#endif
