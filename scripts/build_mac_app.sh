#!/bin/bash
# Copyright (C) 2026 Local LLM Agent contributors
# SPDX-License-Identifier: GPL-3.0-or-later
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
VERSION="$(tr -d '[:space:]' < "$ROOT_DIR/VERSION")"
APP_DIR="$ROOT_DIR/dist/Local LLM Agent.app"
CONTENTS_DIR="$APP_DIR/Contents"
MACOS_DIR="$CONTENTS_DIR/MacOS"
RESOURCES_DIR="$CONTENTS_DIR/Resources"
APP_RESOURCES="$RESOURCES_DIR/app"

mkdir -p "$MACOS_DIR" "$APP_RESOURCES/static"

install -m 0644 "$ROOT_DIR/app.py" "$APP_RESOURCES/app.py"
for file in index.html app.js style.css favicon.svg; do
  install -m 0644 "$ROOT_DIR/static/$file" "$APP_RESOURCES/static/$file"
done
for file in README.md LICENSE CHANGELOG.md CONTRIBUTING.md SECURITY.md VERSION .env.example; do
  install -m 0644 "$ROOT_DIR/$file" "$APP_RESOURCES/$file"
done

# Secrets, credentials, and runtime state must never be bundled into the distributable app.
rm -f "$APP_RESOURCES/.env" "$APP_RESOURCES/.agent_state.json" "$APP_RESOURCES/.agent_auth.json" "$APP_RESOURCES/.agent_workflow.jsonl"

if command -v iconutil >/dev/null 2>&1 && command -v sips >/dev/null 2>&1; then
  ICON_MASTER="$ROOT_DIR/build/icon-1024.png"
  ICONSET_DIR="$ROOT_DIR/build/Local LLM Agent.iconset"
  mkdir -p "$ICONSET_DIR"
  python3 "$ROOT_DIR/scripts/generate_icon.py" "$ICON_MASTER" >/dev/null
  while read -r filename size; do
    if [ "$size" = "1024" ]; then
      cp "$ICON_MASTER" "$ICONSET_DIR/$filename"
    else
      sips -z "$size" "$size" "$ICON_MASTER" --out "$ICONSET_DIR/$filename" >/dev/null
    fi
  done <<'ICON_SIZES'
icon_16x16.png 16
icon_16x16@2x.png 32
icon_32x32.png 32
icon_32x32@2x.png 64
icon_128x128.png 128
icon_128x128@2x.png 256
icon_256x256.png 256
icon_256x256@2x.png 512
icon_512x512.png 512
icon_512x512@2x.png 1024
ICON_SIZES
  iconutil -c icns "$ICONSET_DIR" -o "$RESOURCES_DIR/AppIcon.icns"
else
  echo "warning: iconutil or sips not found; building without a custom icon" >&2
fi

cat > "$CONTENTS_DIR/Info.plist" <<PLIST
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "https://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0">
<dict>
  <key>CFBundleName</key>
  <string>Local LLM Agent</string>
  <key>CFBundleDisplayName</key>
  <string>Local LLM Agent</string>
  <key>CFBundleIdentifier</key>
  <string>org.opensource.local-llm-agent</string>
  <key>CFBundleVersion</key>
  <string>$VERSION</string>
  <key>CFBundleShortVersionString</key>
  <string>$VERSION</string>
  <key>CFBundlePackageType</key>
  <string>APPL</string>
  <key>CFBundleExecutable</key>
  <string>local-llm-agent</string>
  <key>CFBundleIconFile</key>
  <string>AppIcon</string>
  <key>LSMinimumSystemVersion</key>
  <string>12.0</string>
  <key>NSHighResolutionCapable</key>
  <true/>
  <key>NSAppTransportSecurity</key>
  <dict>
    <key>NSAllowsLocalNetworking</key>
    <true/>
  </dict>
</dict>
</plist>
PLIST

if ! command -v swiftc >/dev/null 2>&1; then
  echo "error: swiftc is required to build the native macOS window app" >&2
  echo "Install Xcode or the Xcode Command Line Tools, then run this script again." >&2
  exit 1
fi
swiftc -O -o "$MACOS_DIR/local-llm-agent" "$ROOT_DIR/macos/main.swift"
chmod +x "$MACOS_DIR/local-llm-agent"

cat > "$APP_RESOURCES/run-server.command" <<'SERVER_LAUNCHER'
#!/bin/bash
set -u
cd "$(dirname "${BASH_SOURCE[0]}")"

CONFIG_DIR="$HOME/Library/Application Support/LocalLLMAgent"
mkdir -p "$CONFIG_DIR"
if [ ! -f "$CONFIG_DIR/.env" ]; then
  cp .env.example "$CONFIG_DIR/.env"
fi
export AGENT_ENV_FILE="$CONFIG_DIR/.env"
export AGENT_STATE_DIR="$CONFIG_DIR"

PORT="${AGENT_PORT:-}"
if [ -z "$PORT" ]; then
  PORT="$(awk -F= '$1 == "AGENT_PORT" { print $2; exit }' "$CONFIG_DIR/.env" 2>/dev/null)"
fi
PORT="${PORT:-8765}"

if [ -z "${LOCAL_LLM_AGENT_NO_BROWSER:-}" ]; then
  (
    for _ in $(seq 1 30); do
      if curl -sS --max-time 1 "http://127.0.0.1:$PORT/" >/dev/null 2>&1; then
        open -g "http://127.0.0.1:$PORT"
        exit 0
      fi
      sleep 0.5
    done
    open -g "http://127.0.0.1:$PORT" 2>/dev/null || true
  ) &
fi

echo "Local LLM Agent"
echo "==============="
echo
echo "Config file: $CONFIG_DIR/.env"
echo "Web UI:      http://127.0.0.1:$PORT"
echo
echo "Paste your LM Studio token into the config file if you have not already."
echo "Keep this window open while using the agent. Press Ctrl+C to stop the server."
echo

exec /usr/bin/env python3 app.py
SERVER_LAUNCHER
chmod +x "$APP_RESOURCES/run-server.command"

echo "Built $APP_DIR"
echo "No private .env, .agent_state.json, .agent_auth.json, or .agent_workflow.jsonl files were bundled."
