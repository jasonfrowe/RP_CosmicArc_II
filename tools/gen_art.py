#!/usr/bin/env python3
"""Generate 4bpp indexed PNG sprites, tiles, and src/gen/assets.h for Cosmic Arc II (RP6502).

Standard library only (no Pillow needed): writes clean non-interlaced 8-bit
indexed PNGs (values 0..15) compatible with tools/png2bin.py.
"""

import math
import struct
import zlib
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
IMG = ROOT / "images"
GEN = ROOT / "src" / "gen"


def _ramp(stops, n):
    """n colours along (place 0 to 1, colour) stops"""
    out = []
    for i in range(n):
        t = i / (n - 1)
        for (t0, c0), (t1, c1) in zip(stops, stops[1:]):
            if t <= t1:
                k = (t - t0) / (t1 - t0)
                out.append(tuple(round(a + (b - a) * k) for a, b in zip(c0, c1)))
                break
    return out


def rgb555_a(r, g, b, opaque=True):
    """RP6502 16-bit color: BBBBB GGGGG A RRRRR."""
    c = (((b >> 3) & 31) << 11) | (((g >> 3) & 31) << 6) | ((r >> 3) & 31)
    if opaque:
        c |= (1 << 5)
    return c


def write_indexed_png(path, rows, palette_rgb):
    h = len(rows)
    w = len(rows[0])
    pal = list(palette_rgb) + [(0, 0, 0)] * (16 - len(palette_rgb))
    plte = b"".join(bytes(c) for c in pal)

    raw = bytearray()
    for r in rows:
        raw.append(0)
        raw.extend(r)

    def chunk(tag, data):
        crc = zlib.crc32(tag + data) & 0xFFFFFFFF
        return struct.pack(">I", len(data)) + tag + data + struct.pack(">I", crc)

    ihdr = struct.pack(">IIBBBBB", w, h, 8, 3, 0, 0, 0)
    png = (
        b"\x89PNG\r\n\x1a\n"
        + chunk(b"IHDR", ihdr)
        + chunk(b"PLTE", plte)
        + chunk(b"IDAT", zlib.compress(bytes(raw), 9))
        + chunk(b"IEND", b"")
    )
    path.write_bytes(png)


HEX_MAP = {c: i for i, c in enumerate(".123456789ABCDEF")}


def parse_frame(text, w, h):
    lines = [ln.strip() for ln in text.strip().splitlines() if ln.strip()]
    assert len(lines) == h, f"Expected {h} rows, got {len(lines)}"
    out = []
    for y, ln in enumerate(lines):
        assert len(ln) == w, f"Row {y}: expected width {w}, got {len(ln)}: {ln!r}"
        out.append([HEX_MAP[ch] for ch in ln])
    return out


def hstack_frames(frames):
    h = len(frames[0])
    out = [[] for _ in range(h)]
    for f in frames:
        for y in range(h):
            out[y].extend(f[y])
    return out


# ---------------------------------------------------------------------------
# Palettes (16 entries each; index 0 is transparent)
# ---------------------------------------------------------------------------

PALETTES = {
    "PAL_HUD": [
        (0, 0, 0),       # 0 transparent
        (12, 18, 36),    # 1 C_PANEL (deep cockpit navy)
        (248, 250, 255), # 2 C_WHITE
        (255, 212, 56),  # 3 C_GOLD
        (64, 224, 255),  # 4 C_CYAN
        (64, 236, 108),  # 5 C_GREEN
        (255, 68, 72),   # 6 C_RED
        (255, 148, 44),  # 7 C_ORANGE
        (216, 104, 255), # 8 C_MAGENTA
        (172, 186, 212), # 9 C_GREY (brushed steel)
        (88, 106, 144),  # 10 C_DIM (dark steel)
        (24, 38, 72),    # 11 C_FRAME (recessed glass well)
        (36, 148, 160),  # 12 C_TEAL (dark cyan trim)
        (44, 112, 200),  # 13 C_BLUE (bevel mid)
        (32, 128, 64),   # 14 C_DARKGREEN (bar shadow)
        (168, 36, 44),   # 15 C_DARKRED (bar shadow)
    ],
    "PAL_ARK": [
        (0, 0, 0),
        (48, 58, 86),
        (92, 108, 148),
        (148, 168, 212),
        (220, 232, 255),
        (24, 32, 54),
        (255, 210, 64),
        (255, 244, 168),
        (48, 224, 255),
        (255, 72, 88),
        (80, 248, 128),
        (255, 160, 40),
        (120, 48, 64),
        (32, 112, 148),
        (180, 120, 32),
        (255, 255, 255),
    ],
    "PAL_ROCK": [
        (0, 0, 0),       # 0 transparent
        (96, 66, 48),    # 1 shadow rock (brighter, clearly visible on black)
        (152, 110, 76),  # 2 mid-dark crag
        (204, 162, 118), # 3 bright tan facet
        (248, 224, 184), # 4 sunlit cream ridge
        (52, 34, 26),    # 5 deep crater / outline
        (255, 255, 255), # 6 boom core white
        (255, 240, 112), # 7 boom yellow
        (255, 148, 36),  # 8 boom orange
        (220, 56, 32),   # 9 boom red
        (128, 40, 32),   # A boom dark red
        (108, 100, 116), # B smoke grey
        (172, 168, 184), # C mineral glint / smoke
        (112, 232, 255), # D laser cyan
        (255, 255, 255), # E laser core
        (255, 224, 80),  # F aim gold
    ],
    "PAL_SAUCER": [
        (0, 0, 0),
        (62, 80, 112),   # 1-4 its plates, as the Ark's
        (112, 134, 168),
        (168, 188, 216),
        (236, 244, 255),
        (255, 216, 64),
        (255, 72, 96),
        (80, 248, 128),
        (64, 224, 255),
        (168, 112, 255),
        (255, 255, 255),
        (255, 160, 48),
        (30, 38, 58),
        (192, 64, 224),
        (64, 140, 255),
        (255, 244, 160),
    ],
    "PAL_PIRATE": [
        (0, 0, 0),       # 0 transparent
        (88, 16, 32),    # 1 dark crimson armor
        (176, 32, 52),   # 2 mid crimson
        (248, 76, 88),   # 3 bright crimson highlight
        (255, 176, 136), # 4 hot edge
        (40, 46, 64),    # 5 obsidian steel
        (88, 98, 126),   # 6 mid steel
        (156, 168, 198), # 7 bright steel
        (255, 224, 64),  # 8 thruster yellow
        (255, 112, 24),  # 9 thruster orange
        (36, 196, 96),   # A pod green
        (132, 255, 172), # B pod bright
        (20, 88, 52),    # C pod dark
        (255, 255, 255), # D white core
        (216, 64, 255),  # E plasma violet
        (64, 232, 255),  # F glowing alien core cyan
    ],
    "PAL_CREATURES": [
        (0, 0, 0),
        (40, 180, 80),
        (128, 248, 144),
        (232, 160, 40),
        (255, 224, 112),
        (232, 72, 112),
        (255, 152, 176),
        (144, 80, 232),
        (208, 152, 255),
        (48, 192, 232),
        (152, 240, 255),
        (240, 96, 208),
        (140, 92, 48),
        (216, 164, 72),
        (255, 255, 255),
        (24, 24, 40),
    ],
}

