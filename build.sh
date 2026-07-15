#!/bin/bash
set -euo pipefail

ROOT="$(cd "$(dirname "$0")" && pwd)"
BUILD_DIR="$ROOT/.build"
APP="$BUILD_DIR/Beijing Clock.app"
BINARY="$BUILD_DIR/BeijingClock"

rm -rf "$APP"
mkdir -p "$APP/Contents/MacOS" "$APP/Contents/Resources"

swiftc -O \
  -o "$BINARY" \
  "$ROOT/BeijingClock.swift" \
  -target arm64-apple-macos13 \
  -framework AppKit

mv "$BINARY" "$APP/Contents/MacOS/"
cp "$ROOT/Info.plist" "$APP/Contents/"
cp "$ROOT/assets/BeijingClock.icns" "$APP/Contents/Resources/"

echo "✅ $APP built"
echo "   open '$APP'"
