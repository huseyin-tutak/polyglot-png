"""Zero-dependency procedural PNG cover generator using pure Python stdlib (struct + zlib)."""

from __future__ import annotations

import hashlib
import math
import struct
import zlib

from .png_chunks import PngChunk, build_png


def _hsv_to_rgb(h: float, s: float, v: float) -> tuple[int, int, int]:
    """Convert HSV (0..1 floats) to 8-bit RGB tuple."""
    i = int(h * 6.0)
    f = (h * 6.0) - i
    p = v * (1.0 - s)
    q = v * (1.0 - f * s)
    t = v * (1.0 - (1.0 - f) * s)
    i %= 6
    if i == 0:
        r, g, b = v, t, p
    elif i == 1:
        r, g, b = q, v, p
    elif i == 2:
        r, g, b = p, v, t
    elif i == 3:
        r, g, b = p, q, v
    elif i == 4:
        r, g, b = t, p, v
    else:
        r, g, b = v, p, q
    return int(r * 255), int(g * 255), int(b * 255)


def parse_dimensions(spec: str) -> tuple[int, int]:
    """Parse a 'WxH' dimension string (e.g. '512x320') with safe bounds."""
    parts = spec.lower().split("x")
    if len(parts) != 2:
        raise ValueError(f"Invalid cover size {spec!r}; expected format WxH (e.g. 512x320).")
    try:
        width = int(parts[0])
        height = int(parts[1])
    except ValueError as exc:
        raise ValueError(f"Invalid cover size {spec!r}; width and height must be integers.") from exc
    if not (64 <= width <= 2048 and 64 <= height <= 2048):
        raise ValueError("Cover dimensions must be between 64x64 and 2048x2048.")
    return width, height


def generate_auto_cover(
    seed_data: bytes,
    *,
    width: int = 512,
    height: int = 320,
) -> bytes:
    """Generate a deterministic, valid 8-bit RGB PNG cover purely with Python stdlib.

    Uses SHA-256 of `seed_data` to synthesize a unique dark-mode gradient mesh,
    subtle architectural grid, bordered frame, and a symmetric 7x5 geometric identicon.
    """
    if not (64 <= width <= 2048 and 64 <= height <= 2048):
        raise ValueError("Cover dimensions must be between 64x64 and 2048x2048.")

    digest = hashlib.sha256(seed_data).digest()
    hue1 = digest[0] / 255.0
    hue2 = (hue1 + 0.28 + (digest[1] / 255.0) * 0.24) % 1.0
    c1 = _hsv_to_rgb(hue1, 0.78, 0.95)
    c2 = _hsv_to_rgb(hue2, 0.72, 0.92)

    # Build symmetric 7x5 identicon bit-grid from digest bytes
    grid_cols, grid_rows = 7, 5
    half_cols = (grid_cols + 1) // 2
    identicon: list[list[bool]] = [[False] * grid_cols for _ in range(grid_rows)]
    bit_idx = 16
    for gy in range(grid_rows):
        for gx in range(half_cols):
            byte_val = digest[(bit_idx // 8) % len(digest)]
            on = bool((byte_val >> (bit_idx % 8)) & 1)
            identicon[gy][gx] = on
            identicon[gy][grid_cols - 1 - gx] = on
            bit_idx += 1

    # Layout metrics for centered identicon & frame
    cell = max(8, min(width // 14, height // 9))
    emblem_w = cell * grid_cols
    emblem_h = cell * grid_rows
    ex0 = (width - emblem_w) // 2
    ey0 = (height - emblem_h) // 2
    pad = max(12, min(width, height) // 14)

    # Precompute radial falloff components along X and Y for speed
    g1x = width * 0.24
    g1y = height * 0.26
    g1rx2 = (width * 0.55) ** 2
    g1ry2 = (height * 0.65) ** 2

    g2x = width * 0.78
    g2y = height * 0.76
    g2rx2 = (width * 0.55) ** 2
    g2ry2 = (height * 0.65) ** 2

    dx1_sq = [((x - g1x) ** 2) / g1rx2 for x in range(width)]
    dx2_sq = [((x - g2x) ** 2) / g2rx2 for x in range(width)]

    grid_step = max(20, min(width, height) // 10)
    raw_scanlines = bytearray()

    for y in range(height):
        raw_scanlines.append(0)  # PNG filter type 0 (None)
        row = bytearray(width * 3)
        dy1 = ((y - g1y) ** 2) / g1ry2
        dy2 = ((y - g2y) ** 2) / g2ry2
        on_grid_y = (y % grid_step) == 0
        in_frame_y = pad <= y < height - pad
        on_border_y = (y == pad or y == height - pad - 1) and in_frame_y
        in_emblem_y = ey0 <= y < ey0 + emblem_h
        gy = (y - ey0) // cell if in_emblem_y else -1
        in_cell_margin_y = in_emblem_y and (2 <= (y - ey0) % cell < cell - 2)

        pos = 0
        for x in range(width):
            w1 = 1.0 - (dx1_sq[x] + dy1)
            w1 = w1 * w1 if w1 > 0.0 else 0.0
            w2 = 1.0 - (dx2_sq[x] + dy2)
            w2 = w2 * w2 if w2 > 0.0 else 0.0

            r = 8 + int(c1[0] * 0.42 * w1 + c2[0] * 0.36 * w2)
            g = 12 + int(c1[1] * 0.42 * w1 + c2[1] * 0.36 * w2)
            b = 22 + int(c1[2] * 0.42 * w1 + c2[2] * 0.36 * w2)

            if on_grid_y or (x % grid_step) == 0:
                r += 10
                g += 14
                b += 22

            in_frame_x = pad <= x < width - pad
            if in_frame_y and in_frame_x:
                on_border = on_border_y or x == pad or x == width - pad - 1
                if on_border:
                    r = (r + c1[0]) // 2
                    g = (g + c1[1]) // 2
                    b = (b + c1[2]) // 2
                else:
                    # Slight dark glass interior tint
                    r = (r * 3 + 12) // 4
                    g = (g * 3 + 18) // 4
                    b = (b * 3 + 32) // 4

            if in_cell_margin_y and ex0 <= x < ex0 + emblem_w:
                lx = x - ex0
                if 2 <= (lx % cell) < cell - 2:
                    gx = lx // cell
                    if identicon[gy][gx]:
                        mix = (gx / max(grid_cols - 1, 1) + gy / max(grid_rows - 1, 1)) * 0.5
                        # Blend accent color 1 -> accent color 2 across the emblem
                        t = 0.5 - 0.5 * math.cos(mix * math.pi)
                        r = int(c1[0] * (1.0 - t) + c2[0] * t)
                        g = int(c1[1] * (1.0 - t) + c2[1] * t)
                        b = int(c1[2] * (1.0 - t) + c2[2] * t)

            row[pos] = 255 if r > 255 else r
            row[pos + 1] = 255 if g > 255 else g
            row[pos + 2] = 255 if b > 255 else b
            pos += 3

        raw_scanlines.extend(row)

    ihdr_data = struct.pack(">IIBBBBB", width, height, 8, 2, 0, 0, 0)
    idat_data = zlib.compress(bytes(raw_scanlines), level=6)
    chunks = [
        PngChunk.create(b"IHDR", ihdr_data),
        PngChunk.create(b"IDAT", idat_data),
        PngChunk.create(b"IEND", b""),
    ]
    return build_png(chunks)
