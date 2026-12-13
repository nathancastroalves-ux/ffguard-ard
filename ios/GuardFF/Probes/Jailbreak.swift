import Darwin
import Foundation
import UIKit

@_silgen_name("_dyld_image_count")
private func dyldImageCount() -> UInt32

@_silgen_name("_dyld_get_image_name")
private func dyldImageName(_ indice: UInt32) -> UnsafePointer<CChar>?

/// Camada B — jailbreak, injeção, depurador.
///
/// O probe que tweak nenhum esconde é `fork()`: é fato de kernel, não de userspace.
/// Todos os símbolos são resolvidos por `dlsym` na libsystem_kernel, fora do GOT —
/// hookear GOT da libc é justamente o que o FairGuard detecta.
enum Jailbreak {
    static func forkEscapou() -> Bool {
        #if targetEnvironment(simulator)
        return false
        #else
        guard let h = dlopen("/usr/lib/system/libsystem_kernel.dylib", RTLD_NOW),
              let s = dlsym(h, "fork") else { return false }
        typealias ForkFn = @convention(c) () -> pid_t
        let fork = unsafeBitCast(s, to: ForkFn.self)
        let pid = fork()
        if pid == 0 { _exit(0) }
        if pid > 0 {
            var status: Int32 = 0
            waitpid(pid, &status, 0)
            return true
        }
        return false
        #endif
    }

    /// Diretório de jailbreak só conta se existir **e** não estiver vazio:
    /// `/var/jb` vazio é decoy de Shadow/Liberty.
    static func raizesJB() -> [String] {
        let fm = FileManager.default
        var achados: [String] = []
        for caminho in ["/var/jb", "/var/jb/Applications", "/cores/binpack",
                        "/private/preboot/active/jb-root", "/usr/libexec/ellekit"] {
            guard fm.fileExists(atPath: caminho) else { continue }
            if let itens = try? fm.contentsOfDirectory(atPath: caminho), !itens.isEmpty {
                achados.append(caminho)
            }
        }
        return achados
    }

    static func imagensInjetadas() -> [String] {
        let agulhas = ["ellekit", "substitute", "libhooker", "tweakloader", "frida-agent",
                       "fridagadget", "cycript", "mobilesubstrate", "libhooker", "afc2",
                       "rocketbootstrap", "colorpicker"]
        var achados: [String] = []
        let total = dyldImageCount()
        for i in 0..<total {
            guard let bruto = dyldImageName(i) else { continue }
            let caminho = String(cString: bruto).lowercased()
            if agulhas.contains(where: { caminho.contains($0) }) {
                achados.append((caminho as NSString).lastPathComponent)
            }
        }
        return Array(Set(achados)).sorted()
    }

    static func depuradorPresente() -> Bool {
        var info = kinfo_proc()
        var tamanho = MemoryLayout<kinfo_proc>.stride
        var mib: [Int32] = [CTL_KERN, KERN_PROC, KERN_PROC_PID, getpid()]
        let r = sysctl(&mib, u_int(mib.count), &info, &tamanho, nil, 0)
        guard r == 0 else { return false }
        return (info.kp_proc.p_flag & P_TRACED) != 0
    }

    /// Frida escuta em 27042 por padrão.
    static func portaAberta(_ porta: UInt16 = 27042, timeoutMS: Int32 = 90) -> Bool {
        let fd = socket(AF_INET, SOCK_STREAM, 0)
        guard fd >= 0 else { return false }
        defer { close(fd) }

        var no = sockaddr_in()
        no.sin_family = sa_family_t(AF_INET)
        no.sin_port = porta.bigEndian
        no.sin_addr.s_addr = inet_addr("127.0.0.1")
        no.sin_len = UInt8(MemoryLayout<sockaddr_in>.size)

        let flags = fcntl(fd, F_GETFL, 0)
        _ = fcntl(fd, F_SETFL, flags | O_NONBLOCK)

        let conectou = withUnsafePointer(to: &no) { ptr -> Int32 in
            ptr.withMemoryRebound(to: sockaddr.self, capacity: 1) { sa in
                connect(fd, sa, socklen_t(MemoryLayout<sockaddr_in>.size))
            }
        }
        if conectou == 0 { return true }
        guard errno == EINPROGRESS else { return false }

        var pfd = pollfd(fd: fd, events: Int16(POLLOUT), revents: 0)
        guard poll(&pfd, 1, timeoutMS) > 0 else { return false }

        var erro: Int32 = 0
        var tam = socklen_t(MemoryLayout<Int32>.size)
        guard getsockopt(fd, SOL_SOCKET, SO_ERROR, &erro, &tam) == 0 else { return false }
        return erro == 0
    }

    /// 2+ esquemas de jailbreak respondendo. Um só é ruído: apps comuns registram.
    @MainActor
    static func esquemasJB() -> [String] {
        let esquemas = ["cydia", "sileo", "zbra", "filza", "undecimus", "activator"]
        var abertos: [String] = []
        for nome in esquemas {
            guard let url = URL(string: "\(nome)://") else { continue }
            if UIApplication.shared.canOpenURL(url) { abertos.append(nome) }
        }
        return abertos
    }

