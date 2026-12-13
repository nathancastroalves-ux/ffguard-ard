// swift-tools-version:5.9
import PackageDescription

/// Pacote do motor de detecção do cliente. Sem UIKit, Security, Darwin ou CryptoKit:
/// o app injeta as implementações (GuardFF/MotorApple).
let package = Package(
    name: "Motor",
    platforms: [.iOS(.v16), .macOS(.v13)],
    products: [
        .library(name: "Motor", targets: ["Motor"]),
    ],
    targets: [
        .target(name: "Motor"),
        .testTarget(name: "MotorTests", dependencies: ["Motor"]),
    ],
    swiftLanguageVersions: [.v5]
)