WORLDS = [
    ("VERDA", (10, 22, 40), (24, 64, 52), (56, 176, 84), (96, 68, 44), (58, 40, 28), (112, 128, 148), (176, 192, 216)),
    ("RUBRA", (28, 12, 18), (76, 32, 32), (192, 76, 52), (120, 44, 34), (68, 24, 22), (128, 112, 116), (192, 168, 172)),
    ("GLACI", (12, 24, 48), (48, 88, 136), (168, 224, 255), (84, 136, 188), (44, 76, 120), (136, 168, 196), (216, 240, 255)),
    ("UMBRA", (16, 10, 34), (52, 32, 88), (136, 84, 204), (76, 44, 116), (40, 22, 68), (112, 104, 144), (176, 168, 216)),
    ("ARENA", (28, 20, 14), (96, 68, 36), (224, 176, 84), (156, 104, 48), (92, 56, 28), (136, 120, 104), (208, 188, 160)),
    ("TOXIS", (12, 24, 16), (44, 76, 36), (152, 216, 56), (84, 108, 36), (44, 60, 22), (108, 124, 104), (168, 192, 160)),
]

for idx, (name, sky, hill, top, soil, rock, tow_d, tow_l) in enumerate(WORLDS):
    PALETTES[f"PAL_WORLD_{idx}"] = [
        (0, 0, 0),
        sky, hill, top, soil, rock, tow_d, tow_l,
        (255, 255, 255), (168, 208, 255), (255, 80, 64), (255, 224, 80),
        (40, 44, 56), (255, 160, 64), (80, 240, 180), (255, 255, 255),
    ]


# ---------------------------------------------------------------------------
# Sprite Builders
# ---------------------------------------------------------------------------

# An asteroid's fifteen shades, in shadow to in the sun
PALETTES["PAL_STONE"] = [(0, 0, 0)] + _ramp([(0, (36, 34, 46)), (0.3, (76, 68, 70)), (0.65, (134, 118, 106)), (1, (226, 214, 190))], 15)
PALETTES["PAL_GUNSHIP"] = [
    (0, 0, 0), (44, 36, 84), (84, 72, 144), (132, 124, 200), (196, 196, 244),   # 1-4 its hull
    (22, 20, 44), (0, 0, 0), (0, 0, 0), (0, 0, 0),
    (124, 44, 16), (216, 96, 24), (255, 172, 56), (255, 240, 176),              # 9-C its bombs
    (120, 255, 72), (232, 255, 200), (216, 64, 255),                            # D, E the visor; F its drive
]
# The Ark's 64 colours, four palettes on end: see make_ark()
_hull = ([(0, 0, 0), (255, 196, 88), (200, 120, 40), (112, 60, 24), (200, 120, 40), (0, 0, 0), (0, 0, 0), (0, 0, 0)]
         + _ramp([(0, (18, 20, 32)), (0.35, (66, 72, 90)), (0.7, (138, 144, 158)), (1, (236, 234, 222))], 40)
         + _ramp([(0, (52, 28, 16)), (0.5, (208, 132, 48)), (1, (255, 240, 184))], 8)
         + _ramp([(0, (16, 48, 84)), (0.6, (56, 168, 232)), (1, (208, 248, 255))], 7) + [(0, 0, 0)])
for _i in range(4):
    PALETTES[f"PAL_HULL_{_i}"] = _hull[_i * 16:_i * 16 + 16]


# ---- Ships and rocks: lit solids, seen from one side of straight above ----

LIGHT = (-0.52, -0.62, 0.59)  # from the upper left, towards us (x right, y down, z out of the screen)


def _unit(v):
    n = math.sqrt(sum(c * c for c in v)) or 1.0
    return tuple(c / n for c in v)


def _dot(a, b):
    return a[0] * b[0] + a[1] * b[1] + a[2] * b[2]


def _hash(*k):
    h = 2166136261
    for v in k:
        h = ((h ^ (int(v) & 0xFFFFFFFF)) * 16777619) & 0xFFFFFFFF
        h ^= h >> 13
    return (h & 0xFFFF) / 65535.0


