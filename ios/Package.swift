// swift-tools-version:5.9
import PackageDescription

let package = Package(
    name: "Motor",
    platforms: [.iOS(.v16), .macOS(.v13)],
    products: [
        .library(name: "Motor", targets: ["Motor"]),
        .library(name: "MotorApple", targets: ["MotorApple"]),
    ],
    targets: [
        .target(name: "Motor"),
        .target(name: "MotorApple", dependencies: ["Motor"]),
        .testTarget(name: "MotorTests", dependencies: ["Motor"]),
    ]
)
