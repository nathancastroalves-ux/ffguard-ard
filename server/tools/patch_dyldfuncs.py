"""Release: dyld via DyldFuncs (remove silgen conflitante)."""
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent.parent

# Jailbreak: remove declarações silgen e usa DyldFuncs
p = RAIZ / "ios/GuardFF/Probes/Jailbreak.swift"
t = p.read_text(encoding="utf-8")
t = t.replace('''@_silgen_name("_dyld_image_count")
private func dyldImageCount() -> UInt32

@_silgen_name("_dyld_get_image_name")
private func dyldImageName(_ indice: UInt32) -> UnsafePointer<CChar>?

''', "")
t = t.replace("_dyld_image_count()", "DyldFuncs.contagem()")
t = t.replace("_dyld_get_image_name(", "DyldFuncs.nome(")
p.write_text(t, encoding="utf-8")

# OwnIntegrity: idem + header via DyldFuncs
p = RAIZ / "ios/GuardFF/Probes/OwnIntegrity.swift"
t = p.read_text(encoding="utf-8")
inicio = t.find("private func cabecalhoProprio()")
if inicio != -1:
    fim = t.find("\n}\n", inicio) + 3
    t = t[:inicio] + '''private func cabecalhoProprio() -> UnsafePointer<mach_header>? {
    DyldFuncs.cabecalho(0)
}

''' + t[fim:]
t = t.replace("_dyld_image_count()", "DyldFuncs.contagem()")
t = t.replace("_dyld_get_image_name(", "DyldFuncs.nome(")
t = t.replace("_dyld_get_image_header(", "DyldFuncs.cabecalho(")
p.write_text(t, encoding="utf-8")

print("ok: dyld via DyldFuncs")
