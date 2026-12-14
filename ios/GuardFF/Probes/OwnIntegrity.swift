import Darwin
import Foundation
import MachO

private func cabecalhoProprio() -> UnsafePointer<mach_header>? {
    guard let simbolo = dlsym(UnsafeMutableRawPointer(bitPattern: -2),
                             "_dyld_get_image_header") else { return nil }
    typealias Fn = @convention(c) (UInt32) -> UnsafePointer<mach_header>?
    return unsafeBitCast(simbolo, to: Fn.self)(0)
}

/// Integridade do próprio processo — o que um tweak injetado não consegue esconder
/// de nós mesmos: páginas RWX, `__TEXT` gravável e imagem carregada fora do sistema.
///
/// Custo: uma varredura de `vm_region` (poucos ms) e um passeio pelos load commands
/// do dyld. Nada de API privada, nada de entitlement.
enum OwnIntegrity {
    struct Laudo {
        var textoGravavel: Bool = false
        var regioesRWX: [String] = []
        var imagensFora: [String] = []
        var imagens: [String] = []
        var injetadasProprias: [String] = []
    }

    /// RASP mínimo: primeiras 16 KB do nosso __TEXT em memória × arquivo no disco.
    /// Hook/patch no guard muda a memória sem tocar o arquivo.
    static func proprioAlterado() -> Bool {
        guard let cabecalho = cabecalhoProprio() else { return false }
        let memoria = Data(bytes: cabecalho, count: 16384)
        guard let exe = Bundle.main.executableURL,
              let disco = try? Data(contentsOf: exe, options: .mappedIfSafe) else {
            return false
        }
        return Data(disco.prefix(16384)) != memoria
    }

    /// Tweaks que precisam estar fora do NOSSO dyld para o relatório valer algo.
    private static let agulhasProprias = ["ellekit", "substitute", "libhooker"]

    /// Prefixos legítimos de imagem em processo iOS limpo.
    private static let prefixosOK = [
        "/System/",
        "/usr/lib/",
        "/usr/libexec/",
        "/private/preboot/Cryptexes/",
        "/Library/",
    ]

    static func medir() -> Laudo {
        var laudo = Laudo()
        #if targetEnvironment(simulator)
        laudo.imagens = imagensCarregadas().map(\.nome)
        return laudo
        #else
        laudo.regioesRWX = regioesExecutaveisEGravaveis()
        laudo.textoGravavel = textoGravavel()
        let carregadas = imagensCarregadas()
        laudo.imagens = carregadas.map { "\($0.uuid) \($0.nome)" }
        laudo.imagensFora = carregadas.filter { foraDoSistema($0.caminho) }.map { $0.nome }
        laudo.injetadasProprias = carregadas
            .filter { imagem in
                agulhasProprias.contains { imagem.nome.lowercased().contains($0) }
            }
            .map { $0.nome }
        return laudo
        #endif
    }

    // MARK: - permissões de página

    private static func regioesExecutaveisEGravaveis() -> [String] {
        var achados: [String] = []
        var endereco: vm_address_t = 0
        var iteracoes = 0

        while iteracoes < 20000 {
            iteracoes += 1
            var info = vm_region_basic_info_64()
            var contagem = mach_msg_type_number_t(
                MemoryLayout<vm_region_basic_info_64>.size / MemoryLayout<integer_t>.size
            )
            var objeto: mach_port_t = 0
            var tamanho: vm_size_t = 0

            let resultado = withUnsafeMutablePointer(to: &info) { ponteiro -> kern_return_t in
                ponteiro.withMemoryRebound(to: integer_t.self, capacity: Int(contagem)) { base in
                    vm_region_64(
                        mach_task_self_, &endereco, &tamanho,
                        vm_region_flavor_t(VM_REGION_BASIC_INFO_64),
                        base, &contagem, &objeto
                    )
                }
            }
            if resultado != KERN_SUCCESS || tamanho == 0 { break }

            let permissoes = info.protection
            let rwx = (permissoes & VM_PROT_READ) != 0
                && (permissoes & VM_PROT_WRITE) != 0
                && (permissoes & VM_PROT_EXECUTE) != 0
            if rwx {
                achados.append(String(format: "0x%llx+0x%llx", UInt64(endereco), UInt64(tamanho)))
            }
            endereco += tamanho
        }
        return achados
    }

