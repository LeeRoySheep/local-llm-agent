#!/usr/bin/env python3
# Copyright (C) 2026 Local LLM Agent contributors
# SPDX-License-Identifier: GPL-3.0-or-later
"""Generate the Local LLM Agent master icon using only the Python standard library."""

import math
import struct
import sys
import zlib
from pathlib import Path

SIZE = 1024


def clamp(value, low=0.0, high=1.0):
    return max(low, min(high, value))


def in_rounded_rect(x, y, left, top, right, bottom, radius):
    center_x = (left + right) / 2
    center_y = (top + bottom) / 2
    half_w = (right - left) / 2
    half_h = (bottom - top) / 2
    qx = abs(x - center_x) - (half_w - radius)
    qy = abs(y - center_y) - (half_h - radius)
    outside = math.hypot(max(qx, 0), max(qy, 0))
    inside = min(max(qx, qy), 0)
    return outside + inside - radius <= 0


def sign(px, py, ax, ay, bx, by):
    return (px - bx) * (ay - by) - (ax - bx) * (py - by)


def in_triangle(x, y, p1, p2, p3):
    d1 = sign(x, y, p1[0], p1[1], p2[0], p2[1])
    d2 = sign(x, y, p2[0], p2[1], p3[0], p3[1])
    d3 = sign(x, y, p3[0], p3[1], p1[0], p1[1])
    has_negative = d1 < 0 or d2 < 0 or d3 < 0
    has_positive = d1 > 0 or d2 > 0 or d3 > 0
    return not (has_negative and has_positive)


def in_circle(x, y, cx, cy, radius):
    return (x - cx) ** 2 + (y - cy) ** 2 <= radius**2


def blend_over(dst, src):
    sr, sg, sb, sa = src
    dr, dg, db, da = dst
    out_a = sa + da * (1 - sa)
    if out_a <= 0:
        return (0, 0, 0, 0)
    out_r = (sr * sa + dr * da * (1 - sa)) / out_a
    out_g = (sg * sa + dg * da * (1 - sa)) / out_a
    out_b = (sb * sa + db * da * (1 - sa)) / out_a
    return (out_r, out_g, out_b, out_a)


def png_chunk(kind, data):
    return struct.pack("!I", len(data)) + kind + data + struct.pack("!I", zlib.crc32(kind + data) & 0xFFFFFFFF)


def write_png(path, width, height, rows):
    raw = b"".join(b"\x00" + bytes(row) for row in rows)
    payload = struct.pack("!IIBBBBB", width, height, 8, 6, 0, 0, 0)
    data = b"\x89PNG\r\n\x1a\n"
    data += png_chunk(b"IHDR", payload)
    data += png_chunk(b"IDAT", zlib.compress(raw, 9))
    data += png_chunk(b"IEND", b"")
    path.write_bytes(data)


def render(size=SIZE):
    rows = []
    for py in range(size):
        row = bytearray()
        y = (py + 0.5) / size
        for px in range(size):
            x = (px + 0.5) / size

            color = (0, 0, 0, 0)
            if in_rounded_rect(x, y, 0.025, 0.025, 0.975, 0.975, 0.22):
                gradient = clamp((x + y) / 2)
                base = (
                    0.025 + 0.02 * gradient,
                    0.055 + 0.06 * gradient,
                    0.12 + 0.20 * gradient,
                    1.0,
                )
                highlight = 0.08 * clamp(1 - y)
                color = (base[0] + highlight, base[1] + highlight, base[2] + highlight, 1)

            shadow_shape = in_rounded_rect(x, y + 0.018, 0.22, 0.25, 0.78, 0.66, 0.095) or in_triangle(
                x, y + 0.018, (0.40, 0.62), (0.56, 0.62), (0.45, 0.78)
            )
            if shadow_shape:
                color = blend_over(color, (0.0, 0.0, 0.0, 0.32))

            bubble_shape = in_rounded_rect(x, y, 0.22, 0.25, 0.78, 0.66, 0.095) or in_triangle(
                x, y, (0.40, 0.62), (0.56, 0.62), (0.45, 0.78)
            )
            if bubble_shape:
                bubble_gradient = clamp((x + y) / 2)
                bubble = (
                    0.18 + 0.10 * bubble_gradient,
                    0.58 + 0.16 * bubble_gradient,
                    0.92 + 0.05 * bubble_gradient,
                    0.98,
                )
                color = blend_over(color, bubble)

            for cx, cy, radius, dot_color in [
                (0.36, 0.455, 0.052, (0.03, 0.12, 0.28, 0.95)),
                (0.50, 0.455, 0.052, (0.03, 0.12, 0.28, 0.95)),
                (0.64, 0.455, 0.052, (0.03, 0.12, 0.28, 0.95)),
                (0.73, 0.25, 0.035, (0.72, 0.95, 1.0, 0.88)),
            ]:
                if in_circle(x, y, cx, cy, radius):
                    color = blend_over(color, dot_color)

            row.extend(int(clamp(channel) * 255 + 0.5) for channel in color)
        rows.append(row)
    return rows


def main():
    output = Path(sys.argv[1]) if len(sys.argv) > 1 else Path("icon-1024.png")
    output.parent.mkdir(parents=True, exist_ok=True)
    write_png(output, SIZE, SIZE, render(SIZE))
    print(output)


if __name__ == "__main__":
    main()
