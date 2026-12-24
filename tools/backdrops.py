#!/usr/bin/env python3
"""Pack the backdrops for the VGA: backdrops.py images/ out.bin

A record each (xram.h's backdrop_t), all of one size: the title's, the four regions', the six worlds'.
A space one is a 320 x 240 picture; a world has a sky, 512 x 208, that repeats across, and a ground,
256 x 208, see-through where the sky shows. They're stored as tiles, so a picture has a limit of
*different* tiles, on a grid of 16 x 16 (sky and space) or 8 x 8 (ground), and one of colours.
Standard library only.
"""

import struct
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from png2bin import read_colours  # noqa: E402

SKY_TILE = 16
BYTES = 39936          # xram.h's BACKDROP_BYTES
HEAD = 512 + 416 + 832  # the palette, the sky's map, the ground's
GROUND_TILES = 128
SPACE_TILES = (BYTES - HEAD) // 256
WORLD_TILES = (BYTES - HEAD - GROUND_TILES * 64) // 256
# Pixels of just these colours twinkle: video_twinkle_stars() changes colours 1 to 4
TWINKLE = [(248, 248, 240), (232, 240, 248), (248, 232, 208), (208, 224, 248)]
COLOURS = 251          # besides: 0 is black, or see-through, and those four

SPACE = ["title", "safe", "core", "rim", "outer"]
WORLDS = ["0_verda", "1_rubra", "2_glaci", "3_umbra", "4_arena", "5_toxis"]


def vga(c):
    return c[0] >> 3 | c[1] >> 3 << 6 | c[2] >> 3 << 11 | 0x20


def tiles(path, rows, size, most):
    """The map, and the different tiles, each a tuple of colours."""
    seen, order = {}, []
    for y in range(0, len(rows), size):
        for x in range(0, len(rows[0]), size):
            t = tuple(c for r in rows[y:y + size] for c in r[x:x + size])
            order.append(seen.setdefault(t, len(seen)))
    if len(seen) > most:
        sys.exit(f"{path}: {len(seen)} different {size} x {size} tiles; {most} at most")
    return bytes(order), list(seen)


def picture(path, w, h):
    got = read_colours(path)
    if got[:2] != (w, h):
        sys.exit(f"{path}: is {got[0]} x {got[1]}, not {w} x {h}")
    return got[2]


def record(paths, sets):
    black, twinkle = 0x20, [vga(c) for c in TWINKLE]
    colours = sorted({c for ts in sets for t in ts for c in t} - {None, black, *twinkle})
    if len(colours) > COLOURS:
        sys.exit(f"{' and '.join(map(str, paths))}: {len(colours)} colours, as the VGA shows them; {COLOURS} at most")
    pal = [0, *twinkle, *colours]
    index = {None: 0, black: 0} | {c: i for i, c in enumerate(pal) if i}
    return struct.pack("<256H", *pal, *[0] * (256 - len(pal))), [b"".join(bytes(index[c] for c in t) for t in ts) for ts in sets]


def main():
    images, out = Path(sys.argv[1]), bytearray()
    for name in SPACE:
        p = images / "space" / f"{name}.png"
        m, t = tiles(p, picture(p, 320, 240), SKY_TILE, SPACE_TILES)
        pal, (data,) = record([p], [t])
        out += (pal + m.ljust(416 + 832, b"\0") + data).ljust(BYTES, b"\0")
    for name in WORLDS:
        p, g = images / "worlds" / f"{name}_sky.png", images / "worlds" / f"{name}_ground.png"
        m, t = tiles(p, picture(p, 512, 208), SKY_TILE, WORLD_TILES)
        gm, gt = tiles(g, picture(g, 256, 208), 8, GROUND_TILES)
        # Black in the ground is not see-through: the nearest there is to it
        gt = [tuple(0x21 if c == 0x20 else c for c in x) for x in gt]
        pal, (data, gdata) = record([p, g], [t, gt])
        out += (pal + m + gm + gdata.ljust(GROUND_TILES * 64, b"\0") + data).ljust(BYTES, b"\0")
    Path(sys.argv[2]).write_bytes(out)


if __name__ == "__main__":
    main()