    /// Frida renomeada ainda exporta os próprios símbolos. 2 de 3 já é Frida.
    static func fridaPorExport() -> [String] {
        let alvos = ["_frida_agent_main", "_gum_interceptor_obtain", "_gum_invocation_obtain"]
        var achados: Set<String> = []
        let total = dyldImageCount()
        for i in 0..<total {
            guard let bruto = dyldImageName(i) else { continue }
            let caminho = String(cString: bruto)
            guard let handle = dlopen(caminho, RTLD_NOLOAD | RTLD_NOW) else { continue }
            for simbolo in alvos where dlsym(handle, simbolo) != nil {
                achados.insert(simbolo)
            }
            dlclose(handle)
        }
        return achados.sorted()
    }

    /// Threads do Frida: `gum-js-loop`, `gmain`, `gdbus`.
    static func threadsSuspeitas() -> [String] {
        let agulhas = ["gum", "frida", "gmain", "gdbus"]
        var lista: thread_act_array_t?
        var contagem: mach_msg_type_number_t = 0
        guard task_threads(mach_task_self_, &lista, &contagem) == KERN_SUCCESS,
              let lista, contagem > 0 else { return [] }
        defer {
            vm_deallocate(
                mach_task_self_,
                vm_address_t(UInt(bitPattern: lista)),
                vm_size_t(Int(contagem) * MemoryLayout<thread_t>.stride)
            )
        }

        var achados: [String] = []
        for i in 0..<Int(contagem) {
            var info = thread_extended_info_data_t()
            var tamanho = mach_msg_type_number_t(
                MemoryLayout<thread_extended_info_data_t>.size / MemoryLayout<integer_t>.size
            )
            let resultado = withUnsafeMutablePointer(to: &info) { ponteiro -> kern_return_t in
                ponteiro.withMemoryRebound(to: integer_t.self, capacity: Int(tamanho)) { base in
                    thread_info(lista[i], thread_flavor_t(THREAD_EXTENDED_INFO), base, &tamanho)
                }
            }
            guard resultado == KERN_SUCCESS else { continue }
            let nome = withUnsafeBytes(of: &info.pth_name) { bytes in
                String(decoding: bytes.prefix { $0 != 0 }, as: UTF8.self)
            }
            if !nome.isEmpty, agulhas.contains(where: { nome.lowercased().contains($0) }) {
                achados.append(nome)
            }
        }
        return Array(Set(achados)).sorted()
    }

    static func medir() -> [Probe] {
        var probes: [Probe] = []

        // fork() cria processo de verdade: medir uma vez só.
        let escapou = forkEscapou()
        probes.append(Probe(
            id: "fork_escapou", family: "B",
            state: escapou ? .suspeito : .ok,
            detail: escapou ? "fork() retornou > 0 — kernel sem confinamento" : "fork() bloqueado"
        ))

        let raizes = raizesJB()
        probes.append(Probe(
            id: "var_jb_presente", family: "B",
            state: raizes.isEmpty ? .ok : .suspeito,
            detail: raizes.isEmpty ? "nenhuma raiz de jailbreak" : "raízes: " + raizes.joined(separator: ", ")
        ))

        // Hide Jailbreak esconde o bootstrap, não o fork. A combinação é o tell.
        if escapou && raizes.isEmpty {
            probes.append(Probe(
                id: "hide_jailbreak_suspeito", family: "B", state: .suspeito,
                detail: "fork() OK com /var/jb ausente ou vazio — Hide Jailbreak"
            ))
        }

        let imagens = imagensInjetadas()
        probes.append(Probe(
            id: "dylib_injetada", family: "B",
            state: imagens.isEmpty ? .ok : .suspeito,
            detail: imagens.isEmpty ? "dyld limpo" : "imagens: " + imagens.joined(separator: ", ")
        ))

        let traced = depuradorPresente()
        probes.append(Probe(
            id: "debugger_ptraced", family: "B",
            state: traced ? .suspeito : .ok,
            detail: traced ? "P_TRACED ligado" : "sem depurador"
        ))

        let frida = portaAberta()
        probes.append(Probe(
            id: "porta_27042", family: "B",
            state: frida ? .suspeito : .ok,
            detail: frida ? "127.0.0.1:27042 aceitando conexão" : "porta fechada"
        ))

        let exportados = fridaPorExport()
        probes.append(Probe(
            id: "frida_export", family: "B",
            state: exportados.count >= 2 ? .suspeito : .ok,
            detail: exportados.isEmpty ? "nenhum símbolo do Gum" : exportados.joined(separator: ", ")
        ))

        let threads = threadsSuspeitas()
        probes.append(Probe(
            id: "frida_thread", family: "B",
            state: threads.isEmpty ? .ok : .suspeito,
            detail: threads.isEmpty ? "nenhuma thread do Gum" : threads.joined(separator: ", ")
        ))

        return probes
    }

    @MainActor
    static func medirEsquemas() -> Probe {
        let abertos = esquemasJB()
        return Probe(
            id: "scheme_jb_2mais", family: "B",
            state: abertos.count >= 2 ? .suspeito : .ok,
            detail: abertos.isEmpty ? "nenhum esquema JB" : "abertos: " + abertos.joined(separator: ", ")
        )
    }
}
