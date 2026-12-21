#!/bin/bash
# Copyright (C) 2026 Local LLM Agent contributors
# SPDX-License-Identifier: GPL-3.0-or-later
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
IOS_DIR="$ROOT/ios"
PROJECT="$IOS_DIR/LocalLLMAgentMobile.xcodeproj"
SCHEME="LocalLLMAgentMobile"
DERIVED_DATA="$ROOT/build/ios"
DIST_APP="$ROOT/dist/Local LLM Agent iOS.app"

if [[ ! -d "$PROJECT" ]]; then
    if ! command -v xcodegen >/dev/null 2>&1; then
        echo "Missing $PROJECT and xcodegen is not installed." >&2
        echo "Install XcodeGen or restore the generated Xcode project." >&2
        exit 1
    fi
    (cd "$IOS_DIR" && xcodegen generate --spec project.yml)
fi

xcodebuild \
    -project "$PROJECT" \
    -scheme "$SCHEME" \
    -destination 'generic/platform=iOS Simulator' \
    -derivedDataPath "$DERIVED_DATA" \
    CODE_SIGNING_ALLOWED=NO \
    build

BUILT_APP="$DERIVED_DATA/Build/Products/Debug-iphonesimulator/Local LLM Agent.app"
test -d "$BUILT_APP"
test -x "$BUILT_APP/Local LLM Agent"
mkdir -p "$ROOT/dist"
rm -rf "$DIST_APP"
ditto "$BUILT_APP" "$DIST_APP"

echo "Built $DIST_APP"