def _turned(pitch, top, bottom, rim, w, h, cy, paint, n=4):
    """A solid of revolution seen from a little above. top and bottom are lists of (radius, height);
    paint(r, angle, height, light, part) gives a pixel's colour index. The middle of the rim is at line cy."""
    profile = top + bottom
    sp, cp = math.sin(pitch), math.cos(pitch)

    def heights(r):
        def at(pts):
            for (r0, h0), (r1, h1) in zip(pts, pts[1:]):
                if min(r0, r1) <= r <= max(r0, r1) and r0 != r1:
                    return h0 + (h1 - h0) * (r - r0) / (r1 - r0), (h1 - h0) / (r1 - r0)
            return None
        return at(top), at(bottom)
    out = [[0] * w for _ in range(h)]
    hmax, hmin = max(q[1] for q in profile), min(q[1] for q in profile)
    for py in range(h):
        for px in range(w):
            votes = {}
            for i in range(n * n):
                x = px + (i % n + 0.5) / n - w / 2
                v = py + (i // n + 0.5) / n - cy
                # along the ray, from in front and above: (depth, height), a step at a time
                c = 0
                t = -rim * 1.1
                while t < rim * 1.1:
                    z = -v / cp - t * sp / cp       # the height where the ray is, t back from us
                    r = math.hypot(x, t)
                    if hmin - 0.1 <= z <= hmax + 0.1 and r <= rim:
                        up, dn = heights(r)
                        if up and dn and dn[0] <= z <= up[0]:
                            a = math.atan2(-t, x)
                            if r > rim - 0.5:
                                nrm, part = (x / r, t / r, 0.15), "rim"
                            elif up[0] - z < z - dn[0]:
                                nrm, part = (-up[1] * x / (r or 1), -up[1] * t / (r or 1), 1.0), "top"
                            else:
                                nrm, part = (dn[1] * x / (r or 1), dn[1] * t / (r or 1), -1.0), "under"
                            u = _unit(nrm)
                            # (x, depth, height) to the screen's x, y, z
                            scr = (u[0], -u[2] * cp - u[1] * sp, u[2] * sp - u[1] * cp)
                            c = paint(r, a, z, max(0.0, _dot(scr, LIGHT)), part)
                            break
                    t += 0.2
                votes[c] = votes.get(c, 0) + 1
            if votes.get(0, 0) <= n * n / 2:
                votes.pop(0, None)
                # the middle one of the shades of a ramp; lights win outright
                lit = [k for k in votes if k <= 4 and votes[k] >= n]
                if lit:
                    out[py][px] = max(lit, key=votes.get)
                else:
                    order = sorted(k for k, m in votes.items() for _ in range(m))
                    out[py][px] = order[len(order) // 2]
    return out


HULL_RAMP, HULL_STEPS = 8, 40   # PAL_HULL: 1-4 the running lights, 8-47 plates, 48-55 the bridge's glass, 56-62 the bay's glow


def make_ark():
    """The Ark, as in the story's pictures: a broad, low, plated saucer, old and much repaired. One frame, of
    256 colours: her lights run by the palette (video.c's ark_place())."""
    top = [(0, 14.2), (2.4, 13.8), (4.4, 12.2), (5.2, 10.4), (9.6, 9.8), (10.4, 9.2), (11.0, 7.4), (15.0, 6.6),
           (15.6, 5.6), (24.0, 3.7), (24.4, 3.3), (30.4, 1.7), (31.6, 1.2)]
    bottom = [(0, -7.6), (8.0, -7.6), (9.6, -6.0), (17.0, -4.6), (17.6, -3.9), (30.4, -1.5), (31.6, -1.0)]
    pitch = math.radians(12)

    def paint(r, a, z, light, part):
        deg = math.degrees(a) % 360
        if part == "top" and r < 5.0:
            return 48 + max(0, min(7, int(light * 8.2)))
        if part == "under" and r < 8.0:
            return 56 + min(6, int((8.0 - r) * 1.2 + 1.5))
        if part == "rim":
            return HULL_RAMP + 5 + int(6 * light)        # a dark band, that her lights show in
        shade = 0.10 + 0.72 * light ** 1.3
        rings = (11.0, 15.6, 24.4, 31.6) if part == "top" else (9.6, 17.6, 31.6)
        ring = next((i for i, q in enumerate(rings) if r <= q), len(rings) - 1)
        n = (12, 18, 24, 32)[ring]
        seg = deg / 360 * n + 0.5 * (ring & 1)
        plate = _hash(ring, int(seg) % n, part == "top", 11)
        shade *= 0.90 + 0.18 * plate                     # each plate its own age
        if plate < 0.12:
            shade *= 0.72                                # a new one, not yet bleached
        if (seg % 1) * (2 * math.pi * r / n) < 0.6 and r > 11.5:
            shade *= 0.66                                # the joins
        if part == "top" and 10.4 < r < 11.0 and int(deg / 9) % 2:
            return 48 + 5                                # the bridge deck's windows
        if part == "top" and any(abs(r - q) < 0.45 for q in (15.3, 24.2)):
            shade *= 0.55
        if part == "under":
            shade = shade * 0.8 + 0.09
        return HULL_RAMP + max(0, min(HULL_STEPS - 1, int(shade * 1.15 * HULL_STEPS)))
    g = _turned(pitch, top, bottom, 31.6, 64, 32, 18.0, paint)
    # Her lights, along the rim, at a pixel each: four in turn
    for i in range(16):
        x = 3.5 + i * 3.8
        y = 18.0 + 31.4 * math.sqrt(max(0, 1 - ((x - 32) / 31.6) ** 2)) * math.sin(pitch) - 0.1
        g[int(y)][int(x)] = 1 + i % 4
    # Aerials on the bridge
    for x, y0, y1 in ((29, 2, 6), (34, 1, 6), (36, 3, 7)):
        for y in range(y0, y1):
            if not g[y][x]:
                g[y][x] = HULL_RAMP + 24 - (y - y0) * 2
    g[1][34] = 1
    return [g]


def _rock(size, seed, stretch, n_frames=8):
    """A tumbling lump: many flat faces, chipped and pitted, dark on the side away from the sun."""
    faces, pits = [], []
    k = 0
    while len(faces) < 26:
        z = 1 - 2 * (len(faces) + 0.5) / 26          # spread over the ball, then pushed about
        a = len(faces) * 2.39996 + (_hash(seed, k) - 0.5) * 1.1
        q = math.sqrt(1 - z * z)
        v = _unit((q * math.cos(a), q * math.sin(a), z + (_hash(seed, k, 2) - 0.5) * 0.5))
        faces.append((v, 0.72 + 0.26 * _hash(seed, k, 3), 0.86 + 0.28 * _hash(seed, k, 4)))
        k += 1
    for i in range(7):
        v = _unit(tuple(_hash(seed, i, j, 9) - 0.5 for j in range(3)))
        pits.append((v, 0.17 + 0.17 * _hash(seed, i, 5)))
    axis = _unit((0.35, 0.85, 0.40))
    frames, n = [], 3
    rad = size / 2 - 0.6
    for f in range(n_frames):
        ang = 2 * math.pi * f / n_frames
        c, s = math.cos(ang), math.sin(ang)

        def turn(v, s=s, c=c):
            d = _dot(axis, v) * (1 - c)
            x = (axis[1] * v[2] - axis[2] * v[1], axis[2] * v[0] - axis[0] * v[2], axis[0] * v[1] - axis[1] * v[0])
            return tuple(v[i] * c + x[i] * s + axis[i] * d for i in range(3))
        # squeezed along two of its own axes: a potato, not a ball
        planes = []
        for v, d, tone in faces:
            m = (v[0] / stretch[0], v[1] / stretch[1], v[2] / stretch[2])
            q = math.sqrt(_dot(m, m))
            planes.append((turn(_unit(m)), d / q, tone))
        holes = [(turn(tuple(v[i] * stretch[i] * 0.88 for i in range(3))), r) for v, r in pits]
        g = [[0] * size for _ in range(size)]
        for py in range(size):
            for px in range(size):
                tot, hit = 0.0, 0
                for i in range(n * n):
                    x = (px + (i % n + 0.5) / n - size / 2) / rad
                    y = (py + (i // n + 0.5) / n - size / 2) / rad
                    near, far, best = 9.0, -9.0, None
                    ok = True
                    for v, d, tone in planes:
                        q = d - v[0] * x - v[1] * y
                        if v[2] > 1e-6:
                            if q / v[2] < near:
                                near, best = q / v[2], (v, tone)
                        elif v[2] < -1e-6:
                            far = max(far, q / v[2])
                        elif q < 0:
                            ok = False
                    if not ok or far >= near:
                        continue
                    hit += 1
                    v, tone = best
                    p = (x, y, near)
                    for q, r in holes:
                        d = tuple(p[j] - q[j] for j in range(3))
                        m = math.sqrt(_dot(d, d)) / r
                        if m < 1.0:
                            v = _unit(tuple(v[j] - d[j] / r * 0.95 for j in range(3)))
                            tone *= 0.80
                        elif m < 1.3:
                            v = _unit(tuple(v[j] + d[j] / r * 0.35 for j in range(3)))
                    lit = max(0.0, _dot(v, LIGHT))
                    back = max(0.0, 0.6 * v[0] + 0.6 * v[1]) * 0.10    # a little from behind, to part it from the dark
                    tot += (0.10 + 0.95 * lit ** 1.15 + back) * tone * (1 if size > 16 else 1.22)    # the small ones, to be seen
                if hit > n * n / 2:
                    e = tot / hit + (_hash(px, py, f, seed) - 0.5) * 0.09
                    g[py][px] = 1 + max(0, min(14, int(e * 14.5)))
        frames.append(g)
    return frames


def make_rock_l():
    return _rock(24, 21, (1.12, 0.84, 0.92))


def make_rock_m():
    return _rock(16, 5, (1.10, 0.80, 0.95))


def make_rock_s():
    return _rock(12, 14, (1.08, 0.84, 0.90))


def make_saucer():
    """24x12: the fighter, and the shuttle on a planet: the Ark's child, a flat disc under a glass dome."""
    top = [(0, 5.4), (1.8, 5.1), (3.6, 3.7), (4.3, 2.3), (4.8, 1.9), (10.6, 0.5), (11.2, 0.3)]
    bottom = [(0, -2.4), (3.4, -2.4), (4.6, -1.7), (10.6, -0.4), (11.2, -0.3)]
    ramp = (0xC, 0xC, 1, 1, 2, 2, 3, 3, 4)

    def paint(r, a, z, light, part):
        if part == "top" and r < 4.3:
            return 0x10 + (3 if light > 0.93 else 2 if light > 0.74 else 1 if light > 0.45 else 0)
        if part == "under" and r < 3.4:
            return 0x15
        shade = (0.08 + 0.84 * light - 0.10 * (abs(r - 8.0) < 0.5)) * (0.62 if part == "under" else 1.0)
        return 0x20 + max(0, min(8, int(shade * 8.6)))
    raw = _turned(math.radians(15), top, bottom, 11.2, 24, 12, 7.0, paint)
    glass = {0x10: 0xE, 0x11: 0xE, 0x12: 8, 0x13: 0xA, 0x15: 0xB}
    base = [[0 if v == 0 else glass[v] if v in glass else ramp[v - 0x20] if v >= 0x20 else 0xE for v in row] for row in raw]
    frames = []
    for f in range(4):
        g = [row[:] for row in base]
        for i in range(7):
            a = math.pi * (i + 0.5) / 7
            x, y = 12 + 10.8 * math.cos(a), 7.0 + 10.8 * math.sin(a) * math.sin(math.radians(15))
            g[int(y)][int(x)] = (5, 6, 7, 0xF)[(i + f) % 4]
        frames.append(g)
    return frames


def _alien(size, blobs, glows, frames=5):
    """An alien ship: smooth hulls that run into each other, seen from above, nose to the right. blobs: a ramp of
    colours, then (x, y, radius, height) along each part of it; each has its twin across the middle. glows: (x, y,
    radius, colour, colour at its heart). Five frames, turned up to 90 degrees: flips make the other headings."""
    beads = []
    for ramp, *chain in blobs:
        for (x0, y0, r0, h0), (x1, y1, r1, h1) in zip(chain, chain[1:]):
            for i in range(9):
                t = i / 8
                b = (x0 + (x1 - x0) * t, y0 + (y1 - y0) * t, r0 + (r1 - r0) * t, h0 + (h1 - h0) * t, ramp)
                beads += [b, (b[0], -b[1], *b[2:])]
    out, n = [], 4
    for f in range(frames):
        ang = math.radians(22.5 * f)
        c, s = math.cos(ang), math.sin(ang)
        g = [[0] * size for _ in range(size)]
        for py in range(size):
            for px in range(size):
                tot, hit, glow, ramps = 0.0, 0, {}, {}
                for i in range(n * n):
                    x, y = px + (i % n + 0.5) / n - size / 2, py + (i // n + 0.5) / n - size / 2
                    u, v = x * c - y * s, x * s + y * c
                    best, nrm, ramp = -99.0, None, None
                    for bx, by, r, h, rmp in beads:
                        d2 = (u - bx) ** 2 + (v - by) ** 2
                        if d2 < r * r:
                            z = h + math.sqrt(r * r - d2)
                            if z > best:
                                best, ramp, nrm = z, rmp, ((u - bx) / r, (v - by) / r, math.sqrt(1 - d2 / (r * r)))
                    if nrm is None:
                        continue
                    hit += 1
                    # Lit from ahead and above, the same for every heading
                    lit = max(0.0, 0.42 * nrm[0] + 0.90 * nrm[2] - 0.12 * abs(nrm[1]))
                    tot += lit
                    ramps[ramp] = ramps.get(ramp, 0) + 1
                    for gx, gy, r, col, heart in glows:
                        for sy in (gy, -gy):
                            d = math.hypot(u - gx, v - sy) / r
                            if d < 1:
                                k = heart if d < 0.5 else col
                                glow[k] = glow.get(k, 0) + 1
                                break
                if hit <= n * n * 0.45:
                    continue
                if sum(glow.values()) > hit * 0.45:
                    g[py][px] = max(glow, key=glow.get)
                else:
                    g[py][px] = max(ramps, key=ramps.get)[max(0, min(6, int(tot / hit * 7)))]
        out.append(g)
    return out


RED, STEEL = (5, 1, 1, 2, 2, 2, 3), (5, 5, 5, 6, 6, 7, 7)


def make_raiders():
    """16x16 raider: a crescent of a hull, its horns forward, about a pod with a glowing eye."""
    return _alien(16, [
        [RED, (-4.6, 0, 1.7, 0.2), (-3.8, 3.4, 1.9, 0.3), (-1.2, 5.8, 1.6, 0.2), (2.6, 6.3, 1.1, 0), (7.0, 4.6, 0.5, 0)],
        [STEEL, (-4.0, 0, 1.6, 1.2), (1.0, 0, 2.5, 1.6), (3.0, 0, 1.6, 1.0)],
    ], [(1.8, 0, 1.6, 0xF, 0xD), (-6.0, 0, 1.0, 0xE, 0xE), (-5.0, 3.6, 0.9, 0xE, 0xE)])


HULL, BOMB = (5, 1, 1, 2, 2, 3, 4), (9, 9, 0xA, 0xA, 0xA, 0xB, 0xC)


def make_gunships():
    """24x24 gunship, the bomber: nothing like a raider. A broad blunt bow with a slit of a visor, a long humped
    back, and its bombs hung along both flanks like eggs. It has colours of its own."""
    return _alien(24, [
        [HULL, (-9.6, 0, 1.6, 0.6), (-4.0, 0, 3.4, 1.8), (3.0, 0, 4.4, 2.0), (6.4, 0, 3.2, 1.0)],
        [HULL, (6.6, 0, 3.0, 0.8), (6.8, 5.6, 2.7, 0.5), (4.4, 9.8, 1.5, 0.1)],
        [HULL, (-9.0, 0.6, 1.2, 0.2), (-11.2, 4.4, 0.7, 0)],
        [BOMB, (0.6, 6.4, 2.5, 0.8), (0.6, 6.4, 2.5, 0.8)],
        [BOMB, (-4.4, 5.6, 2.3, 0.7), (-4.4, 5.6, 2.3, 0.7)],
        [BOMB, (-8.0, 3.2, 1.7, 0.5), (-8.0, 3.2, 1.7, 0.5)],
    ], [(8.4, 0.6, 1.2, 0xD, 0xE), (8.6, 2.8, 1.2, 0xD, 0xE), (8.2, 5.0, 1.1, 0xD, 0xD), (-11.0, 0, 1.1, 0xF, 0xF)])


def make_missiles():
    """12x12 seeker: a hot seed in a burr of spines, turning."""
    frames = []
    for f in range(2):
        g = [[0] * 12 for _ in range(12)]
        for y in range(12):
            for x in range(12):
                dx, dy = x - 5.5, y - 5.5
                r, a = math.hypot(dx, dy), math.atan2(dy, dx) + f * math.pi / 6
                spine = abs(((a / (2 * math.pi) * 6) % 1) - 0.5) * 2     # 1 on a spine
                if r < 1.3:
                    g[y][x] = 0xD
                elif r < 2.2:
                    g[y][x] = 8
                elif r < 3.1:
                    g[y][x] = 9
                elif r < 3.6 + 2.0 * max(0, spine - 0.35) / 0.65:
                    g[y][x] = 3 if spine > 0.6 else 1
        frames.append(g)
    return frames


def make_pods():
    """12x12 pulsing emerald energy salvage pod, 2 frames."""
    p0 = parse_frame("""
    ............
    ...CCCCCC...
    ..CAAAAAAB..
    .CAABBBBBAC.
    .CABDDDDDAC.
    .CABD..DDAC.
    .CABD..DDAC.
    .CABDDDDDAC.
    .CAABBBBBAC.
    ..CAAAAAAB..
    ...CCCCCC...
    ............
    """, 12, 12)
    p1 = parse_frame("""
    ............
    ...AAAAAA...
    ..ABBBBBBD..
    .ABBDDDDDBC.
    .ABDDFFDDAC.
    .ABDF..FDAC.
    .ABDF..FDAC.
    .ABDDFFDDAC.
    .ABBDDDDDBC.
    ..ABBBBBBD..
    ...AAAAAA...
    ............
    """, 12, 12)
    return [p0, p1]


def make_shots():
    f0 = parse_frame("""
    ...DE...
    ...DE...
    ...DE...
    ...DE...
    ...DE...
    ...DE...
    ...DE...
    ...DE...
    """, 8, 8)
    f1 = parse_frame("""
    ......DE
    .....DE.
    ....DE..
    ...DE...
    ..DE....
    .DE.....
    DE......
    D.......
    """, 8, 8)
    f2 = parse_frame("""
    ........
    ........
    ........
    DDDDDDDD
    EEEEEEEE
    ........
    ........
    ........
    """, 8, 8)
    f3 = parse_frame("""
    ED......
    .ED.....
    ..ED....
    ...ED...
    ....ED..
    .....ED.
    ......ED
    .......D
    """, 8, 8)
    f4 = parse_frame("""
    ........
    ........
    ...EE...
    ..EDDE..
    ..EDDE..
    ...EE...
    ........
    ........
    """, 8, 8)
    f5 = parse_frame("""
    ...FF...
    ...FF...
    ........
    FF....FF
    FF....FF
    ........
    ...FF...
    ...FF...
    """, 8, 8)
    return [f0, f1, f2, f3, f4, f5]


def make_boom():
    b0 = parse_frame("""
    ................
    ................
    ................
    ................
    ......7777......
    .....766667.....
    ....76666667....
    ....76666667....
    ....76666667....
    ....76666667....
    .....766667.....
    ......7777......
    ................
    ................
    ................
    ................
    """, 16, 16)
    b1 = parse_frame("""
    ................
    .......88.......
    ....88.77.88....
    ...8777667778...
    ..876666666678..
    ..766666666667..
    .87666666666678.
    .87666666666678.
    ..766666666667..
    ..876666666678..
    ...8777667778...
    ....88.77.88....
    .......88.......
    ................
    ................
    ................
    """, 16, 16)
    b2 = parse_frame("""
    ....99....99....
    ..9988....8899..
    ..987788887789..
    .98778877887789.
    9878899889988789
    .8789A9889A9878.
    .889A997799A988.
    ..99A987789A99..
    ..99A987789A99..
    .889A997799A988.
    .8789A9889A9878.
    9878899889988789
    .98778877887789.
    ..987788887789..
    ..9988....8899..
    ....99....99....
    """, 16, 16)
    b3 = parse_frame("""
    ..BB........BB..
    .B..A......A..B.
    ....A..CC..A....
    ..B..C....C..B..
    .....C.AA.C.....
    ..A........A....
    .B...A....A...B.
    .....C....C.....
    .....C....C.....
    .B...A....A...B.
    ....A........A..
    .....C.AA.C.....
    ..B..C....C..B..
    ....A..CC..A....
    .B..A......A..B.
    ..BB........BB..
    """, 16, 16)
    return [b0, b1, b2, b3]


def make_creatures():
    w0 = parse_frame("""
    ............
    ....2222....
    ...211112...
    ..21EF1EF2..
    ..11111111..
    ...112211...
    ..11111111..
    ..11.11.11..
    ..1..11..1..
    .1...11...1.
    ............
    ............
    """, 12, 12)
    w1 = parse_frame("""
    ............
    ....2222....
    ...211112...
    ..21EF1EF2..
    ..11111111..
    ...112211...
    ..11111111..
    ...11..11...
    ..11....11..
    ..1......1..
    ............
    ............
    """, 12, 12)
    h0 = parse_frame("""
    ............
    ............
    ...44..44...
    ..4EF44EF4..
    ..33333333..
    .3334444333.
    .3333333333.
    ..333..333..
    .33......33.
    33........33
    ............
    ............
    """, 12, 12)
    h1 = parse_frame("""
    ...44..44...
    ..4EF44EF4..
    ..33333333..
    ..33444433..
    ...333333...
    ...33..33...
    ..33....33..
    ..3......3..
    .3........3.
    ............
    ............
    ............
    """, 12, 12)
    r0 = parse_frame("""
    .....66.....
    ....6556....
    ...65EF56...
    ....5555....
    ...566665...
    ..55555555..
    ....5555....
    ...55..55...
    ..55....55..
    .55......5..
    ............
    ............
    """, 12, 12)
    r1 = parse_frame("""
    .....66.....
    ....6556....
    ...65EF56...
    ....5555....
    ..55666655..
    ....5555....
    ....5555....
    ....5555....
    ...55..55...
    ...5....55..
    ............
    ............
    """, 12, 12)
    d0 = parse_frame("""
    ............
    .8........8.
    .88.8888.88.
    ..87777778..
    ..77EF7EF7..
    .7777777777.
    .77.7777.77.
    77..7..7..77
    7...7..7...7
    ............
    ............
    ............
    """, 12, 12)
    d1 = parse_frame("""
    ............
    ..8......8..
    ..88888888..
    ..87777778..
    ..77EF7EF7..
    .7777777777.
    77..7777..77
    .7..7..7..7.
    ..7.7..7.7..
    ............
    ............
    ............
    """, 12, 12)
    g0 = parse_frame("""
    ............
    ............
    .A........A.
    AA9......9AA
    .A99AAAA99A.
    ..99EF9EF9..
    ...999999...
    ....9999....
    .....99.....
    ............
    ............
    ............
    """, 12, 12)
    g1 = parse_frame("""
    ............
    ............
    ....AAAA....
    ...9EF9EF...
    ..99999999..
    .AA999999AA.
    AA..9999..AA
    A....99....A
    ............
    ............
    ............
    ............
    """, 12, 12)
    s0 = parse_frame("""
    ............
    ............
    ....BBBB....
    ...BEFEFB...
    ..BBBBBBBB..
    .B.BBBBBB.B.
    B..BBBBBB..B
    ..B.B..B.B..
    .B..B..B..B.
    ............
    ............
    ............
    """, 12, 12)
    s1 = parse_frame("""
    ............
    ....BBBB....
    ...BEFEFB...
    ..BBBBBBBB..
    .BBBBBBBBBB.
    B..BBBBBB..B
    .B..BBBB..B.
    ..B......B..
    ............
    ............
    ............
    ............
    """, 12, 12)
    return [w0, w1, h0, h1, r0, r1, d0, d1, g0, g1, s0, s1]


def make_cargo():
    crate = parse_frame("""
    ............
    .DDDDDDDDDD.
    .DCCCCCCCCD.
    .DC..DD..CD.
    .DC.DDDD.CD.
    .DCDDDDDDCD.
    .DCDDDDDDCD.
    .DC.DDDD.CD.
    .DC..DD..CD.
    .DCCCCCCCCD.
    .DDDDDDDDDD.
    ............
    """, 12, 12)
    relic0 = parse_frame("""
    .....EE.....
    ....EAAE....
    ...EA99AE...
    ..EA9DD9AE..
    .EA9DEED9AE.
    EA9DEEEED9AE
    EA9DEEEED9AE
    .EA9DEED9AE.
    ..EA9DD9AE..
    ...EA99AE...
    ....EAAE....
    .....EE.....
    """, 12, 12)
    relic1 = parse_frame("""
    .....AA.....
    ....A88A....
    ...A8BB8A...
    ..A8BEEB8A..
    .A8BE44EB8A.
    A8BE4EE4EB8A
    A8BE4EE4EB8A
    .A8BE44EB8A.
    ..A8BEEB8A..
    ...A8BB8A...
    ....A88A....
    .....AA.....
    """, 12, 12)
    return [crate, relic0, relic1]


def make_beam():
    """20x16, stacked: a shaft of pale light, that you see the land through, with ripples going up it."""
    frames = []
    for f in range(4):
        g = [[0] * 20 for _ in range(16)]
        for y in range(16):
            for x in range(20):
                d = abs(x - 9.5)
                lift = (y + 4 * f - int(d * d / 24)) % 16       # a ripple: a shallow bow, 4 lines on each frame
                if d > 9:
                    g[y][x] = 8 if y % 2 else 0xE
                elif lift == 0:
                    g[y][x] = 4 if d < 6 else 8
                elif lift == 1 and (x + y) % 2:
                    g[y][x] = 8
                elif d < 2.6 and (x + y) % 2:
                    g[y][x] = 3
                elif (x + 2 * y) % 4 == 0:
                    g[y][x] = 0xE
        frames.append(g)
    return frames


def make_hold():
    """16x20: the bubble a creature or a crate rides in, and the clamps that hold it to the shuttle's hull."""
    g = [[0] * 16 for _ in range(20)]
    for y in range(20):
        for x in range(16):
            dx, dy = x - 7.5, y - 11.0
            r = math.hypot(dx, dy)
            if 7.0 < r <= 8.1:
                g[y][x] = 3 if dx + dy < -6 else 8 if dx + dy < 5 else 0xE
            elif r <= 7.0 and dx + dy < -7.6 and r > 5.4:
                g[y][x] = 4                                      # a glint
    for y in range(0, 8):                                        # the clamps
        for x in (1, 2, 13, 14):
            if y < 7 - (x in (1, 14)) * 1:
                g[y][x] = (2 if x in (1, 13) else 1)
    for x in range(3, 13):
        g[2][x] = 1
        g[3][x] = 2 if x % 3 else 5                              # their lamps
    return [g]


def make_gun():
    g0 = parse_frame("""
    ..CCCCCC....
    .C667766A...
    C6677776AA..
    C6677776AAA.
    C6677776AAA.
    C6677776AA..
    .C667766A...
    ..CCCCCC....
    """, 12, 8)
    g1 = parse_frame("""
    ..BBBBBB....
    .BFFFFFFB...
    BFFFFFFFFB..
    BFFFFFFFFFB.
    BFFFFFFFFFB.
    BFFFFFFFFB..
    .BFFFFFFB...
    ..BBBBBB....
    """, 12, 8)
    return [g0, g1]


def make_pulse():
    p0 = [[0xD] * 32, [0xA] * 32, [0xF] * 32, [0xD] * 32]
    p1 = [[0xB] * 32, [0xF] * 32, [0xA] * 32, [0xB] * 32]
    return [p0, p1]


def make_tunnel():
    """24x16: lamplight from the Ark's open bay, widening and fading as it falls. The top lines are behind her."""
    bayer = (0, 8, 2, 10, 12, 4, 14, 6, 3, 11, 1, 9, 15, 7, 13, 5)
    g = [[0] * 24 for _ in range(16)]
    for y in range(16):
        half = 6.0 + y * 0.38
        for x in range(24):
            d = abs(x - 11.5) / half
            if d < 1:
                light = (1 - y / 16.5) * (1 - 0.55 * d * d)
                if light * 17 > bayer[(y & 3) * 4 + (x & 3)]:
                    g[y][x] = 7 if light > 0.72 else 6 if light > 0.42 else 0xB
    return [g]


def make_hud_tiles():
    """Custom 4bpp graphical cockpit HUD tiles (8x8, PAL_HUD) for Plane 1 behind Mode 1 text.
    Tile indices:
      0: panel top fill (beveled metallic dark navy)
      1: panel bottom edge (with glowing cyan cockpit rim on row 7)
      2: panel top edge (for bottom HUD: glowing cyan cockpit rim on row 0)
      3: panel divider (subtle vertical titanium seam)
      4: recessed meter well empty (dark glass + top/bottom bevel)
      5: meter well left endcap
      6: meter well right endcap
      7..10: green beveled bar fill (2, 4, 6, 8 px wide)
      11..14: gold beveled bar fill (2, 4, 6, 8 px wide)
      15..18: red beveled bar fill (2, 4, 6, 8 px wide)
      19..22: cyan beveled bar fill (2, 4, 6, 8 px wide)
      23: icon - lightning bolt (Ark energy)
      24: icon - mini saucer (Fighter / Shuttle)
      25: icon - creature loose (glowing green orb)
      26: icon - creature caught (golden badge)
      27: icon - cargo crate
      28: radar empty cell (dark glass + subtle grid line)
      29: radar left endcap
      30: radar right endcap
      31: radar tower tick
      32: radar Ark blip (golden saucer)
      33: radar creature blip (green dot)
      34: radar shuttle blip (cyan triangle)
      35: radar relic blip (magenta diamond)
      36: radar storm alert blip (red/gold!)
      37..55: star chart lanes and nodes (HT_CH_* in video.h)
    """
    tiles = []

    # 0: panel top fill
    t = [[1] * 8 for _ in range(8)]
    t[0] = [0xB] * 8
    tiles.append(t)

    # 1: panel bottom edge (top HUD row 1: glowing cyan trim on row 7)
    t = [[1] * 8 for _ in range(8)]
    t[6] = [0xC] * 8
    t[7] = [4] * 8
    tiles.append(t)

    # 2: panel top edge (bottom HUD row 0: glowing cyan trim on row 0)
    t = [[1] * 8 for _ in range(8)]
    t[0] = [4] * 8
    t[1] = [0xC] * 8
    tiles.append(t)

    # 3: vertical metallic divider
    t = [[1] * 8 for _ in range(8)]
    for y in range(8):
        t[y][3] = 0xA
        t[y][4] = 0xB
    tiles.append(t)

    def meter_tile(fill_px, hi, mid, lo):
        g = [[1] * 8 for _ in range(8)]
        g[1] = [0xA] * 8
        for y in range(2, 6):
            g[y] = [0xB] * 8
        g[6] = [0xD] * 8
        for x in range(fill_px):
            g[2][x] = hi
            g[3][x] = mid
            g[4][x] = mid
            g[5][x] = lo
        return g

    # 4: empty meter well
    tiles.append(meter_tile(0, 0, 0, 0))

    # 5: meter left endcap
    t = [[1] * 8 for _ in range(8)]
    for y in range(1, 7): t[y][6] = 0xA; t[y][7] = 0xC
    t[1][7] = 4; t[6][7] = 4
    tiles.append(t)

    # 6: meter right endcap
    t = [[1] * 8 for _ in range(8)]
    for y in range(1, 7): t[y][0] = 0xC; t[y][1] = 0xA
    t[1][0] = 4; t[6][0] = 4
    tiles.append(t)

    # 7..10: green bar (2,4,6,8 px)
    for w in (2, 4, 6, 8):
        tiles.append(meter_tile(w, 2, 5, 0xE))
    # 11..14: gold bar
    for w in (2, 4, 6, 8):
        tiles.append(meter_tile(w, 2, 3, 7))
    # 15..18: red bar
    for w in (2, 4, 6, 8):
        tiles.append(meter_tile(w, 7, 6, 0xF))
    # 19..22: cyan bar
    for w in (2, 4, 6, 8):
        tiles.append(meter_tile(w, 2, 4, 0xC))

    # 23: energy lightning bolt icon
    tiles.append(parse_frame("""
    11113311
    11132111
    11323111
    13233311
    11113211
    11132111
    11331111
    11111111
    """, 8, 8))

    # 24: mini saucer icon
    tiles.append(parse_frame("""
    11111111
    11122111
    11444411
    14243441
    11CCCC11
    111AA111
    11111111
    11111111
    """, 8, 8))

    # 25: creature loose icon (green pod)
    tiles.append(parse_frame("""
    11111111
    11555511
    15E11E51
    15111151
    15111151
    15E11E51
    11555511
    11111111
    """, 8, 8))

    # 26: creature caught icon (golden filled gem)
    tiles.append(parse_frame("""
    11111111
    11333311
    13223331
    13233371
    13333771
    13377771
    11777711
    11111111
    """, 8, 8))

    # 27: cargo crate icon
    tiles.append(parse_frame("""
    11111111
    13333331
    13777731
    13733731
    13733731
    13777731
    13333331
    11111111
    """, 8, 8))

    def radar_tile(overlay=None):
        g = [[1] * 8 for _ in range(8)]
        g[0] = [0xC] * 8
        for y in range(1, 6):
            g[y] = [0xB] * 8
        g[3][0] = 0xA; g[3][4] = 0xA
        g[6] = [0xC] * 8
        g[7] = [4] * 8
        if overlay:
            for (ox, oy, c) in overlay:
                g[oy][ox] = c
        return g

    # 28: radar empty cell
    tiles.append(radar_tile())
    # 29: radar left endcap
    t = [[1] * 8 for _ in range(8)]
    t[0][6] = 4; t[0][7] = 4
    for y in range(1, 6): t[y][6] = 4; t[y][7] = 0xC
    t[6] = [0xC] * 8; t[7] = [4] * 8
    tiles.append(t)
    # 30: radar right endcap
    t = [[1] * 8 for _ in range(8)]
    t[0][0] = 4; t[0][1] = 4
    for y in range(1, 6): t[y][0] = 0xC; t[y][1] = 4
    t[6] = [0xC] * 8; t[7] = [4] * 8
    tiles.append(t)
    # 31: radar tower tick
    tiles.append(radar_tile([(3, 2, 9), (3, 3, 9), (3, 4, 9), (3, 5, 0xA)]))
    # 32: radar Ark blip (gold saucer)
    tiles.append(radar_tile([(3, 1, 2), (4, 1, 2), (2, 2, 3), (3, 2, 3), (4, 2, 3), (5, 2, 3)]))
    # 33: radar creature blip (green dot)
    tiles.append(radar_tile([(3, 3, 2), (4, 3, 5), (3, 4, 5), (4, 4, 0xE)]))
    # 34: radar shuttle blip (cyan triangle)
    tiles.append(radar_tile([(3, 2, 2), (4, 2, 2), (2, 3, 4), (3, 3, 4), (4, 3, 4), (5, 3, 4)]))
    # 35: radar relic blip (magenta diamond)
    tiles.append(radar_tile([(3, 2, 2), (2, 3, 8), (3, 3, 8), (4, 3, 8), (3, 4, 8)]))
    # 36: radar storm alert blip (red!)
    tiles.append(radar_tile([(3, 1, 6), (4, 1, 6), (3, 2, 6), (4, 2, 6), (3, 3, 3), (4, 3, 3), (3, 5, 6), (4, 5, 6)]))

    # --- Custom 4bpp Galactic Star Chart tiles (37..48, transparent over starfield!) ---
    # 37: transparent empty
    tiles.append([[0] * 8 for _ in range(8)])
    # 38: hyperlane horizontal
    t = [[0] * 8 for _ in range(8)]
    t[3] = [0xC] * 8; t[4] = [0xD] * 8
    tiles.append(t)
    # 39: hyperlane vertical
    t = [[0] * 8 for _ in range(8)]
    for y in range(8): t[y][3] = 0xC; t[y][4] = 0xD
    tiles.append(t)
    # 40: hyperlane diag down-right (\)
    t = [[0] * 8 for _ in range(8)]
    for i in range(8):
        t[i][i] = 0xC
        if i + 1 < 8: t[i][i + 1] = 0xD
    tiles.append(t)
    # 41: hyperlane diag down-left (/)
    t = [[0] * 8 for _ in range(8)]
    for i in range(8):
        t[i][7 - i] = 0xC
        if 6 - i >= 0: t[i][6 - i] = 0xD
    tiles.append(t)
    # 42: hyperlane diag cross (X)
    t = [[0] * 8 for _ in range(8)]
    for i in range(8):
        t[i][i] = 0xC; t[i][7 - i] = 0xC
    tiles.append(t)
    # 43: chart node - Starport (cyan orbital station)
    tiles.append(parse_frame("""
    ...44...
    ..4224..
    .4C44C4.
    42422424
    42422424
    .4C44C4.
    ..4CC4..
    ...44...
    """, 8, 8))
    # 44: chart node - Planet (shaded emerald globe)
    tiles.append(parse_frame("""
    ..5555..
    .52555E.
    525555EE
    5555EEEE
    555EEEEE
    55EEEEE1
    .EEEEEE.
    ..EEEE..
    """, 8, 8))
    # 45: chart node - Nebula (glowing magenta cloud)
    tiles.append(parse_frame("""
    ..88....
    .82888..
    8882888.
    .8888288
    8828888.
    .88888..
    ...888..
    ........
    """, 8, 8))
    # 46: chart node - Empty visited sector (steel beacon)
    tiles.append(parse_frame("""
    ........
    ..AAAA..
    .A9999A.
    .A9229A.
    .A9229A.
    .A9999A.
    ..AAAA..
    ........
    """, 8, 8))
    # 47: chart node - Unvisited seen sector (dim sensor ring)
    tiles.append(parse_frame("""
    ........
    ..AAAA..
    .A....A.
    .A.99.A.
    .A.99.A.
    .A....A.
    ..AAAA..
    ........
    """, 8, 8))
    # 48: chart node - The Ark (golden gleaming saucer)
    tiles.append(parse_frame("""
    ..2332..
    .332233.
    34322343
    23333332
    .777777.
    ..7337..
    ........
    ........
    """, 8, 8))

    # 49..55: one-way hyperlanes, red: horizontal, vertical, \, /, then crossings with
    # the \ red, the / red, and both
    def red(t):
        return [[{0xC: 0x6, 0xD: 0xF}.get(p, p) for p in row] for row in t]

    def cross(dr, dl):
        t = [[0] * 8 for _ in range(8)]
        for i in range(8):
            t[i][i] = dr
            t[i][7 - i] = dl
        return t
    tiles += [red(t) for t in tiles[38:42]]
    tiles += [cross(0x6, 0xC), cross(0xC, 0x6), cross(0x6, 0x6)]

    return tiles


def main():
    IMG.mkdir(exist_ok=True)
    GEN.mkdir(parents=True, exist_ok=True)

    hull = [c for i in range(4) for c in PALETTES[f"PAL_HULL_{i}"]]
    sheets = [
        ("ark",          64, 32, make_ark(),         hull),
        ("rock_l",       24, 24, make_rock_l(),      PALETTES["PAL_STONE"]),
        ("rock_m",       16, 16, make_rock_m(),      PALETTES["PAL_STONE"]),
        ("rock_s",       12, 12, make_rock_s(),      PALETTES["PAL_STONE"]),
        ("saucer",       24, 12, make_saucer(),      PALETTES["PAL_SAUCER"]),
        ("raider",       16, 16, make_raiders(),     PALETTES["PAL_PIRATE"]),
        ("gunship",      24, 24, make_gunships(),    PALETTES["PAL_GUNSHIP"]),
        ("missile",      12, 12, make_missiles(),    PALETTES["PAL_PIRATE"]),
        ("pod",          12, 12, make_pods(),        PALETTES["PAL_PIRATE"]),
        ("shots",         8,  8, make_shots(),       PALETTES["PAL_ROCK"]),
        ("boom",         16, 16, make_boom(),        PALETTES["PAL_ROCK"]),
        ("creatures",    12, 12, make_creatures(),   PALETTES["PAL_CREATURES"]),
        ("cargo",        12, 12, make_cargo(),       PALETTES["PAL_CREATURES"]),
        ("beam",         20, 16, make_beam(),        PALETTES["PAL_SAUCER"]),
        ("hold",         16, 20, make_hold(),        PALETTES["PAL_SAUCER"]),
        ("gun",          12,  8, make_gun(),         PALETTES["PAL_WORLD_0"]),
        ("pulse",        32,  4, make_pulse(),       PALETTES["PAL_WORLD_0"]),
        ("tunnel",       24, 16, make_tunnel(),      PALETTES["PAL_ARK"]),
        ("tiles_hud",     8,  8, make_hud_tiles(),   PALETTES["PAL_HUD"]),
    ]

    h_lines = [
        "/* Generated by tools/gen_art.py — do not edit by hand. */",
        "#ifndef GEN_ASSETS_H",
        "#define GEN_ASSETS_H",
        "",
        "#include <stdint.h>",
        "",
    ]

    for name, fw, fh, frames, pal in sheets:
        img = hstack_frames(frames)
        write_indexed_png(IMG / f"{name}.png", img, pal)
        u = name.upper()
        fbytes = fw * fh if len(pal) > 16 else (fw * fh) // 2
        h_lines.append(f"#define {u}_W {fw}u")
        h_lines.append(f"#define {u}_H {fh}u")
        h_lines.append(f"#define {u}_FRAMES {len(frames)}u")
        h_lines.append(f"#define {u}_FRAME_BYTES {fbytes}u")
        h_lines.append(f"#define {u}_TOTAL_BYTES {fbytes * len(frames)}u")
        h_lines.append("")

    pal_names = list(PALETTES.keys())
    for i, pname in enumerate(pal_names):
        h_lines.append(f"#define {pname} {i}u")
    h_lines.append(f"#define PAL_COUNT {len(pal_names)}u")
    h_lines.append("")

    hud_colors = [
        ("C_TRANS", 0), ("C_PANEL", 1), ("C_WHITE", 2), ("C_GOLD", 3),
        ("C_CYAN", 4), ("C_GREEN", 5), ("C_RED", 6), ("C_ORANGE", 7),
        ("C_MAGENTA", 8), ("C_GREY", 9), ("C_DIM", 10), ("C_FRAME", 11),
        ("C_TEAL", 12), ("C_BLUE", 13), ("C_DARKGREEN", 14), ("C_DARKRED", 15),
    ]
    for cname, cid in hud_colors:
        h_lines.append(f"#define {cname} {cid}u")
    h_lines.append("")

    pal_bin = bytearray()
    for pname in pal_names:
        cols = PALETTES[pname]
        for i, (r, g, b) in enumerate(cols):
            v = rgb555_a(r, g, b, opaque=i != 0)
            pal_bin.extend(struct.pack("<H", v))
    (IMG / "palettes.bin").write_bytes(pal_bin)

    h_lines.append("#endif /* GEN_ASSETS_H */")
    h_lines.append("")

    (GEN / "assets.h").write_text("\n".join(h_lines))
    print(f"Generated {len(sheets)} PNG sheets, images/palettes.bin ({len(pal_bin)}B), and src/gen/assets.h ({len(pal_names)} palettes)")


if __name__ == "__main__":
    main()
