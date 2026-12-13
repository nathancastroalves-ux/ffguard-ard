#!/usr/bin/env bash
# Portão de compilação local (macOS). É o mesmo conjunto do job `ios` do CI.
# Uso: bash scripts/gate.sh
set -euo pipefail

RAIZ="$(cd "$(dirname "$0")/.." && pwd)"
cd "$RAIZ/ios"

echo "== 0. toolchain"
swift --version
xcodebuild -version

echo "== 1. motor (SwiftPM, cliente)"
swift test --package-path . 2>&1 | tail -40

echo "== 2. projeto gerado"
command -v xcodegen >/dev/null 2>&1 || brew install xcodegen
xcodegen generate

echo "== 3. build para device (sem assinatura)"
set -o pipefail
xcodebuild -project GuardFF.xcodeproj -scheme GuardFF \
  -destination 'generic/platform=iOS' -configuration Debug \
  CODE_SIGNING_ALLOWED=NO build 2>&1 | tail -80

echo "== 4. testes unitários no simulador"
xcodebuild -project GuardFF.xcodeproj -scheme GuardFF \
  -destination 'platform=iOS Simulator,name=iPhone 16' \
  -configuration Debug CODE_SIGNING_ALLOWED=NO test 2>&1 | tail -80

echo "== 5. archive + IPA não assinado"
rm -rf build
xcodebuild -project GuardFF.xcodeproj -scheme GuardFF \
  -configuration Debug -destination 'generic/platform=iOS' \
  -archivePath build/GuardFF.xcarchive \
  CODE_SIGNING_ALLOWED=NO archive 2>&1 | tail -40
mkdir -p build/Payload
cp -R build/GuardFF.xcarchive/Products/Applications/GuardFF.app build/Payload/
( cd build && zip -qry guardff-unsigned.ipa Payload )
echo "ok: ios/build/guardff-unsigned.ipa"
