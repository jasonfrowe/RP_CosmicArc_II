"""Tests of the save files: 1.0's voyages, and saves that went wrong.

voyages_1x.sav was made by 1.0: slot 1 by the published V1.0 ROM (one warp), slot 2 by the
last build before 2.0 (well under way: see OLD), slot 3 saved, then erased."""

import json
import shutil
import struct
import zlib
from pathlib import Path

HERE = Path(__file__).resolve().parent
OLD_SIZE, HEAD = 219, 10
LOAD = "run 20\ntap z 20\n"                                    # the title to its slots
PICK = ["tap z 25\n", "tap s 5\ntap z 25\n", "tap s 5\ntap s 5\ntap z 25\n"]  # each slot there
MAP, TITLE = 1, 0
EMPTY, OK, DAMAGED, NEWER = range(4)


class Sav:
    """The files of a .sav, a FAT16 volume: enough to read, change and rename small ones."""

    def __init__(self, path):
        self.path, self.d = path, bytearray(path.read_bytes())
        sector, self.cluster, reserved, fats, root, _, _, fat = struct.unpack_from("<HBHBHHBH", self.d, 11)
        self.root = (reserved + fats * fat) * sector
        self.data = self.root + root * 32
        self.cluster *= sector
        self.n = root

    def entry(self, name):
        """name as in the directory: 'CA2_S0  DAT'"""
        for i in range(self.n):
            at = self.root + i * 32
            if at + 32 <= len(self.d) and self.d[at:at + 11] == name.encode() and self.d[at + 11] != 15:
                return at
        return None

    def where(self, name):
        first, size = struct.unpack_from("<HI", self.d, self.entry(name) + 26)
        return self.data + (first - 2) * self.cluster, size

    def read(self, name):
        if self.entry(name) is None:
            return None
        at, size = self.where(name)
        return bytes(self.d[at:at + size])

    def write(self, name, at, new):
        start = self.where(name)[0] + at
        self.d[start:start + len(new)] = new
        self.path.write_bytes(self.d)

    def resize(self, name, size):
        struct.pack_into("<I", self.d, self.entry(name) + 28, size)
        self.path.write_bytes(self.d)

    def rename(self, name, new):
        at = self.entry(name)
        self.d[at:at + 11] = new.encode()
        self.path.write_bytes(self.d)


DAT, NEW = "CA2_S0  DAT", "CA2_S0  NEW"


def start(out, name="old"):
    sav = out / f"{name}.sav"
    shutil.copyfile(HERE / "voyages_1x.sav", sav)
    return sav


def old_voyages(rom, out):
    """1.0's voyages show in the picker, load with their galaxy, and are converted."""
    from run import play
    sav = start(out)
    was = [Sav(sav).read(f"CA2_S{i}  DAT") for i in range(3)]
    bad, _ = play(LOAD + 'shot "{out}/slots.png"\nexpect slot_info 1\nexpect slot_info+9 1\nexpect slot_info+18 0\n',
                  rom, out, sav)
    if [Sav(sav).read(f"CA2_S{i}  DAT") for i in range(3)] != was:
        bad.append("looking at the slots changed them")
    for slot in (0, 1):
        for time in ("first", "second"):
            b, dumps = play(LOAD + PICK[slot] + f'expect g_mode {MAP}\ndump g_voy {OLD_SIZE + 1}\nexpect save_failed 0\n'
                            + f'shot "{{out}}/map{slot}.png"\n', rom, out, sav)
            bad += b
            if b:
                continue
            # galaxy_visit() marks what's in sight, which 1.0 had saved already
            if bytes(dumps[1][:OLD_SIZE]) != was[slot]:
                bad.append(f"slot {slot + 1}, {time} load: not the voyage 1.0 saved")
            if dumps[1][OLD_SIZE] != 1:
                bad.append(f"slot {slot + 1}: galaxy_gen is {dumps[1][OLD_SIZE]}")
            now = Sav(sav).read(f"CA2_S{slot}  DAT")
            if now[:5] != b"CA2V\5" or now[HEAD:HEAD + OLD_SIZE] != was[slot]:
                bad.append(f"slot {slot + 1}: not converted")
            if Sav(sav).read(f"CA2_S{slot}  NEW") is not None:
                bad.append(f"slot {slot + 1}: the new file is still there")
    # the erased one is a slot for a new voyage
    b, _ = play(LOAD + PICK[2] + "expect g_mode 2\nexpect voy.stardate 1 0\n", rom, out, sav)
    return bad + b


