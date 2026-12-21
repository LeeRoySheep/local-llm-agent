#!/usr/bin/env python3
# Copyright (C) 2026 Local LLM Agent contributors
# SPDX-License-Identifier: GPL-3.0-or-later
"""Generate an opaque iOS app-store icon from the shared Local LLM Agent artwork."""

import sys
from pathlib import Path

from generate_icon import SIZE, render, write_png

BACKGROUND = (8, 20, 44)


def opaque_rows(rows):
    output = []
    for row in rows:
        converted = bytearray(row)
        for offset in range(0, len(converted), 4):
            alpha = converted[offset + 3] / 255
            converted[offset] = round(converted[offset] * alpha + BACKGROUND[0] * (1 - alpha))
            converted[offset + 1] = round(converted[offset + 1] * alpha + BACKGROUND[1] * (1 - alpha))
            converted[offset + 2] = round(converted[offset + 2] * alpha + BACKGROUND[2] * (1 - alpha))
            converted[offset + 3] = 255
        output.append(converted)
    return output


def main():
    output = Path(sys.argv[1]) if len(sys.argv) > 1 else Path("ios/LocalLLMAgentMobile/Assets.xcassets/AppIcon.appiconset/AppIcon.png")
    output.parent.mkdir(parents=True, exist_ok=True)
    write_png(output, SIZE, SIZE, opaque_rows(render(SIZE)))
    print(output)


if __name__ == "__main__":
    main()
