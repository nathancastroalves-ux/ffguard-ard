import CryptoKit
import Darwin
import Foundation

@_silgen_name("csops")
private func csops(_ pid: pid_t, _ ops: UInt32, _ buffer: UnsafeMutableRawPointer?,
                   _ size: Int) -> Int32

@_silgen_name("proc_pidinfo")
private func proc_pidinfo(_ pid: Int32, _ flavor: Int32, _ arg: UInt64,
                          _ buffer: UnsafeMutableRawPointer?, _ size: Int32) -> Int32

@_silgen_name("proc_listpids")
private func proc_listpids(_ tipo: UInt32, _ info: UInt32,
                           _ buffer: UnsafeMutableRawPointer?, _ size: Int32) -> Int32

@_silgen_name("proc_name")
private func proc_name(_ pid: Int32, _ buffer: UnsafeMutableRawPointer?,
                       _ size: UInt32) -> Int32

@_silgen_name("task_for_pid")
private func task_for_pid(_ alvo: mach_port_t, _ pid: Int32,
                          _ task: UnsafeMutablePointer<mach_port_t>) -> kern_return_t

@_silgen_name("mach_vm_read_overwrite")
private func mach_vm_read_overwrite(_ task: mach_port_t, _ endereco: mach_vm_address_t,
                                    _ tamanho: mach_vm_size_t, _ destino: mach_vm_address_t,
                                    _ lidos: UnsafeMutablePointer<mach_vm_size_t>) -> kern_return_t

@_silgen_name("mach_vm_region")
private func mach_vm_region(_ task: mach_port_t,
                            _ endereco: UnsafeMutablePointer<mach_vm_address_t>,
                            _ tamanho: UnsafeMutablePointer<mach_vm_size_t>,
                            _ flavor: Int32, _ info: UnsafeMutableRawPointer?,
                            _ contagem: UnsafeMutablePointer<UInt32>?,
                            _ objeto: UnsafeMutablePointer<mach_port_t>?) -> kern_return_t

/// Q2 — introspecção por camada de custo. Nada bloqueia admissão:
/// camada que falha vira `indeterminado` com errno e a partida segue.
enum Introspecao {
    private static let csOpsCdhsh: UInt32 = 5
    private static let csOpsPidOffset: UInt32 = 6
    private static let csOpsEntitlements: UInt32 = 7
    private static let procPidListFds: Int32 = 1
    private static let procPidRegionPath: Int32 = 8

    struct Resultado {
        var probes: [Probe]
        var capacidade: String
        var memoriaLegivel: Bool
        var pid: Int32
        var errno: Int32
    }

