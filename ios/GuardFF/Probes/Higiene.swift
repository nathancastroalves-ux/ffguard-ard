import Darwin
import Foundation

/// Higiene do aparelho: quando o cenário foi montado.
enum Higiene {
    static func bootUptimeMin() -> Double? {
        var info = timeval()
        var tamanho = MemoryLayout<timeval>.size
        guard sysctlbyname("kern.boottime", &info, &tamanho, nil, 0) == 0 else { return nil }
        let boot = Double(info.tv_sec) + Double(info.tv_usec) / 1_000_000
        return max(0, (Date().timeIntervalSince1970 - boot) / 60)
    }

    /// Separa os dois sinais de USB: `en*` com link-local (NCM) e `anpi*` (host
    /// pareado, canal RemoteXPC). Carregador burro não dispara nenhum dos dois.
    static func interfacesUSB() -> (ncm: Bool, confiavel: Bool) {
        var ponteiro: UnsafeMutablePointer<ifaddrs>?
        guard getifaddrs(&ponteiro) == 0, let inicio = ponteiro else { return (false, false) }
        defer { freeifaddrs(ponteiro) }

        var ncm = false
        var confiavel = false
        var atual: UnsafeMutablePointer<ifaddrs>? = inicio
        while let interface = atual {
            let nome = String(cString: interface.pointee.ifa_name)
            if nome.hasPrefix("anpi") {
                confiavel = true
            } else if nome.hasPrefix("en"), let endereco = interface.pointee.ifa_addr {
                if endereco.pointee.sa_family == sa_family_t(AF_INET6) {
                    let sin6 = endereco.withMemoryRebound(to: sockaddr_in6.self, capacity: 1) {
                        $0.pointee
                    }
                    let bytes = withUnsafeBytes(of: sin6.sin6_addr) { Array($0) }
                    // fe80::/10: primeiro byte 0xfe, segundo com os dois bits altos em 10
                    if bytes.count >= 2, bytes[0] == 0xfe, (bytes[1] & 0xc0) == 0x80 {
                        ncm = true
                    }
                } else if endereco.pointee.sa_family == sa_family_t(AF_INET) {
                    let sin = endereco.withMemoryRebound(to: sockaddr_in.self, capacity: 1) {
                        $0.pointee
                    }
                    let bytes = withUnsafeBytes(of: sin.sin_addr.s_addr) { Array($0) }
                    if bytes.count >= 2, bytes[0] == 169, bytes[1] == 254 { ncm = true }
                }
            }
            atual = interface.pointee.ifa_next
        }
        return (ncm, confiavel)
    }

    static func idadeMinutos(de url: URL) -> Double? {
        guard let atributos = try? FileManager.default.attributesOfItem(atPath: url.path) else { return nil }
        let criado = (atributos[.creationDate] as? Date) ?? (atributos[.modificationDate] as? Date)
        guard let criado else { return nil }
        return max(0, Date().timeIntervalSince(criado) / 60)
    }

    static func criacao(de url: URL) -> Double? {
        guard let atributos = try? FileManager.default.attributesOfItem(atPath: url.path),
              let criado = atributos[.creationDate] as? Date else { return nil }
        return criado.timeIntervalSince1970
    }

    static func medir(bundleFreeFire: URL?, versao: String) -> [Probe] {
        var probes: [Probe] = []

        if let minutos = bootUptimeMin() {
            if minutos < 10 {
                probes.append(Probe(id: "boot_recente", family: "higiene", state: .suspeito,
                                    detail: String(format: "ligado há %.0f min", minutos)))
            } else if minutos < 60 {
                probes.append(Probe(id: "boot_recente_contexto", family: "higiene",
                                    state: .suspeito,
                                    detail: String(format: "ligado há %.0f min", minutos)))
            }
        }

        let usb = interfacesUSB()
        if usb.ncm {
            probes.append(Probe(id: "usb_host_ncm", family: "higiene", state: .suspeito,
                                detail: "interface en* com link-local (host USB)"))
        }
        if usb.confiavel {
            probes.append(Probe(id: "usb_host_confiavel", family: "higiene", state: .suspeito,
                                detail: "interface anpi* (host pareado, RemoteXPC)"))
        }

        if let bundle = bundleFreeFire, let minutos = idadeMinutos(de: bundle) {
            if minutos < 180 {
                let atual = criacao(de: bundle) ?? 0
                if let primeira = EstadoPersistente.primeiraCriacaoBundle() {
                    // A1: creationDate avançou. Versão igual = reinstall; diferente = update.
                    if atual > primeira + 60 {
                        let versaoAnterior = EstadoPersistente.primeiraVersaoBundle() ?? versao
                        if versaoAnterior == versao {
                            probes.append(Probe(id: "ff_reinstalado", family: "higiene",
                                                state: .suspeito,
                                                detail: String(format: "bundle recriado há %.0f min (mesma versão)", minutos)))
                        } else {
                            EstadoPersistente.atualizarBundle(criacao: atual, versao: versao)
                        }
                    }
                } else {
                    EstadoPersistente.atualizarBundle(criacao: atual, versao: versao)
                    probes.append(Probe(id: "ff_reinstalado", family: "higiene",
                                        state: .indeterminado,
                                        detail: "sem first_seen no Keychain — não dá para provar reinstalação"))
                }
            } else if minutos < 1440 {
                probes.append(Probe(id: "ff_instalado_ha_min", family: "higiene", state: .suspeito,
                                    detail: String(format: "bundle do FF com %.0f min", minutos)))
            }
        }

        // B1: o relógio do guard é o primeiro contato do device_id, não a creationDate.
        let agora = Date().timeIntervalSince1970
        let marco = Marco.firstSeen(atual: agora,
                                    armazenado: EstadoPersistente.primeiraVezGuard())
        if marco.novo {
            EstadoPersistente.gravar(String(marco.valor), "first_seen_guard")
            probes.append(Probe(id: "ac_recem_instalado", family: "higiene",
                                state: .indeterminado,
                                detail: "sem first_seen_guard — indeterminado, peso 0"))
        } else {
            let minutos = (agora - marco.valor) / 60
            if minutos < 30 {
                probes.append(Probe(id: "ac_recem_instalado", family: "higiene", state: .suspeito,
                                    detail: String(format: "primeiro contato há %.0f min", minutos)))
            }
        }
        return probes
    }
}
