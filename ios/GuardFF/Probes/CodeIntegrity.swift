import Foundation
import Security

/// Camada A — identidade do binário.
///
/// Dois caminhos, na ordem:
/// 1. leitura direta do arquivo dentro do bundle (`FileHandle`) — não depende de
///    `SecStaticCode` e é o que mede o binário de terceiro de verdade;
/// 2. `SecStaticCodeCopySigningInformation` — reforço, só quando o sandbox deixa.
///
/// Se nada responder, o resultado é `indeterminado` — nunca "limpo".
enum CodeIntegrity {
    static let idsFreeFire = ["com.dts.freefireth", "com.dts.freefiremax"]

    struct Resultado {
        var fatos: Fatos
        var probes: [Probe]
    }

    static func inspecionar() -> Resultado {
        var fatos = Fatos()
        var probes: [Probe] = []

        guard let app = AppLookup.freeFire(), let bundle = app.url else {
            // Sem workspace ou sem Free Fire instalado: sandbox pode ter negado.
            probes.append(Probe(
                id: "bundle_ausente",
                family: "A",
                state: AppLookup.instalados().isEmpty ? .indeterminado : .suspeito,
                detail: "não localizei o bundle do Free Fire"
            ))
            return Resultado(fatos: fatos, probes: probes)
        }

        fatos.bundleID = app.bundleID
        let plistURL = bundle.appendingPathComponent("Info.plist")
        let plist = NSDictionary(contentsOf: plistURL) as? [String: Any]
        fatos.versao = (plist?["CFBundleShortVersionString"] as? String) ?? "?"
        fatos.identificador = (plist?["CFBundleIdentifier"] as? String) ?? app.bundleID

        let executavel = (plist?["CFBundleExecutable"] as? String)
            ?? bundle.deletingPathExtension().lastPathComponent
        let exeURL = bundle.appendingPathComponent(executavel)
        fatos.binario = exeURL.path

        fatos.scInfo = FileManager.default.fileExists(
            atPath: bundle.appendingPathComponent("SC_Info").path
        )
        if !fatos.scInfo {
            probes.append(Probe(
                id: "sc_info_ausente", family: "A", state: .suspeito,
                detail: "SC_Info/ ausente — instalação fora da App Store"
            ))
        }

        if let lido = try? Hashing.arquivo(exeURL) {
            fatos.hashArquivo = lido.hex
            fatos.tamanho = lido.bytes
        } else {
            probes.append(Probe(
                id: "binario_ilegivel", family: "A", state: .indeterminado,
                detail: "sandbox não liberou leitura de \(exeURL.lastPathComponent)"
            ))
        }

        let assinatura = assinaturaEstatica(bundle)
        // cdhash é sempre 20 bytes (40 hex). Digest de 32 bytes não é cdhash.
        fatos.cdhash = assinatura.cdhash.map { String($0.prefix(40)) }
        fatos.team = assinatura.team

        // Caminho independente do Security: parse do Mach-O no arquivo.
        if let laudo = try? MachOAlvo.inspecionar(exeURL) {
            fatos.uuid = laudo.uuid
            fatos.cryptid = laudo.cryptid
            fatos.codedirectory = laudo.temCodeDirectory
            if fatos.cdhash == nil {
                fatos.cdhash = laudo.cdhashSHA1 ?? laudo.cdhashSHA256_20
            }
            if !laudo.temCodeDirectory {
                probes.append(Probe(
                    id: "codedirectory_ausente", family: "A", state: .suspeito,
                    detail: "assinatura sem CodeDirectory — binário repackado"
                ))
            }
        } else {
            probes.append(Probe(
                id: "macho_ilegivel", family: "A", state: .indeterminado,
                detail: "não consegui parsear o Mach-O do alvo"
            ))
        }

        // O UnityFramework tem criptografia própria: checar só o executável não basta.
        let unityURL = bundle.appendingPathComponent(
            "Frameworks/UnityFramework.framework/UnityFramework"
        )
        if FileManager.default.fileExists(atPath: unityURL.path),
           let laudoUnity = try? MachOAlvo.inspecionar(unityURL) {
            fatos.cryptidUnity = laudoUnity.cryptid
        }

        if let erro = assinatura.erro {
            probes.append(Probe(
                id: "assinatura_ilegivel", family: "A", state: .indeterminado,
                detail: "SecStaticCode: \(erro)"
            ))
        }

        fatos.prologo = [
            "open": Hashing.prologo("open") ?? "",
            "stat": Hashing.prologo("stat") ?? "",
            "objc_msgSend": Hashing.prologo("objc_msgSend", dylib: "/usr/lib/libobjc.A.dylib") ?? "",
        ].filter { !$0.value.isEmpty }

        return Resultado(fatos: fatos, probes: probes)
    }

    private struct Assinatura {
        var cdhash: String?
        var team: String?
        var erro: String?
    }

    private static func assinaturaEstatica(_ bundle: URL) -> Assinatura {
        var code: SecStaticCode?
        let criado = SecStaticCodeCreateWithPath(bundle as CFURL, SecCSFlags(rawValue: 0), &code)
        guard criado == errSecSuccess, let code else {
            return Assinatura(cdhash: nil, team: nil, erro: "criacao \(criado)")
        }

        let flags = SecCSFlags(
            rawValue: UInt32(kSecCSCheckAllArchitectures) | UInt32(kSecCSCheckNestedCode)
        )
        let valido = SecStaticCodeCheckValidity(code, flags, nil)

        var info: CFDictionary?
        let copiou = SecCodeCopySigningInformation(
            code, SecCSFlags(rawValue: UInt32(kSecCSSigningInformation)), &info
        )
        guard copiou == errSecSuccess, let dic = info as? [String: Any] else {
            return Assinatura(cdhash: nil, team: nil, erro: "assinatura \(copiou)")
        }

        let cdhash = (dic[kSecCodeInfoUnique as String] as? Data).map { Hashing.hex($0) }
        let team = dic[kSecCodeInfoTeamIdentifier as String] as? String
        if valido != errSecSuccess {
            return Assinatura(cdhash: cdhash, team: team, erro: "validade \(valido)")
        }
        return Assinatura(cdhash: cdhash, team: team, erro: nil)
    }
}
