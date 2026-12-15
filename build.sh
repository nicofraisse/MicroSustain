#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")"
app=build/MicroSustain.app
mkdir -p "$app/Contents/MacOS"
cp Info.plist "$app/Contents/"
swiftc -O -module-cache-path build/modules Mapper.swift Bridge.swift App.swift -o "$app/Contents/MacOS/MicroSustain"
codesign --force --sign - "$app"
codesign --verify --strict "$app"
