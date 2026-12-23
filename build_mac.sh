#!/bin/bash
set -eu
cd "$(dirname "$0")"
stage=$(mktemp -d "${TMPDIR:-/tmp}/.przystan.XXXXXX")
app="$stage/Przystan.app"
mkdir -p "$app/Contents/MacOS" "$app/Contents/Resources"
cp -X panel.py panel.html launcher.py "$app/Contents/Resources/"
cat > "$app/Contents/Info.plist" <<'PLIST'
<?xml version="1.0" encoding="UTF-8"?>
<plist version="1.0"><dict>
<key>CFBundleIdentifier</key><string>app.przystan.valheimsync</string>
<key>CFBundleExecutable</key><string>Przystan</string>
<key>CFBundlePackageType</key><string>APPL</string>
<key>CFBundleName</key><string>Przystań</string>
<key>CFBundleDisplayName</key><string>Przystań</string>
<key>CFBundleVersion</key><string>4</string>
<key>NSPrincipalClass</key><string>NSApplication</string>
</dict></plist>
PLIST
swiftc -swift-version 5 -module-cache-path "${TMPDIR:-/tmp}/przystan-swift-cache" Przystan.swift -o "$app/Contents/MacOS/Przystan"
plutil -lint "$app/Contents/Info.plist"
xattr -d com.apple.FinderInfo "$app" 2>/dev/null || true
codesign -f -s - "$app"
codesign --verify --strict "$app"
if [[ -e Przystan.app ]]; then
    mv Przystan.app "$stage/previous"
fi
if ! mv "$app" Przystan.app; then
    if [[ -d "$stage/previous" ]]; then mv "$stage/previous" Przystan.app; fi
    exit 1
fi
if [[ -d "$stage/previous" ]]; then
    mv "$stage/previous" "${TMPDIR:-/tmp}/przystan-backup-$(basename "$stage")"
fi
rmdir "$stage"
