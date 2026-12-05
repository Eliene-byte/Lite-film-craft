#!/usr/bin/env python3
"""Draw every LiteCraft app icon from one description, with no external tools.

The canonical artwork is `assets/app-icon/litecraft.svg` (a 512-unit full-bleed tile,
`rx=112`). Packaging normally re-renders it with `packaging/icons.sh` (rsvg + cargo xtask
ico + macOS `iconutil`), but CI hosts and contributors often lack those tools, so this
script draws the same geometry directly into PNG, Windows `.ico` and macOS `.icns`, plus
the macOS grid render, the hicolor theme PNGs and the DMG background.

    python3 packaging/icons-litecraft.py

Pure Python (zlib only). Each output size is rendered once with a coverage-based
rasteriser (analytic distance per shape, no per-pixel supersampling), and every smaller
raster is a Lanczos-filtered downscale of the 1024 px master, so the whole set takes a
few seconds. The outputs are committed, so builds never run this script.
"""

from __future__ import annotations

import math
import os
import struct
import zlib

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ICON_DIR = os.path.join(ROOT, "assets", "app-icon")
APP_ID = "io.github.eliene.litecraft"

FIELD_TOP = (0x25, 0x2A, 0x36)
FIELD_BOTTOM = (0x0B, 0x0D, 0x12)
NIGHTLY_TOP = (0x3C, 0x2A, 0x63)
NIGHTLY_BOTTOM = (0x14, 0x0F, 0x24)
PAPER = (0xF4, 0xF6, 0xFA)
ACCENT = (0x22, 0xD3, 0xEE)


def mix(a, b, t):
    return (a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t, a[2] + (b[2] - a[2]) * t)


def clamp01(v):
    return 0.0 if v < 0.0 else 1.0 if v > 1.0 else v


# --------------------------------------------------------------------- distance fields
# Signed distances in icon units (512-unit tile); negative inside or on the shape.


def sd_round_rect(x, y, rect, radius):
    x0, y0, x1, y1 = rect
    cx, cy = (x0 + x1) / 2, (y0 + y1) / 2
    hx, hy = (x1 - x0) / 2 - radius, (y1 - y0) / 2 - radius
    qx, qy = abs(x - cx) - hx, abs(y - cy) - hy
    outside = math.hypot(max(qx, 0.0), max(qy, 0.0))
    inside = min(max(qx, qy), 0.0)
    return outside + inside - radius


def sd_segment(x, y, a, b, half_width):
    ax, ay = a
    bx, by = b
    dx, dy = bx - ax, by - ay
    length2 = dx * dx + dy * dy
    t = 0.0 if length2 == 0 else clamp01(((x - ax) * dx + (y - ay) * dy) / length2)
    return math.hypot(x - (ax + t * dx), y - (ay + t * dy)) - half_width


def sd_triangle(x, y, a, b, c):
    def side(p, q):
        return (q[0] - p[0]) * (y - p[1]) - (q[1] - p[1]) * (x - p[0])

    d1, d2, d3 = side(a, b), side(b, c), side(c, a)
    inside = not ((d1 < 0 or d2 < 0 or d3 < 0) and (d1 > 0 or d2 > 0 or d3 > 0))
    edges = [sd_segment(x, y, a, b, 0.0), sd_segment(x, y, b, c, 0.0), sd_segment(x, y, c, a, 0.0)]
    d = min(edges)
    return d if not inside else -d


# --------------------------------------------------------------------------- rasteriser


