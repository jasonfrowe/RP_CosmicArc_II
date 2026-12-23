#!/usr/bin/env python3
"""The story, for the game: from story/story.txt and images/story/*.png.

  tools/story.py story.txt PICTURES_DIR story.bin scenes.bin story_gen.h     (the build runs it)

story.bin has a record a page: its title, and four lines, 39 bytes each. story_gen.h says where
each moment's begin: MOMENT_<NAME>, MOMENT_PAGES. scenes.bin has each picture's palette and
pixels, as they go in XRAM: 4 bits each, and doubled, for they are twice as wide as tall. A picture
is 160 x 96, an indexed PNG of up to 16 colours, 0 the black.
"""

import re
import struct
import sys
from pathlib import Path

from people import palette
from png2bin import read_indexed_png

LINE = 38


def fail(msg):
    sys.exit(f"story.py: {msg}")


def page(where, title, lines):
    if len(lines) > 4 or max(map(len, [title, *lines])) > LINE or not all(" " <= c < "a" for c in "".join([title, *lines])):
        fail(f"{where}: up to 4 lines of {LINE} capitals")
    return b"".join(x.encode().ljust(LINE + 1, b"\0") for x in (title, *lines, "", "", "", "")[:5])


def picture(path):
    w, h, px = read_indexed_png(str(path))
    if (w, h) != (160, 96) or max(map(max, px)) > 15:
        fail(f"{path}: not 160 x 96 in 16 colours")
    pal = bytearray(palette(path))
    pal[0:2] = struct.pack("<H", 0x20)  # black, not see-through
    return bytes(pal) + bytes(p * 17 for row in px for p in row)


def main():
    src, pics, out, scenes, header = map(Path, sys.argv[1:])
    text = re.sub(r"^#.*\n", "", src.read_text(), flags=re.M)
    blob, first, count, names, shown = [], [], [], [], []
    for part in re.split(r"^== ", text, flags=re.M)[1:]:
        head, _, body = part.partition("\n")
        name, _, title = (x.strip() for x in head.partition("|"))
        if name == "cast":
            pages = [page(name, "", [x.strip()]) for ln in body.split("\n") if ln.strip() for x in ln.partition(":")[2].split("|")]
            if len(pages) != 20:
                fail("cast: ten people, and two lines each")
        else:
            pages = [page(name, title, p.split("\n")) for p in re.split(r"\n\s*\n", body.strip())]
        if name.startswith("@"):
            shown.append(name[1:])
        names.append(name.strip("@").upper())
        first.append(len(blob))
        count.append(len(pages))
        blob += pages
    out.write_bytes(b"".join(blob))
    scenes.write_bytes(b"".join(picture(pics / f"{n}.png") for n in shown))
    header.write_text("\n".join([
        "/* Made by tools/story.py */",
        "enum {", *(f"    MOMENT_{n}," for n in names), "    MOMENTS", "};",
        "#define MOMENT_FIRST_INIT { " + ", ".join(map(str, first)) + " }",
        "#define MOMENT_PAGES_INIT { " + ", ".join(map(str, count)) + " }",
        "/* The pictures, in scenes.bin's order */",
        "enum {", *(f"    SCENE_{n.upper()}," for n in shown), "    SCENES", "};",
        "#define SCENE_MOMENT_INIT { " + ", ".join(f"MOMENT_{n.upper()}" for n in shown) + " }", ""]))


if __name__ == "__main__":
    main()
