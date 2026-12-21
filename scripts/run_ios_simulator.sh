#!/bin/bash
# Copyright (C) 2026 Local LLM Agent contributors
# SPDX-License-Identifier: GPL-3.0-or-later
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
DEVICE_NAME="${IOS_SIMULATOR:-iPad Pro 11-inch (M5)}"
BUNDLE_ID="dev.localllmagent.mobile"

"$ROOT/scripts/build_ios_app.sh"
APP="$ROOT/build/ios/Build/Products/Debug-iphonesimulator/Local LLM Agent.app"

if ! xcrun simctl list devices available | grep -Fq "$DEVICE_NAME"; then
    echo "Simulator '$DEVICE_NAME' is not available." >&2
    echo "Set IOS_SIMULATOR to one of:" >&2
    xcrun simctl list devices available | sed -n '/== Devices ==/,$p' | grep -E 'iPhone|iPad' | sed 's/^/  /' >&2
    exit 1
fi

xcrun simctl boot "$DEVICE_NAME" 2>/dev/null || true
open -a Simulator 2>/dev/null || true
xcrun simctl install "$DEVICE_NAME" "$APP"
xcrun simctl launch "$DEVICE_NAME" "$BUNDLE_ID"
echo "Launched Local LLM Agent in '$DEVICE_NAME'"