    static func medir(cdhashDisco: String?) -> Resultado {
        var probes: [Probe] = []
        var capacidade = "impossivel"
        var memoriaLegivel = false

        guard let pid = pidDoFreeFire() else {
            probes.append(Probe(id: "introspecao_pid", family: "introspecao",
                                state: .indeterminado, detail: "processo do FF não listado"))
            return Resultado(probes: probes, capacidade: capacidade,
                             memoriaLegivel: false, pid: 0, errno: 0)
        }
        probes.append(Probe(id: "introspecao_pid", family: "introspecao",
                            state: .ok, detail: "pid=\(pid)"))

        // Camada 0 — csops, custo zero.
        var cdhashCsops: String?
        var buffer = [UInt8](repeating: 0, count: 20)
        let rCdhsh = buffer.withUnsafeMutableBytes {
            csops(pid, csOpsCdhsh, $0.baseAddress, 20)
        }
        if rCdhsh == 0 {
            cdhashCsops = buffer.map { String(format: "%02X", $0) }.joined()
            capacidade = "csops"
            probes.append(Probe(id: "csops_cdhash", family: "introspecao",
                                state: .ok, detail: cdhashCsops ?? ""))
            if let disco = cdhashDisco, !disco.isEmpty,
               disco.uppercased() != (cdhashCsops ?? "") {
                probes.append(Probe(id: "patch_em_disco", family: "introspecao",
                                    state: .suspeito,
                                    detail: "csops=\(cdhashCsops ?? "-") disco=\(disco)"))
            }
        } else {
            probes.append(Probe(id: "csops_cdhash", family: "introspecao",
                                state: .indeterminado,
                                detail: "errno=\(errno) rc=\(rCdhsh)"))
        }

        var off: Int64 = 0
        let rOff = withUnsafeMutablePointer(to: &off) {
            csops(pid, csOpsPidOffset, $0, MemoryLayout<Int64>.size)
        }
        probes.append(Probe(id: "csops_pidoffset", family: "introspecao",
                            state: rOff == 0 ? .ok : .indeterminado,
                            detail: rOff == 0 ? "offset=\(off)" : "errno=\(errno)"))

        var ent = [UInt8](repeating: 0, count: 4096)
        let rEnt = ent.withUnsafeMutableBytes {
            csops(pid, csOpsEntitlements, $0.baseAddress, 4096)
        }
        probes.append(Probe(id: "csops_entitlements", family: "introspecao",
                            state: rEnt >= 0 ? .ok : .indeterminado,
                            detail: rEnt >= 0 ? "bytes=\(rEnt)" : "errno=\(errno)"))

        let fds = contarFds(pid)
        probes.append(Probe(id: "proc_fds", family: "introspecao",
                            state: fds >= 0 ? .ok : .indeterminado,
                            detail: fds >= 0 ? "fds=\(fds)" : "errno=\(errno)"))

        let regioes = contarRegioes(pid)
        probes.append(Probe(id: "proc_regioes", family: "introspecao",
                            state: regioes > 0 ? .ok : .indeterminado,
                            detail: "regioes=\(regioes)"))

        var nome = [CChar](repeating: 0, count: 256)
        let rNome = nome.withUnsafeMutableBytes {
            proc_name(pid, $0.baseAddress, UInt32(256))
        }
        probes.append(Probe(id: "proc_tbsd", family: "introspecao",
                            state: rNome > 0 ? .ok : .indeterminado,
                            detail: rNome > 0 ? "nome=\(String(cString: nome))" : "errno=\(errno)"))

        // Camada 1 — task_for_pid, uma chamada.
        var task: mach_port_t = 0
        let rTask = task_for_pid(mach_task_self_, pid, &task)
        if rTask == KERN_SUCCESS, task != 0 {
            memoriaLegivel = true
            if capacidade == "impossivel" { capacidade = "jb" }
            probes.append(Probe(id: "memoria_legivel", family: "introspecao",
                                state: .ok, detail: "task=\(task)"))
            if let base = baseDoMachO(task), let disco = primeiroBlocoDisco() {
                var memoria = [UInt8](repeating: 0, count: 16384)
                var lidos: mach_vm_size_t = 0
                let rLeitura = memoria.withUnsafeMutableBytes { ptr in
                    mach_vm_read_overwrite(task, base, 16384,
                                           mach_vm_address_t(UInt(bitPattern: ptr.baseAddress)),
                                           &lidos)
                }
                if rLeitura == KERN_SUCCESS, Int(lidos) == 16384 {
                    let igual = Data(memoria).prefix(16384) == disco.prefix(16384)
                    probes.append(Probe(id: "memoria_patchada", family: "introspecao",
                                        state: igual ? .ok : .suspeito,
                                        detail: igual ? "16 KB iguais ao disco"
                                                      : "16 KB divergem do disco"))
                } else {
                    probes.append(Probe(id: "memoria_patchada", family: "introspecao",
                                        state: .indeterminado,
                                        detail: "leitura falhou rc=\(rLeitura)"))
                }
            }
            let rwx = regioesRWX(task)
            if rwx > 0 {
                probes.append(Probe(id: "ff_regiao_rwx", family: "introspecao",
                                    state: .suspeito,
                                    detail: "regiões RWX no FF: \(rwx)"))
            }
            mach_port_deallocate(mach_task_self_, task)
        } else {
            probes.append(Probe(id: "memoria_legivel", family: "introspecao",
                                state: .indeterminado,
                                detail: "task_for_pid rc=\(rTask) errno=\(errno) — camada 2 off"))
        }

        return Resultado(probes: probes, capacidade: capacidade,
                         memoriaLegivel: memoriaLegivel, pid: pid, errno: errno)
    }

    /// Q3 — como o guard foi instalado: appstore, sideload ou trollstore.
    static func origemGuard() -> String {
        var ent = [UInt8](repeating: 0, count: 8192)
        let r = ent.withUnsafeMutableBytes {
            csops(getpid(), csOpsEntitlements, $0.baseAddress, 8192)
        }
        let blob = String(decoding: ent.prefix { $0 != 0 }, as: UTF8.self)
        if r >= 0 && blob.contains("platform-application") { return "trollstore" }
        let perfil = Bundle.main.bundleURL.appendingPathComponent("embedded.mobileprovision")
        return FileManager.default.fileExists(atPath: perfil.path) ? "sideload" : "appstore"
    }

