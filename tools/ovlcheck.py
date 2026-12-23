#!/usr/bin/env python3
"""Check the overlays, and print the room left. The build runs it after every link.

An overlay (src/overlay.ld) may use the resident program and itself, never another
overlay: not even a constant, which the linker can move there by merging two that are
equal. Resident code may call an overlay's entry points, listed here: main.c calls
them once set_mode() has loaded it. Reads the relocations that --emit-relocs keeps.

  tools/ovlcheck.py PROGRAM.elf
"""

import struct
import sys

ENTRIES = {
    ".ovlT": {"title_enter", "title_update"},
    ".ovlM": {"map_enter_tab", "map_update", "achieve_enter", "achieve_update"},
    ".ovlD": {"port_opening", "port_enter", "port_update"},
    ".ovlS": {"space_enter", "space_update", "escape_enter", "escape_update"},
    ".ovlP": {"planet_enter", "planet_update"},
}
SHT_SYMTAB, SHT_RELA, SHF_ALLOC, STT_OBJECT, STT_FUNC = 2, 4, 2, 1, 2


def cstr(blob, at):
    return blob[at:blob.index(b"\0", at)].decode()


def main():
    elf = open(sys.argv[1], "rb").read()
    if elf[:6] != b"\x7fELF\x01\x01":
        sys.exit("ovlcheck: not a 32-bit little-endian ELF file")
    shoff, = struct.unpack_from("<I", elf, 32)
    shentsize, shnum, shstrndx = struct.unpack_from("<HHH", elf, 46)
    secs = [struct.unpack_from("<10I", elf, shoff + i * shentsize) for i in range(shnum)]
    body = lambda s: elf[s[4]:s[4] + s[5]]
    names = [cstr(body(secs[shstrndx]), s[0]) for s in secs]

    # Most relocations name a section and an offset: find what is there.
    symtab = next(s for s in secs if s[1] == SHT_SYMTAB)
    strs, at = body(secs[symtab[6]]), {}
    for name, value, size, kind, other, shndx in struct.iter_unpack("<IIIBBH", body(symtab)):
        if shndx < shnum and names[shndx] in ENTRIES and kind & 15 in (STT_OBJECT, STT_FUNC):
            at.setdefault((names[shndx], value), set()).add(cstr(strs, name))

    bad, checked, used = set(), 0, set()
    for rel in secs:
        if rel[1] != SHT_RELA or not secs[rel[7]][2] & SHF_ALLOC:
            continue
        here, syms = names[rel[7]], body(secs[rel[6]])
        for offset, info, addend in struct.iter_unpack("<IIi", body(rel)):
            name, value, size, kind, other, shndx = struct.unpack_from("<IIIBBH", syms, (info >> 8) * 16)
            there = names[shndx] if shndx < shnum else ""
            checked += 1
            if there not in ENTRIES or there == here or cstr(strs, name).startswith("__"):
                continue
            what = at.get((there, value + addend), set())
            if here not in ENTRIES and what & ENTRIES[there]:
                used |= what
            elif here == ".rodata" and not what:
                pass  # the middle of a function: a switch's jump table, which only that function reads
            else:
                bad.add(f"{here} at {offset:#06x} uses {'/'.join(what) or hex(value + addend)} in {there}")
    if not checked:
        sys.exit("ovlcheck: no relocations: is --emit-relocs still in CMakeLists.txt?")
    missing = set().union(*ENTRIES.values()) - used
    if missing:
        bad.add(f"nothing calls {', '.join(sorted(missing))}: inlined? Entry points must be noinline")
    if bad:
        sys.exit("ovlcheck: " + "\novlcheck: ".join(sorted(bad)))

    size = {n: s[5] for n, s in zip(names, secs)}
    slot = max(size[o] for o in ENTRIES)
    start = min(s[3] for n, s in zip(names, secs) if n in ENTRIES)
    print("Overlays:", ", ".join(f"{o[4:]} {size[o]}" for o in ENTRIES))
    print(f"Resident {start - 0x200}, slot {slot}. Free above the 1 KB stack: {0xFF00 - 0x400 - start - slot} bytes")


if __name__ == "__main__":
    main()
