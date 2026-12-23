"""Where each field of voyage_t is, read from src/game.h, so that tests can name them."""

import re
from pathlib import Path

SIZES = {"uint8_t": 1, "uint16_t": 2, "uint32_t": 4, "job_t": 14}
DIMS = {"PEOPLE": 11, "NUM_SPECIES": 6, "PT_NPORTS": 11, "GX_SECTORS": 64}


def layout():
    text = (Path(__file__).resolve().parent.parent / "src" / "game.h").read_text()
    end = text.index("} voyage_t;")
    body = re.sub(r"/\*.*?\*/", "", text[text.rindex("typedef struct {", 0, end):end], flags=re.S)
    at, fields = 0, {}
    for kind, name, dims in re.findall(r"(\w+_t)\s+(\w+)((?:\[\w+\])*);", body):
        n = SIZES[kind]
        for d in re.findall(r"\w+", dims):
            n *= DIMS.get(d) or int(d)
        fields[name] = (at, n)
        at += n
    return fields, at


FIELDS, SIZE = layout()


def offset(name):
    return FIELDS[name][0]
