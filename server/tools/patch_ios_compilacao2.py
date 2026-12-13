"""Correções de compilação iOS: dyld via silgen, Vision, SecKey cast, Int32→UInt32."""
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent.parent

# A) Jailbreak: declara dyld via @_silgen_name e troca as chamadas
p = RAIZ / "ios/GuardFF/Probes/Jailbreak.swift"
t = p.read_text(encoding="utf-8")
if "_silgen_name(\"_dyld_image_count\")" not in t:
    marcador = "/// Camada B"
    decl = '''@_silgen_name("_dyld_image_count")
private func dyldImageCount() -> UInt32

@_silgen_name("_dyld_get_image_name")
private func dyldImageName(_ indice: UInt32) -> UnsafePointer<CChar>?

'''
    t = t.replace(marcador, decl + marcador, 1)
t = t.replace("_dyld_image_count()", "dyldImageCount()")
t = t.replace("_dyld_get_image_name(", "dyldImageName(")
p.write_text(t, encoding="utf-8")

# B) AnexoLobby: Vision
p = RAIZ / "ios/GuardFF/UI/AnexoLobby.swift"
t = p.read_text(encoding="utf-8")
if "import Vision" not in t:
    t = t.replace("import UIKit", "import UIKit\nimport Vision", 1)
p.write_text(t, encoding="utf-8")

# C) DeviceBinding: cast incondicional de CFTypeRef para SecKey
p = RAIZ / "ios/GuardFF/Net/DeviceBinding.swift"
t = p.read_text(encoding="utf-8")
assert "return (item as? SecKey)" in t
t = t.replace("return (item as? SecKey)", "return unsafeBitCast(item, to: SecKey.self)")
p.write_text(t, encoding="utf-8")

# D) DiagnosticoT1: Int32 -> UInt32 nas duas atribuições
p = RAIZ / "ios/GuardFF/UI/DiagnosticoT1.swift"
t = p.read_text(encoding="utf-8")
t = t.replace("assinaturaOffset = inteiro32(dados, posicao + 8)",
              "assinaturaOffset = UInt32(bitPattern: inteiro32(dados, posicao + 8))")
t = t.replace("assinaturaTamanho = inteiro32(dados, posicao + 12)",
              "assinaturaTamanho = UInt32(bitPattern: inteiro32(dados, posicao + 12))")
p.write_text(t, encoding="utf-8")

print("ok: dyld, Vision, SecKey e Int32 corrigidos")
