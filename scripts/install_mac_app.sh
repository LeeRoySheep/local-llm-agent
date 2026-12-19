#!/bin/bash
# Copyright (C) 2026 Local LLM Agent contributors
# SPDX-License-Identifier: GPL-3.0-or-later
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
MODE="user"
REPLACE=0

usage() {
  echo "Usage: $0 [--user|--system] [--replace]" >&2
  echo "  --user     install into ~/Applications (default)" >&2
  echo "  --system   install into /Applications" >&2
  echo "  --replace  replace an existing installed app" >&2
}

for arg in "$@"; do
  case "$arg" in
    --user) MODE="user" ;;
    --system) MODE="system" ;;
    --replace) REPLACE=1 ;;
    -h|--help) usage; exit 0 ;;
    *) usage; exit 2 ;;
  esac
done

if [ "$MODE" = "system" ]; then
  TARGET_DIR="/Applications"
else
  TARGET_DIR="$HOME/Applications"
fi
TARGET_APP="$TARGET_DIR/Local LLM Agent.app"

"$ROOT_DIR/scripts/build_mac_app.sh"
mkdir -p "$TARGET_DIR"

if [ -e "$TARGET_APP" ]; then
  if [ "$REPLACE" != 1 ]; then
    echo "Already installed at $TARGET_APP" >&2
    echo "Run again with --replace to update the installed copy." >&2
    exit 1
  fi
  rm -rf "$TARGET_APP"
fi

ditto "$ROOT_DIR/dist/Local LLM Agent.app" "$TARGET_APP"

LSREGISTER="/System/Library/Frameworks/CoreServices.framework/Frameworks/LaunchServices.framework/Support/lsregister"
if [ -x "$LSREGISTER" ]; then
  "$LSREGISTER" -f "$TARGET_APP" || true
fi

echo "Installed $TARGET_APP"
echo "It should now appear in Launchpad and Spotlight as: Local LLM Agent"