    // MARK: - camadas auxiliares

    private static func pidDoFreeFire() -> Int32? {
        let maximo = 4096
        var pids = [Int32](repeating: 0, count: maximo)
        let bytes = pids.withUnsafeMutableBytes {
            proc_listpids(1, 0, $0.baseAddress, Int32(maximo * 4))
        }
        guard bytes > 0 else { return nil }
        let quantidade = Int(bytes) / 4
        for indice in 0..<min(quantidade, maximo) where pids[indice] > 0 {
            var nome = [CChar](repeating: 0, count: 256)
            let lido = nome.withUnsafeMutableBytes {
                proc_name(pids[indice], $0.baseAddress, UInt32(256))
            }
            guard lido > 0 else { continue }
            let texto = String(cString: nome).lowercased()
            if texto.contains("freefire") || texto.contains("free fire") {
                return pids[indice]
            }
        }
        return nil
    }

    private static func contarFds(_ pid: Int32) -> Int32 {
        var espaco = [UInt8](repeating: 0, count: 16 * 1024)
        let bytes = espaco.withUnsafeMutableBytes {
            proc_pidinfo(pid, procPidListFds, 0, $0.baseAddress, Int32(16 * 1024))
        }
        return bytes > 0 ? bytes / 8 : -1
    }

    private static func contarRegioes(_ pid: Int32) -> Int {
        var buffer = [UInt8](repeating: 0, count: 256)
        let lido = buffer.withUnsafeMutableBytes {
            proc_pidinfo(pid, procPidRegionPath, 0, $0.baseAddress, 256)
        }
        return lido > 0 ? 1 : 0
    }

    private static func regioesRWX(_ task: mach_port_t) -> Int {
        var total = 0
        var endereco: mach_vm_address_t = 0x100000000
        for _ in 0..<512 {
            var tamanho: mach_vm_size_t = 0
            var info = vm_region_basic_info_data_64_t()
            var contagem = UInt32(MemoryLayout<vm_region_basic_info_data_64_t>.size / 4)
            var objeto: mach_port_t = 0
            let rc = mach_vm_region(task, &endereco, &tamanho, 9, &info, &contagem, &objeto)
            guard rc == KERN_SUCCESS, tamanho > 0 else { break }
            let escrita = info.protection & VM_PROT_WRITE != 0
            let execucao = info.protection & VM_PROT_EXECUTE != 0
            if escrita && execucao { total += 1 }
            endereco += tamanho
        }
        return total
    }

    private static func baseDoMachO(_ task: mach_port_t) -> mach_vm_address_t? {
        var endereco: mach_vm_address_t = 0x100000000
        for _ in 0..<256 {
            var tamanho: mach_vm_size_t = 0
            var info = vm_region_basic_info_data_64_t()
            var contagem = UInt32(MemoryLayout<vm_region_basic_info_data_64_t>.size / 4)
            var objeto: mach_port_t = 0
            let rc = mach_vm_region(task, &endereco, &tamanho, 9, &info, &contagem, &objeto)
            guard rc == KERN_SUCCESS, tamanho > 0 else { return nil }
            var magia: UInt32 = 0
            var lidos: mach_vm_size_t = 0
            let r = withUnsafeMutablePointer(to: &magia) { ptr in
                mach_vm_read_overwrite(task, endereco, 4,
                                       mach_vm_address_t(UInt(bitPattern: ptr)), &lidos)
            }
            if r == KERN_SUCCESS, magia == 0xFEEDFACF {
                return endereco
            }
            endereco += tamanho
        }
        return nil
    }

    private static func primeiroBlocoDisco() -> Data? {
        guard let app = AppLookup.freeFire(), let bundle = app.url else { return nil }
        let plist = NSDictionary(contentsOf: bundle.appendingPathComponent("Info.plist"))
            as? [String: Any]
        let executavel = (plist?["CFBundleExecutable"] as? String)
            ?? bundle.deletingPathExtension().lastPathComponent
        let exe = bundle.appendingPathComponent(executavel)
        guard let handle = try? FileHandle(forReadingFrom: exe) else { return nil }
        defer { try? handle.close() }
        return try? handle.read(upToCount: 16384)
    }
}
