#!/usr/bin/env python3
"""The people at the starports, for the game: from story/people.txt and images/faces/*.png.

  tools/people.py people.txt FACES_DIR people.bin people_gen.h     (the build runs it)

people.bin has a record each, in order of port: the portrait's palette and picture, as they
go in XRAM, then the text (talk.c's words_t, and says[4][2][39]). people_gen.h has the names,
the sides, and WHO_<LAST NAME> for each. A portrait is 56 x 64, an indexed PNG whose colour 0
is see-through (none has any: 1 is the black behind them).
"""

import struct
import sys
from pathlib import Path

from png2bin import convert

LEVELS = ("poor", "stranger", "trusted", "friend")
SIDES = ("neutral", "good", "evil")
LINE = 38


def fail(msg):
    sys.exit(f"people.py: {msg}")


def parse(path):
    people, field = [], None
    for n, ln in enumerate(path.read_text().splitlines(), 1):
        if not ln.strip() or ln.startswith("#"):
            continue
        if ln.startswith("["):
            people.append({"name": [ln.strip()[1:-1]]})
        elif ln[0].isspace():
            people[-1][field].append(ln.strip())
        else:
            field, _, text = ln.partition(":")
            people[-1][field] = [text.strip()]
        if ln != ln.upper() and ln[0].isspace():
            fail(f"line {n}: capitals only")
    return people


def palette(path):
    d, at = path.read_bytes(), 8
    while d[at + 4:at + 8] != b"PLTE":
        at += 12 + struct.unpack_from(">I", d, at)[0]
    rgb = d[at + 8:at + 8 + min(48, struct.unpack_from(">I", d, at)[0])].ljust(48, b"\0")
    out = [rgb[i] >> 3 | rgb[i + 1] >> 3 << 6 | rgb[i + 2] >> 3 << 11 | 0x20 for i in range(0, 48, 3)]
    return struct.pack("<16H", 0, *out[1:])


def main():
    src, faces, out, header = map(Path, sys.argv[1:])
    people, pngs = parse(src), sorted(faces.glob("*.png"))
    if len(people) != 11 or len(pngs) != 11:
        fail(f"{len(people)} people and {len(pngs)} portraits, not 11")
    blob = b""
    for p, png in zip(people, pngs):
        def text(field, size, lines=1):
            t = p.get(field) or fail(f"{p['name'][0]} has no {field}")
            if len(t) > lines or max(map(len, t)) > size:
                fail(f"{p['name'][0]}, {field}: more than {lines} x {size}")
            return b"".join(x.encode("ascii").ljust(size + 1, b"\0") for x in (t + [""])[:lines])
        text("name", 12)
        if p["side"][0] not in SIDES:
            fail(f"{p['name'][0]}: which side?")
        blob += palette(png) + convert(str(png), 56, 64)
        blob += text("title", 26) + text("favour", 30) + text("keepsake", LINE)
        blob += b"".join(text(f, LINE, 2) for f in LEVELS)
    out.write_bytes(blob)
    names = [p["name"][0] for p in people]
    header.write_text("\n".join([
        "/* Made by tools/people.py */",
        "enum {", *(f"    WHO_{n.split()[-1]}," for n in names), "};",
        f"#define PERSON_SIZE {len(blob) // len(people)}",
        "#define PERSON_NAMES_INIT { " + ", ".join(f'"{n}"' for n in names) + " }",
        "#define PERSON_SIDES_INIT { " + ", ".join(str(SIDES.index(p["side"][0])) for p in people) + " }", ""]))


if __name__ == "__main__":
    main()
