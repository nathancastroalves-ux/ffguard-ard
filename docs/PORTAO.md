# Portão de compilação

O portão tem três degraus. Enquanto o primeiro não ficar verde, a bancada não começa.

## 1. Motor em Swift (local ou CI)

```bash
# macOS / Linux com Swift
cd ios && swift test

# Windows com toolchain instalado (precisa de Visual Studio Build Tools + admin)
winget install --id Swift.Toolchain -e --source winget
cd ios && swift test
```

No CI: job `motor-windows` (`windows-2025`, `MaxDesiatov/swift-windows-action`,
`swift test --package-path ios`).

## 2. Projeto gerado e build device

```bash
cd ios
brew install xcodegen
xcodegen generate
xcodebuild -project GuardFF.xcodeproj -scheme GuardFF \
  -destination 'generic/platform=iOS' -configuration Debug \
  CODE_SIGNING_ALLOWED=NO build
```

## 3. Testes, archive e IPA não assinado

```bash
cd ios
xcodebuild -project GuardFF.xcodeproj -scheme GuardFF \
  -destination 'platform=iOS Simulator,name=iPhone 16' \
  CODE_SIGNING_ALLOWED=NO test

xcodebuild -project GuardFF.xcodeproj -scheme GuardFF \
  -destination 'generic/platform=iOS' -archivePath build/GuardFF.xcarchive \
  CODE_SIGNING_ALLOWED=NO archive
mkdir -p build/Payload
cp -R build/GuardFF.xcarchive/Products/Applications/GuardFF.app build/Payload/
( cd build && zip -qry moonguard-unsigned.ipa Payload )
```

Ou tudo de uma vez: `bash scripts/gate.sh`.

## Critério de verde

- `swift test` verde (6 testes do pacote Motor);
- `xcodebuild build` sem erro;
- `xcodebuild test` verde (4 testes do alvo GuardFFTests);
- `ios/build/moonguard-unsigned.ipa` presente e publicado como artifact
  `moonguard-unsigned-ipa`.

Só então: instalar com Sideloadly no A12/A13 e rodar o T1 (`docs/T1.md`).
