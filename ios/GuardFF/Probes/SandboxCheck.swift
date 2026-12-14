import DeviceCheck
import Foundation
import Security

/// Bloco 13.1 — prova em device se a Camada A consegue medir o bundle de terceiro.
///
/// Roda em um toque, não altera nada e devolve texto para copiar. É o primeiro
/// teste a fazer no aparelho: define se o produto entrega hash de binário ou se
/// opera em modo degradado (só rede + identidade).
enum SandboxCheck {
    static func executar() -> String {
        var linhas: [String] = ["MOON GUARD — diagnóstico 13.1", ""]
        let apps = AppLookup.instalados()
        linhas.append("LSApplicationWorkspace: " +
                      (apps.isEmpty ? "vazio — sandbox negou a listagem" : "\(apps.count) apps"))

        guard let app = AppLookup.freeFire(), let bundle = app.url else {
            linhas.append("Free Fire: NÃO localizado")
            linhas.append("")
            linhas.append("VEREDITO: CAMINHO B DEGRADADO")
            linhas.append("Camada A fica indeterminada em todas as partidas.")
            return linhas.joined(separator: "\n")
        }

        linhas.append("bundle: \(bundle.path)")

        let plistURL = bundle.appendingPathComponent("Info.plist")
        let plist = NSDictionary(contentsOf: plistURL) as? [String: Any]
        let leuPlist = plist != nil
        let executavel = (plist?["CFBundleExecutable"] as? String)
            ?? bundle.deletingPathExtension().lastPathComponent
        let exeURL = bundle.appendingPathComponent(executavel)
        let leuExe = consegueLer(exeURL)
        var tamanho: Int64 = 0
        if let atributos = try? FileManager.default.attributesOfItem(atPath: exeURL.path),
           let valor = atributos[.size] as? Int64 {
            tamanho = valor
        }
        let scInfo = FileManager.default.fileExists(
            atPath: bundle.appendingPathComponent("SC_Info").path
        )

        var cdhash = "—"
        var criado: OSStatus = -1
        var copiou: OSStatus = -1
        if let laudo = try? MachOAlvo.inspecionar(exeURL) {
            criado = 0
            copiou = laudo.temCodeDirectory ? 0 : -1
            cdhash = laudo.cdhashSHA1 ?? "—"
        }

        linhas.append("info.plist=\(leuPlist ? 1 : 0)  bytes=\(leuExe ? 1 : 0)  " +
                      "secstatic=\(criado)  signing=\(copiou)")
        linhas.append("executável: \(executavel)  tamanho≈\(tamanho)  SC_Info=\(scInfo ? 1 : 0)")
        linhas.append("cdhash: \(cdhash)")
        if let versao = plist?["CFBundleShortVersionString"] as? String {
            linhas.append("versão instalada: \(versao)")
        }
        linhas.append("")

        if leuPlist && leuExe {
            linhas.append("VEREDITO: CAMINHO B CONFIRMADO")
            linhas.append("Hash de arquivo, ranges, SC_Info e versão funcionam neste aparelho.")
        } else {
            linhas.append("VEREDITO: CAMINHO B DEGRADADO")
            linhas.append("O sandbox negou leitura. Camada A vira indeterminada e a")
            linhas.append("partida cai na fila manual — defesa passa a ser D + E.")
        }

        // Bloco 14.2 — App Attest precisa de entitlement de conta paga.
        linhas.append("")
        if #available(iOS 14.0, *) {
            let suportado = DCAppAttestService.shared.isSupported
            linhas.append("App Attest (isSupported): \(suportado ? "sim" : "não")")
            if suportado {
                linhas.append("Se generateKey falhar depois, o entitlement não está no perfil:")
                linhas.append("fallback de binding P-256 + grafo de aparelho assume.")
            } else {
                linhas.append("14.2 FALHOU: sem App Attest. Fallback de binding ativo.")
            }
        } else {
            linhas.append("App Attest indisponível neste iOS.")
        }
        return linhas.joined(separator: "\n")
    }

    /// Abre 4 KB, não o binário inteiro: mede permissão sem carregar 100 MB.
    private static func consegueLer(_ url: URL) -> Bool {
        guard let handle = try? FileHandle(forReadingFrom: url) else { return false }
        defer { try? handle.close() }
        guard let bloco = try? handle.read(upToCount: 4096) else { return false }
        return !bloco.isEmpty
    }
}