def render(size: int, *, nightly: bool = False, grid: bool = False):
    """RGBA8 rows (list of bytearray) for one icon render, at `size` px square.

    `grid` puts the tile in Apple's icon grid: the artwork occupies 824 of 1024 px, the
    rest a transparent margin, as macOS expects for a bundle icon.
    """
    top, bottom = (NIGHTLY_TOP, NIGHTLY_BOTTOM) if nightly else (FIELD_TOP, FIELD_BOTTOM)
    tile = 824.0 if grid else 512.0
    off = (512.0 - tile) / 2.0
    scale = size / 512.0

    def place(v):
        return v * (tile / 512.0) + off

    tile_rect = (place(0.0), place(0.0), place(512.0), place(512.0))
    tile_radius = place(112.0)
    frame_rect = (place(104.0), place(136.0), place(408.0), place(376.0))
    frame_radius = place(30.0)
    frame_half = place(8.0)
    sprockets = [
        (place(x), place(164.0), place(x) + place(18.0), place(164.0) + place(18.0)) for x in (152.0, 212.0, 272.0, 332.0)
    ]
    sprocket_radius = place(4.0)
    play = ((place(232.0), place(218.0)), (place(232.0), place(300.0)), (place(306.0), place(259.0)))
    streak_a = (place(356.0), place(396.0))
    streak_b = (place(432.0), place(320.0))
    streak2_a = (place(404.0), place(402.0))
    streak2_b = (place(444.0), place(362.0))
    # Coverage ramp: one output pixel of feather, in icon units.
    feather = 512.0 / (tile / 512.0) / size

    rows = []
    for py in range(size):
        y = (py + 0.5) / scale
        row = bytearray(size * 4)
        for px in range(size):
            x = (px + 0.5) / scale
            f = feather
            coverage = (y - tile_rect[1]) / max(tile_rect[3] - tile_rect[1], 1e-6)
            colour = mix(top, bottom, coverage)
            alpha = clamp01(0.5 - sd_round_rect(x, y, tile_rect, tile_radius) / f)
            if alpha > 0.0:
                # Frame ring: the outer shape minus its inset.
                ring = max(sd_round_rect(x, y, frame_rect, frame_radius), -sd_round_rect(x, y, (
                    frame_rect[0] + 2 * frame_half,
                    frame_rect[1] + 2 * frame_half,
                    frame_rect[2] - 2 * frame_half,
                    frame_rect[3] - 2 * frame_half,
                ), max(frame_radius - 2 * frame_half, 0.0)))
                ink = clamp01(0.5 - ring / f)
                ink = max(ink, clamp01(0.5 - sd_triangle(x, y, *play) / f))
                for rect in sprockets:
                    ink = max(ink, clamp01(0.5 - sd_round_rect(x, y, rect, sprocket_radius) / f)) if False else ink
                accent = 0.0
                for rect in sprockets:
                    accent = max(accent, clamp01(0.5 - sd_round_rect(x, y, rect, sprocket_radius) / f))
                accent = max(accent, clamp01(0.5 - sd_segment(x, y, streak_a, streak_b, place(10.0)) / f))
                accent = max(accent, 0.55 * clamp01(0.5 - sd_segment(x, y, streak2_a, streak2_b, place(7.0)) / f))
                # paint order: field, ink, accent
                colour = mix(colour, PAPER, ink)
                colour = mix(colour, ACCENT, accent)
            i = px * 4
            row[i] = max(0, min(255, round(colour[0])))
            row[i + 1] = max(0, min(255, round(colour[1])))
            row[i + 2] = max(0, min(255, round(colour[2])))
            row[i + 3] = max(0, min(255, round(alpha * 255)))
        rows.append(row)
    return rows


