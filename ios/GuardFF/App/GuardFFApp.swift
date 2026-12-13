import SwiftUI

@main
struct GuardFFApp: App {
    private var emTeste: Bool {
        ProcessInfo.processInfo.environment["XCTestConfigurationFilePath"] != nil
    }

    var body: some Scene {
        WindowGroup {
            if emTeste {
                // O alvo de testes só precisa carregar o módulo; a UI pesada não sobe.
                Text("testes")
            } else {
                GuardView()
                    .preferredColorScheme(.dark)
            }
        }
    }
}
