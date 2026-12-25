#!/bin/bash
# Copyright (C) 2026 Local LLM Agent contributors
# SPDX-License-Identifier: GPL-3.0-or-later
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
VERSION="$(tr -d '[:space:]' < "$ROOT_DIR/VERSION")"
APP_DIR="$ROOT_DIR/dist/Local LLM Agent iOS.app"
ZIP_PATH="$ROOT_DIR/dist/LocalLLMAgent-iOS-Simulator-$VERSION.zip"

"$ROOT_DIR/scripts/build_ios_app.sh"

test -x "$APP_DIR/Local LLM Agent"
rm -f "$ZIP_PATH"
ditto -c -k --norsrc --keepParent "$APP_DIR" "$ZIP_PATH"
(
  cd "$ROOT_DIR/dist"
  shasum -a 256 "$(basename "$ZIP_PATH")" > "$(basename "$ZIP_PATH").sha256"
)

echo "Built $ZIP_PATH"
cat "$ZIP_PATH.sha256"
