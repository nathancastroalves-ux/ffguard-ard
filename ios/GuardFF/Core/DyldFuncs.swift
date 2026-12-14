import Darwin
import MachO

/// dyld expostas por dlsym como `@convention(c)`. Declarar com `@_silgen_name`
/// quebra no build Release (-Owholemodule) porque o SDK já as expõe como ponteiro
/// de função C.
enum DyldFuncs {
    static let contagem: @convention(c) () -> UInt32 = carregar("_dyld_image_count")
    static let nome: @convention(c) (UInt32) -> UnsafePointer<CChar>? =
        carregar("_dyld_get_image_name")
    static let cabecalho: @convention(c) (UInt32) -> UnsafePointer<mach_header>? =
        carregar("_dyld_get_image_header")

    private static func carregar<T>(_ simbolo: String) -> T {
        let ponteiro = dlsym(UnsafeMutableRawPointer(bitPattern: -2), simbolo)
        guard let ponteiro else {
            fatalError("símbolo ausente: \(simbolo)")
        }
        return unsafeBitCast(ponteiro, to: T.self)
    }
}
