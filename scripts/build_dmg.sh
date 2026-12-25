#!/bin/bash
# Copyright (C) 2026 Local LLM Agent contributors
# SPDX-License-Identifier: GPL-3.0-or-later
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
VERSION="$(tr -d '[:space:]' < "$ROOT_DIR/VERSION")"
APP_DIR="$ROOT_DIR/dist/Local LLM Agent.app"
DMG_PATH="$ROOT_DIR/dist/LocalLLMAgent-$VERSION.dmg"

"$ROOT_DIR/scripts/build_mac_app.sh"

if ! command -v diskutil >/dev/null 2>&1; then
  echo "diskutil is required to build a DMG on macOS" >&2
  exit 1
fi

STAGING_DIR="$(mktemp -d /tmp/local-llm-agent-dmg.XXXXXX)"
trap 'rm -rf "$STAGING_DIR"' EXIT

cp -R "$APP_DIR" "$STAGING_DIR/Local LLM Agent.app"
cp "$ROOT_DIR/README.md" "$STAGING_DIR/README.md"
cp "$ROOT_DIR/LICENSE" "$STAGING_DIR/LICENSE"
ln -s /Applications "$STAGING_DIR/Applications"

rm -f "$DMG_PATH"
if ! DISKUTIL_OUTPUT="$(diskutil image create from \
  --format UDZO \
  --volumeName "Local LLM Agent" \
  "$STAGING_DIR" \
  "$DMG_PATH" 2>&1)"; then
  echo "$DISKUTIL_OUTPUT" >&2
  exit 1
fi

echo "Built $DMG_PATH"
(
  cd "$ROOT_DIR/dist"
  shasum -a 256 "$(basename "$DMG_PATH")" > "$(basename "$DMG_PATH").sha256"
)
cat "$DMG_PATH.sha256"
