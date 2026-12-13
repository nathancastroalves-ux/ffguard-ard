import Foundation
import ObjectiveC

struct AppInstalado {
    let bundleID: String
    let nome: String
    let url: URL?
}

/// `LSApplicationWorkspace` é API privada tolerada. Serve só para localizar o bundle
/// do Free Fire e listar o inventário — nada é escrito nem executado.
enum AppLookup {
    private static func workspace() -> NSObject? {
        _ = dlopen("/System/Library/Frameworks/MobileCoreServices.framework/MobileCoreServices", RTLD_NOW)
        guard let cls: AnyClass = NSClassFromString("LSApplicationWorkspace") else { return nil }
        let sel = NSSelectorFromString("defaultWorkspace")
        guard let metodo = class_getClassMethod(cls, sel) else { return nil }
        typealias Fn = @convention(c) (AnyClass, Selector) -> AnyObject?
        let fn = unsafeBitCast(method_getImplementation(metodo), to: Fn.self)
        return fn(cls, sel) as? NSObject
    }

    private static func texto(_ obj: NSObject, _ chave: String) -> String? {
        let sel = NSSelectorFromString(chave)
        guard obj.responds(to: sel) else { return nil }
        return obj.perform(sel)?.takeUnretainedValue() as? String
    }

    private static func url(_ obj: NSObject, _ chave: String) -> URL? {
        let sel = NSSelectorFromString(chave)
        guard obj.responds(to: sel) else { return nil }
        return obj.perform(sel)?.takeUnretainedValue() as? URL
    }

    static func instalados() -> [AppInstalado] {
        guard let ws = workspace() else { return [] }
        let sel = NSSelectorFromString("allInstalledApplications")
        guard ws.responds(to: sel),
              let lista = ws.perform(sel)?.takeUnretainedValue() as? [NSObject]
        else { return [] }

        return lista.compactMap { proxy in
            guard let bid = texto(proxy, "applicationIdentifier") else { return nil }
            return AppInstalado(
                bundleID: bid,
                nome: texto(proxy, "localizedName") ?? bid,
                url: url(proxy, "bundleURL")
            )
        }
    }

    /// Ordem de busca: Free Fire global, FF MAX, depois qualquer bundle `com.dts.*`
    /// cuja URL exista. Nunca devolve o primeiro `com.dts.*` sem URL.
    static func freeFire() -> AppInstalado? {
        let apps = instalados()
        for alvo in ["com.dts.freefireth", "com.dts.freefiremax"] {
            if let achado = apps.first(where: { $0.bundleID == alvo }) { return achado }
        }
        return apps.first { $0.bundleID.hasPrefix("com.dts.") && $0.url != nil }
    }
}