def old_galaxies(rom, out):
    """1.0's galaxies, by seed: galaxies_1x.json has the CRC-32 of g_gx as 1.0 made it."""
    from run import play
    bad, sav = [], out / "galaxy.sav"
    for seed, crc in json.loads((HERE / "galaxies_1x.json").read_text()).items():
        start(out, "galaxy")
        Sav(sav).write(DAT, 4, struct.pack("<I", int(seed, 16)))
        b, dumps = play(LOAD + PICK[0] + f"expect g_mode {MAP}\ndump g_gx 267\n", rom, out, sav)
        bad += b
        if not b and zlib.crc32(bytes(dumps[1])) != crc:
            bad.append(f"seed {seed}: another galaxy")
    return bad


def damaged_saves(rom, out):
    """A save cut short, damaged, or from a later version: never shown as empty, never loaded wrong."""
    from run import play
    good = start(out, "good")
    bad, _ = play(LOAD + PICK[0] + f"expect g_mode {MAP}\n", rom, out, good)  # converts it
    voyage = Sav(good).read(DAT)

    def case(name, change, status, kept=None):
        sav = out / f"{name}.sav"
        shutil.copyfile(good, sav)
        change(Sav(sav))
        b, _ = play(LOAD + f'shot "{{out}}/{name}.png"\nexpect slot_info {status}\n' + PICK[0]
                    + f"expect g_mode {MAP if status == OK else TITLE}\n", rom, out, sav)
        bad.extend(f"{name}: {x}" for x in b)
        if status == OK and Sav(sav).read(DAT) != voyage:
            bad.append(f"{name}: not recovered")

    case("stopped_before_rename", lambda s: s.rename(DAT, NEW), OK)
    case("bad_byte", lambda s: s.write(DAT, HEAD + 11, b"\xEE"), DAMAGED)
    case("too_short", lambda s: s.resize(DAT, 100), DAMAGED)
    case("later_version", lambda s: s.write(DAT, 4, b"\x63"), NEWER)

    # Slot 2's file as slot 1's new one: a save stopped while the old was damaged, then half written.
    def spare(s, size=None):
        s.write(DAT, HEAD + 11, b"\xEE")
        s.rename("CA2_S1  DAT", NEW)
        if size:
            s.resize(NEW, size)
    two = out / "good.sav"
    bad += play(LOAD + PICK[1] + f"expect g_mode {MAP}\n", rom, out, two)[0]
    voyage = Sav(two).read("CA2_S1  DAT")
    case("damaged_with_new", spare, OK)
    case("damaged_with_half_new", lambda s: spare(s, 90), DAMAGED)

    # A new file cut short beside a good save: the good one loads.
    voyage = Sav(two).read(DAT)

    def half(s):
        s.rename("CA2_S1  DAT", NEW)
        s.resize(NEW, 90)
    case("half_new", half, OK)

    # Erased: both files go, and it stays empty.
    sav = out / "erase.sav"
    shutil.copyfile(good, sav)
    Sav(sav).rename("CA2_S1  DAT", NEW)
    bad += play(LOAD + f"expect slot_info {OK}\ntap c 5\ntap z 10\nexpect slot_info {EMPTY}\n", rom, out, sav)[0]
    if Sav(sav).read(DAT) is not None or Sav(sav).read(NEW) is not None:
        bad.append("erase: a file is left")
    return bad


TESTS = {"old_voyages": old_voyages, "old_galaxies": old_galaxies, "damaged_saves": damaged_saves}
