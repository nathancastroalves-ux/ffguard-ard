import SwiftUI

@main
struct GuardFFApp: App {
    var body: some Scene {
        WindowGroup {
            GuardView()
                .preferredColorScheme(.dark)
        }
    }
}