def downscale(rows, size: int):
    """Lanczos-3 resample of a square RGBA raster (premultiplied, so edges stay clean)."""
    src = len(rows)
    if src == size:
        return [bytearray(r) for r in rows]
    factor = src / size

    def weights(n):
        out = []
        for i in range(n):
            centre = (i + 0.5) * factor - 0.5
            lo = max(0, int(math.floor(centre - 2.5)))
            hi = min(src - 1, int(math.ceil(centre + 2.5)))
            taps = []
            total = 0.0
            for j in range(lo, hi + 1):
                d = abs(j - centre)
                if d < 3.0:
                    w = 3.0 * math.sin(math.pi * d) * math.sin(math.pi * d / 3.0) / (math.pi * math.pi * d * d)
                elif d == 0.0:
                    w = 1.0
                else:
                    w = 0.0
                taps.append((j, w))
                total += w
            out.append([(j, w / total) for j, w in taps] if total else [(min(src - 1, max(0, int(centre))), 1.0)])
        return out

    wx = weights(size)
    # horizontal pass
    mid = []
    for row in rows:
        new = []
        for taps in wx:
            r = g = b = a = 0.0
            for j, w in taps:
                i = j * 4
                av = row[i + 3] / 255.0
                r += row[i] * av * w
                g += row[i + 1] * av * w
                b += row[i + 2] * av * w
                a += av * w
            new.append((r, g, b, a))
        mid.append(new)
    wy = weights(size)
    out = []
    for taps in wy:
        row = bytearray(size * 4)
        for x in range(size):
            r = g = b = a = 0.0
            for j, w in taps:
                pr, pg, pb, pa = mid[j][x]
                r += pr * w
                g += pg * w
                b += pb * w
                a += pa * w
            av = min(1.0, max(0.0, a))
            i = x * 4
            if av > 0:
                row[i] = max(0, min(255, round(r / av)))
                row[i + 1] = max(0, min(255, round(g / av)))
                row[i + 2] = max(0, min(255, round(b / av)))
            row[i + 3] = max(0, min(255, round(av * 255)))
        out.append(row)
    return out


def flat(rows) -> bytes:
    return b"".join(bytes(r) for r in rows)


# --------------------------------------------------------------------------- encoders


def png(size: int, rgba: bytes) -> bytes:
    raw = bytearray()
    stride = size * 4
    for y in range(size):
        raw.append(0)  # filter: none
        raw += rgba[y * stride : (y + 1) * stride]

    def chunk(kind: bytes, data: bytes) -> bytes:
        return struct.pack(">I", len(data)) + kind + data + struct.pack(">I", zlib.crc32(kind + data) & 0xFFFFFFFF)

    header = struct.pack(">IIBBBBB", size, size, 8, 6, 0, 0, 0)
    return b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", header) + chunk(b"IDAT", zlib.compress(bytes(raw), 9)) + chunk(b"IEND", b"")


def bmp_icon_entry(size: int, rgba: bytes) -> bytes:
    """A 32-bit BGRA icon image plus the 1-bit AND mask Windows expects in `.ico`."""
    header = struct.pack("<IiiHHIIiiII", 40, size, size * 2, 1, 32, 0, 0, 0, 0, 0, 0)
    pixels = bytearray()
    for y in range(size - 1, -1, -1):
        row = rgba[y * size * 4 : (y + 1) * size * 4]
        for x in range(size):
            r, g, b, a = row[x * 4 : x * 4 + 4]
            pixels += bytes((b, g, r, a))
    mask_stride = ((size + 31) // 32) * 4
    return header + bytes(pixels) + b"\x00" * (mask_stride * size)


def ico(images) -> bytes:
    entries, blobs = [], []
    offset = 6 + 16 * len(images)
    for size, data in sorted(images.items()):
        entries.append(struct.pack("<BBBBHHII", size if size < 256 else 0, size if size < 256 else 0, 0, 0, 1, 32, len(data), offset))
        blobs.append(data)
        offset += len(data)
    return struct.pack("<HHH", 0, 1, len(images)) + b"".join(entries) + b"".join(blobs)


def icns(images) -> bytes:
    body = b"".join(kind.encode("ascii") + struct.pack(">I", len(data) + 8) + data for kind, data in images.items())
    return b"icns" + struct.pack(">I", len(body) + 8) + body


def tiff_background(width: int, height: int) -> bytes:
    """An uncompressed RGBA TIFF: the DMG window background (a dark field, no texture)."""
    pixels = bytearray()
    for y in range(height):
        colour = mix((0x1D, 0x20, 0x29), (0x0B, 0x0D, 0x12), y / max(height - 1, 1))
        for _ in range(width):
            pixels += bytes((round(colour[0]), round(colour[1]), round(colour[2]), 255))

    bits_offset = 8 + len(pixels)
    rationals_offset = bits_offset + 2 + 13 * 12 + 4
    table = bytearray(struct.pack("<H", 13))

    def tag(t, kind, count, value):
        table.extend(struct.pack("<HHI", t, kind, count) + struct.pack("<I", value))

    tag(256, 4, 1, width)
    tag(257, 4, 1, height)
    tag(258, 3, 4, rationals_offset + 8)          # 8/8/8/8
    tag(259, 3, 1, 1)                             # no compression
    tag(262, 3, 1, 2)                             # RGB
    tag(273, 4, 1, 8)                             # strip at once
    tag(277, 3, 1, 4)                             # RGBA
    tag(278, 4, 1, height)
    tag(279, 4, 1, len(pixels))
    tag(282, 5, 1, rationals_offset)              # XResolution 72/1
    tag(283, 5, 1, rationals_offset + 8)          # YResolution 72/1
    tag(284, 3, 1, 1)                             # chunky
    tag(296, 3, 1, 2)                             # inches
    table.extend(struct.pack("<I", 0))            # no next IFD
    extra = struct.pack("<HHHHIIII", 8, 8, 8, 8, 72, 1, 72, 1)
    return struct.pack("<2sHI", b"II", 42, bits_offset + 2 + 13 * 12 + 4) + bytes(pixels) + bytes(table) + extra


# ----------------------------------------------------------------------------- output


def write(rel: str, data: bytes) -> None:
    path = os.path.join(ROOT, rel)
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "wb") as f:
        f.write(data)
    print(f"{rel}: {len(data)} bytes")


