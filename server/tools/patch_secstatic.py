"""Remove SecStaticCode (indisponível no SDK iOS) e usa MachOAlvo em todo lugar."""
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent.parent

# A) OwnIntegrity: segment_64 -> segment_command_64
p = RAIZ / "ios/GuardFF/Probes/OwnIntegrity.swift"
t = p.read_text(encoding="utf-8")
assert "segment_64.self" in t
p.write_text(t.replace("segment_64.self", "segment_command_64.self"), encoding="utf-8")

# B) Perifericos: coalescedKeyboard -> coalesced
p = RAIZ / "ios/GuardFF/Probes/Perifericos.swift"
t = p.read_text(encoding="utf-8")
assert "GCKeyboard.coalescedKeyboard" in t
p.write_text(t.replace("GCKeyboard.coalescedKeyboard", "GCKeyboard.coalesced"), encoding="utf-8")

# C) SandboxCheck: troca o bloco SecStaticCode
p = RAIZ / "ios/GuardFF/Probes/SandboxCheck.swift"
t = p.read_text(encoding="utf-8")
inicio = t.find("        var code: SecStaticCode?")
fim = t.find('        linhas.append("info.plist=')
assert inicio != -1 and fim != -1 and inicio < fim
novo = '''        var cdhash = "—"
        var criado: OSStatus = -1
        var copiou: OSStatus = -1
        if let laudo = try? MachOAlvo.inspecionar(exeURL) {
            criado = 0
            copiou = laudo.temCodeDirectory ? 0 : -1
            cdhash = laudo.cdhashSHA1 ?? "—"
        }

'''
t = t[:inicio] + novo + t[fim:]
p.write_text(t, encoding="utf-8")

# D) CodeIntegrity: assinaturaEstatica via MachOAlvo
p = RAIZ / "ios/GuardFF/Probes/CodeIntegrity.swift"
t = p.read_text(encoding="utf-8")
inicio = t.find("    private static func assinaturaEstatica(_ bundle: URL) -> Assinatura {")
fim = t.find("\n    }\n", inicio)
assert inicio != -1 and fim != -1
novo = '''    private static func assinaturaEstatica(_ bundle: URL) -> Assinatura {
        let plistURL = bundle.appendingPathComponent("Info.plist")
        let plist = NSDictionary(contentsOf: plistURL) as? [String: Any]
        let executavel = (plist?["CFBundleExecutable"] as? String)
            ?? bundle.deletingPathExtension().lastPathComponent
        let exeURL = bundle.appendingPathComponent(executavel)
        guard let laudo = try? MachOAlvo.inspecionar(exeURL) else {
            return Assinatura(cdhash: nil, team: nil, erro: "mach-o ilegível")
        }
        guard laudo.temCodeDirectory else {
            return Assinatura(cdhash: laudo.cdhashSHA1, team: nil, erro: "sem CodeDirectory")
        }
        return Assinatura(cdhash: laudo.cdhashSHA1, team: nil, erro: nil)
'''
t = t[:inicio] + novo + t[fim:]
p.write_text(t, encoding="utf-8")

# E) DiagnosticoT1: passos 3–5 via MachOAlvo
p = RAIZ / "ios/GuardFF/UI/DiagnosticoT1.swift"
t = p.read_text(encoding="utf-8")
inicio = t.find("        // 3 — SecStaticCodeCreateWithPath")
fim = t.find("        // 6 — stat do Mach-O")
assert inicio != -1 and fim != -1 and inicio < fim
novo = '''        // 3 — executável legível
        let plistT1 = NSDictionary(
            contentsOf: bundle.appendingPathComponent("Info.plist")
        ) as? [String: Any]
        let executavelT1 = (plistT1?["CFBundleExecutable"] as? String)
            ?? bundle.deletingPathExtension().lastPathComponent
        let exeT1 = bundle.appendingPathComponent(executavelT1)
        var legivel = false
        if let handle = try? FileHandle(forReadingFrom: exeT1) {
            defer { try? handle.close() }
            legivel = ((try? handle.read(upToCount: 4096)) ?? nil) != nil
        }
        registrar(3, legivel ? "PASS" : "FAIL", "abre 4 KB do executável", 0, 0,
                  legivel ? "" : "EPERM de sandbox: Camada A indisponível")

        // 4–5 — parser próprio: cdhash do LC_CODE_SIGNATURE
        var cdhashHex = ""
        if let laudo = try? MachOAlvo.inspecionar(exeT1) {
            cdhashHex = laudo.cdhashSHA1 ?? ""
            registrar(4, laudo.temCodeDirectory ? "PASS" : "FAIL",
                      "uuid=\\(laudo.uuid ?? "-") cryptid=\\(laudo.cryptid.map(String.init) ?? "-")",
                      0, 0, "fatia=\\(laudo.fatia)")
        } else {
            registrar(4, "FAIL", "MachOAlvo não parseou", 0, 0, "arquivo ilegível")
        }
        registrar(5, cdhashHex.count == 40 ? "PASS" : "FAIL", cdhashHex, 0, 0,
                  cdhashHex.isEmpty ? "cdhash ausente" : "")

'''
t = t[:inicio] + novo + t[fim:]
p.write_text(t, encoding="utf-8")

print("ok: SecStaticCode removido; MachOAlvo no lugar")
