#!/bin/bash
set -e
cd "$(dirname "$0")"

APP="Beijing Clock"
swiftc -O -o BeijingClock BeijingClock.swift -target arm64-apple-macos13 -framework AppKit 2>&1

rm -rf "$APP.app"
mkdir -p "$APP.app/Contents/MacOS"
mv BeijingClock "$APP.app/Contents/MacOS/"
cp Info.plist "$APP.app/Contents/"

echo "✅ $APP.app built"
echo "   open '$APP.app'"