    private static func textoGravavel() -> Bool {
        guard let cabecalho = cabecalhoPrincipal() else { return false }
        let ponteiro = UnsafeRawPointer(cabecalho)
        var deslocamento = MemoryLayout<mach_header_64>.size
        for _ in 0..<Int(cabecalho.pointee.ncmds) {
            let comando = ponteiro.advanced(by: deslocamento)
                .assumingMemoryBound(to: load_command.self)
            if comando.pointee.cmd == LC_SEGMENT_64 {
                let segmento = ponteiro.advanced(by: deslocamento)
                    .assumingMemoryBound(to: segment_command_64.self).pointee
                if nomeDoSegmento(segmento.segname) == "__TEXT" {
                    return segmento.initprot & VM_PROT_WRITE != 0
                }
            }
            deslocamento += Int(comando.pointee.cmdsize)
        }
        return false
    }

    // MARK: - dyld

    private struct Imagem {
        let caminho: String
        let nome: String
        let uuid: String
    }

    private static func imagensCarregadas() -> [Imagem] {
        var saida: [Imagem] = []
        let total = _dyld_image_count()
        for i in 0..<total {
            guard let bruto = _dyld_get_image_name(i) else { continue }
            let caminho = String(cString: bruto)
            let nome = (caminho as NSString).lastPathComponent
            var uuid = "sem-uuid"
            if let cabecalho = _dyld_get_image_header(i) {
                uuid = uuidDaImagem(cabecalho) ?? uuid
            }
            saida.append(Imagem(caminho: caminho, nome: nome, uuid: uuid))
        }
        return saida
    }

    private static func cabecalhoPrincipal() -> UnsafePointer<mach_header_64>? {
        let caminho = Bundle.main.executablePath ?? ""
        let total = _dyld_image_count()
        for i in 0..<total {
            guard let bruto = _dyld_get_image_name(i),
                  let cabecalho = _dyld_get_image_header(i) else { continue }
            if String(cString: bruto) == caminho {
                return UnsafeRawPointer(cabecalho)
                    .assumingMemoryBound(to: mach_header_64.self)
            }
        }
        return nil
    }

    /// LC_UUID direto do Mach-O em memória: renomear o dylib não esconde a identidade.
    private static func uuidDaImagem(_ cabecalho: UnsafePointer<mach_header>) -> String? {
        let base = UnsafeRawPointer(cabecalho)
        let quantidade = Int(cabecalho.pointee.ncmds)
        var deslocamento = MemoryLayout<mach_header>.size
        for _ in 0..<quantidade {
            let comando = base.advanced(by: deslocamento).assumingMemoryBound(to: load_command.self)
            if comando.pointee.cmd == LC_UUID {
                let uuid = base.advanced(by: deslocamento)
                    .assumingMemoryBound(to: uuid_command.self).pointee.uuid
                return withUnsafeBytes(of: uuid) { bruto in
                    bruto.map { String(format: "%02x", $0) }.joined()
                }
            }
            deslocamento += Int(comando.pointee.cmdsize)
        }
        return nil
    }

    private static func nomeDoSegmento(
        _ bruto: (Int8, Int8, Int8, Int8, Int8, Int8, Int8, Int8,
                  Int8, Int8, Int8, Int8, Int8, Int8, Int8, Int8)
    ) -> String {
        var copia = bruto
        return withUnsafeBytes(of: &copia) { bytes in
            String(decoding: bytes.prefix { $0 != 0 }, as: UTF8.self)
        }
    }

    private static func foraDoSistema(_ caminho: String) -> Bool {
        if caminho.hasPrefix(Bundle.main.bundlePath) { return false }
        return !prefixosOK.contains { caminho.hasPrefix($0) }
    }
}