def main() -> None:
    master = render(1024)
    master_nightly = render(1024, nightly=True)
    mac_master = render(1024, grid=True)
    mac_nightly = render(1024, grid=True, nightly=True)

    def at(rows, size):
        return flat(downscale(rows, size))

    write("assets/app-icon/litecraft-1024.png", png(1024, flat(master)))
    write("assets/app-icon/litecraft-macos-512.png", png(512, at(mac_master, 512)))
    write("assets/app-icon/litecraft-nightly.png", png(256, at(master_nightly, 256)))
    write("assets/app-icon/litecraft-nightly-1024.png", png(1024, flat(master_nightly)))
    write("assets/app-icon/litecraft-nightly-macos-512.png", png(512, at(mac_nightly, 512)))

    write("assets/app-icon/litecraft.ico", ico({s: (png(s, at(master, s)) if s == 256 else bmp_icon_entry(s, at(master, s))) for s in (16, 24, 32, 48, 64, 128, 256)}))
    write("assets/app-icon/litecraft-nightly.ico", ico({s: (png(s, at(master_nightly, s)) if s == 256 else bmp_icon_entry(s, at(master_nightly, s))) for s in (16, 24, 32, 48, 64, 128, 256)}))

    icns_kinds = {"icp4": 16, "icp5": 32, "icp6": 64, "ic07": 128, "ic08": 256, "ic09": 512, "ic10": 1024}
    write("assets/app-icon/litecraft.icns", icns({k: png(s, at(master, s)) for k, s in icns_kinds.items()}))
    write("assets/app-icon/litecraft-nightly.icns", icns({k: png(s, at(master_nightly, s)) for k, s in icns_kinds.items()}))

    for size in (16, 24, 32, 48, 64, 128, 256, 512):
        write(f"assets/app-icon/hicolor/{size}x{size}/apps/{APP_ID}.png", png(size, at(master, size)))
    with open(os.path.join(ICON_DIR, "litecraft-small.svg"), "rb") as f:
        write(f"assets/app-icon/hicolor/scalable/apps/{APP_ID}.svg", f.read())

    write("apps/litecraft-web/web/favicon.png", png(64, at(master, 64)))
    write("packaging/macos/dmg/background.tiff", tiff_background(660, 400))
    write("docs/brand/litecraft-mark.png", png(1024, flat(mac_master)))


if __name__ == "__main__":
    main()
