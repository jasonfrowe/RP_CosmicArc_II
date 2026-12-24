#!/usr/bin/env python3
"""The music: arranges tools/songs.py for the nine channels of the OPL2, as looping VGMs in music/.

  python3 tools/gen_music.py            all of it (or name songs)
  tools/hear_music.py                   measures the instruments, and plays the songs into WAVs

Channels: 0 lead, 1 second voice, 2 bass, 3-5 the pad's three notes, 6 arpeggio, 7 kick, snare and toms,
8 hats and cymbals.

An FM patch's loudness has little to do with its volume register: it changes with the patch, and with the
note. So each instrument was measured on an emulator, at every octave (tools/music_levels.json), and MIX below
says how loud a part should *sound*. A changed instrument has to be measured again: this stops if it wasn't.
"""

import json
import struct
import sys
import zlib
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))
from songs import SONGS  # noqa: E402

LEVELS = ROOT / "tools" / "music_levels.json"
MOD = (0x00, 0x01, 0x02, 0x08, 0x09, 0x0A, 0x10, 0x11, 0x12)
CAR = tuple(m + 3 for m in MOD)
LEAD, SECOND, BASS, PAD, ARP, DRUM, HAT = 0, 1, 2, 3, 6, 7, 8

# How loud each part sounds, in dB. The whole is set by MASTER.
MASTER = -35.5
MIX = dict(lead=0, second=-7, bass=-1.5, pad=-13, arp=-9.5, drum=1.5, hat=-11)

# Modulator then carrier: flags and multiple, scaling and level, attack and decay, sustain and release, wave.
# Then feedback and connection.
INSTRUMENTS = dict(
    brass=(0x21, 0x1A, 0x92, 0x26, 0, 0x61, 0, 0x82, 0x27, 0, 0x0A),
    horn=(0x21, 0x20, 0x73, 0x36, 0, 0x61, 0, 0x73, 0x26, 0, 0x08),
    saw=(0x21, 0x17, 0xF3, 0x27, 0, 0x61, 0, 0xF3, 0x37, 0, 0x0C),
    reed=(0x22, 0x1E, 0x83, 0x26, 0, 0x61, 0, 0x73, 0x26, 0, 0x04),
    flute=(0x21, 0x2A, 0x74, 0x46, 0, 0x61, 0, 0x63, 0x26, 0, 0x04),
    vibes=(0x04, 0x26, 0xF5, 0xF5, 0, 0x81, 0, 0xF4, 0xF5, 0, 0x00),
    bell=(0x07, 0x24, 0xF4, 0xF4, 0, 0x01, 0, 0xF4, 0xF4, 0, 0x00),
    musicbox=(0x05, 0x26, 0xF6, 0xF5, 0, 0x02, 0, 0xF5, 0xF5, 0, 0x00),
    marimba=(0x04, 0x20, 0xF9, 0xF8, 0, 0x01, 0, 0xF6, 0xF6, 0, 0x00),
    epiano=(0x01, 0x1E, 0xF4, 0x56, 0, 0x01, 0, 0xF4, 0xF6, 0, 0x06),
    pluck=(0x03, 0x1A, 0xF6, 0xF6, 0, 0x01, 0, 0xF5, 0xF5, 0, 0x04),
    sequence=(0x01, 0x10, 0xF6, 0xF6, 0, 0x01, 0, 0xF5, 0xF6, 0, 0x0A),
    stab=(0x21, 0x18, 0xF6, 0x47, 0, 0x21, 0, 0xF5, 0x47, 0, 0x0A),
    strings=(0x61, 0x1E, 0x53, 0x25, 0, 0x61, 0, 0x53, 0x25, 0, 0x0A),
    glass=(0x62, 0x28, 0x43, 0x25, 0, 0xA1, 0, 0x53, 0x25, 0, 0x02),
    synbass=(0x21, 0x0E, 0xF4, 0x28, 0, 0x21, 0, 0xF4, 0x38, 0, 0x08),
    growl=(0x21, 0x0B, 0xF3, 0x28, 0, 0x21, 0, 0xF4, 0x38, 0, 0x0C),
    roundbass=(0x21, 0x17, 0xF5, 0x58, 0, 0x21, 0, 0xF4, 0x47, 0, 0x04),
)

# A drum: its patch, its note's fall (Hz, a frame each; the last stays), and its loudness beside the others
DRUMS = dict(
    K=((0x02, 0x06, 0xFA, 0xFA, 0, 0x01, 0, 0xF7, 0xF8, 0, 0x06), (240, 150, 95, 68, 55), 0),
    S=((0x0C, 0x02, 0xF8, 0xF8, 0, 0x02, 0, 0xF8, 0xF7, 0, 0x0E), (210, 180), -1),
    s=((0x0C, 0x02, 0xF8, 0xF8, 0, 0x02, 0, 0xF9, 0xF9, 0, 0x0E), (210, 180), -10),
    T=((0x01, 0x18, 0xF7, 0xF7, 0, 0x01, 0, 0xF7, 0xF7, 0, 0x06), (260, 220, 190, 170), -1),
    M=((0x01, 0x18, 0xF7, 0xF7, 0, 0x01, 0, 0xF7, 0xF7, 0, 0x06), (190, 160, 138, 122), -1),
    L=((0x01, 0x18, 0xF7, 0xF7, 0, 0x01, 0, 0xF6, 0xF7, 0, 0x06), (140, 115, 98, 84), 0),
    h=((0x0C, 0x00, 0xF8, 0xF8, 0, 0x07, 0, 0xFB, 0xFB, 0, 0x0E), (900,), 0),
    o=((0x0C, 0x00, 0xF6, 0xF6, 0, 0x07, 0, 0xF7, 0xF7, 0, 0x0E), (900,), 0),
    r=((0x0E, 0x10, 0xF6, 0xF6, 0, 0x07, 0, 0xF7, 0xF7, 0, 0x08), (620,), -1),
    C=((0x0C, 0x00, 0xF4, 0xF4, 0, 0x05, 0, 0xF5, 0xF5, 0, 0x0E), (780,), 5),
)

NAMES = {"C": 0, "C#": 1, "Db": 1, "D": 2, "D#": 3, "Eb": 3, "E": 4, "F": 5, "F#": 6, "Gb": 6, "G": 7,
         "G#": 8, "Ab": 8, "A": 9, "A#": 10, "Bb": 10, "B": 11}
QUALITIES = {"": (0, 4, 7), "m": (0, 3, 7), "7": (0, 4, 7, 10), "m7": (0, 3, 7, 10), "maj7": (0, 4, 7, 11),
             "sus4": (0, 5, 7)}


def crc(patch):
    return zlib.crc32(repr(patch).encode()) & 0xFFFF


def hz(note):
    return 440.0 * 2.0 ** ((note - 69) / 12)


def fnum(freq):
    for block in range(8):
        f = round(freq * 2 ** (20 - block) / 49716.0)
        if f < 1024:
            return f, block
    return 1023, 7


# --------------------------------------------------------------------------- the notation

def tune(text, up=0):
    """[(sixteenth, note, how many)]"""
    out, at = [], 0
    for tok in text.replace("|", " ").split():
        name, n = tok.split(":")
        if name != "r":
            out.append((at, 12 * (int(name[-1]) + 1) + NAMES[name[:-1]] + up, int(n)))
        at += int(n)
    return out


def check_tune(where, text, bars, bar):
    lens = [sum(int(t.split(":")[1]) for t in b.split()) for b in text.split("|")]
    if lens != [bar] * bars:
        sys.exit(f"{where}: bars of {lens}, not {bars} of {bar}")


def chord(name, up):
    """(the bass's pitch class, the chord's from its root up)"""
    name, _, low = name.partition("/")
    root = name[:2] if name[1:2] in ("#", "b") else name[:1]
    pcs = [(NAMES[root] + up + i) % 12 for i in QUALITIES[name[len(root):]]]
    return (NAMES[low] + up) % 12 if low else pcs[0], pcs


def pattern(p, k):
    """A part's pattern for bar k: the one, or the next of a list"""
    return p if isinstance(p, str) else p[k % len(p)]


def hits(p, k):
    """[(sixteenth, character, how many)]: a hit lasts through the - after it, or to the next one if none"""
    p = pattern(p, k)
    out = []
    for i, c in enumerate(p):
        if c not in ".-":
            n = 1
            while i + n < len(p) and p[i + n] == "-":
                n += 1
            out.append((i, c, n))
    return out


# --------------------------------------------------------------------------- the arranger

class Arranger:
    """Collects notes, by the frame, for each channel"""

    def __init__(self, name, song, levels):
        self.name, self.song, self.levels = name, song, levels
        self.bar = song.get("bar", 16)
        speed = song["speed"]
        self.pair = speed if isinstance(speed, tuple) else (speed, speed)
        self.notes = []           # (frame, end, channel, instrument or drum, note, dB)
        self.voicing = None
        self.marks = []           # each section's first frame

    def frame(self, sixteenth):
        a, b = self.pair
        return sixteenth // 2 * (a + b) + sixteenth % 2 * a

    def add(self, at, n, ch, ins, note, db):
        self.notes.append((self.frame(at), self.frame(at + n), ch, ins, note, db))

    def chords(self, sec, up):
        out = []
        for b in sec["chords"].split("|"):
            both = [chord(c, up) for c in b.split()]
            out.append([both[i * len(both) // self.bar] for i in range(self.bar)])
        return out

    def voice(self, pcs):
        """Three notes of the chord, near the last three, so that the pad moves smoothly"""
        if len(pcs) == 4:
            pcs = pcs[1:]                      # the bass has the root
        best = None
        for inv in range(3):
            order = pcs[inv:] + pcs[:inv]
            for octave in (48, 60):
                v = [octave + order[0]]
                for pc in order[1:]:
                    v.append(v[-1] + 1 + (pc - v[-1] - 1) % 12)
                if v[0] < 52 or v[-1] > 76:
                    continue
                cost = sum(abs(a - b) for a, b in zip(v, self.voicing or (57, 62, 65)))
                if best is None or cost < best[0]:
                    best = (cost, v)
        self.voicing = best[1]
        return best[1]

    def section(self, sec, start):
        where, bar = f"{self.name}, section {len(self.marks)}", self.bar
        up = sec.get("up", 0)
        ins = {**self.song["ins"], **sec.get("ins", {})}
        mix = {k: v + sec.get("mix", {}).get(k, 0) for k, v in MIX.items()}
        chords = self.chords(sec, up)
        nbars = len(chords)
        at = lambda i: chords[min(i, nbars * bar - 1) // bar][min(i, nbars * bar - 1) % bar]

        lead = tune(sec["lead"], up) if sec.get("lead") else []
        if lead:
            check_tune(where + ", lead", sec["lead"], nbars, bar)
        for i, n, d in lead:
            self.add(start + i, d, LEAD, ins["lead"], n, mix["lead"] + (0 if i % 4 == 0 else -1.5))

        second = sec.get("second")
        if second == "echo":
            for i, n, d in lead:
                self.add(start + i + 3, d, SECOND, ins["second"], n, mix["second"] - 3)
        elif second == "harmony":
            for i, n, d in lead:
                under = next(m for m in range(n - 3, n - 15, -1) if m % 12 in at(i)[1])
                self.add(start + i, d, SECOND, ins["second"], under, mix["second"])
        elif second:
            check_tune(where + ", second", second, nbars, bar)
            for i, n, d in tune(second, up):
                self.add(start + i, d, SECOND, ins["second"], n, mix["second"] + 1)

        for b in range(nbars):
            t = b * bar
            for i, c, d in hits(sec["bass"], b):
                low, pcs = at(t + i)
                root = 28 + (low - 28) % 12                        # E1 to D#2
                nxt = 28 + (at(t + bar)[0] - 28) % 12
                n = {"R": root, "O": root + 12, "5": root + 7, "3": root + (pcs[1] - low) % 12, "a": nxt - 1}[c]
                if c == "5" and (n % 12) not in pcs:
                    n = root + 12
                if c == "a" and nxt == root:
                    n = root + 7
                self.add(start + t + i, d, BASS, ins["bass"], n, mix["bass"] + (0 if i % 4 == 0 else -1.5))
            for i, c, d in hits(sec["arp"], b):
                low, pcs = at(t + i)
                ladder = [n for n in range(60, 96) if n % 12 in pcs]
                self.add(start + t + i, max(d, 2), ARP, ins["arp"], ladder[int(c)], mix["arp"] + (0, -3, -1.5, -3)[i % 4])
            prev = None
            for i, c, d in hits(sec["pad"], b):
                cuts = [i] + [j for j in range(i + 1, i + d) if at(t + j) != at(t + j - 1)] + [i + d]
                for x, y in zip(cuts, cuts[1:]):
                    if at(t + x) != prev:
                        prev = at(t + x)
                        self.voice(prev[1])
                    for v, n in enumerate(self.voicing):
                        self.add(start + t + x, y - x, PAD + v, ins["pad"], n, mix["pad"])
            kit = sec["fill"] if b == nbars - 1 and "fill" in sec else sec["kit"]
            for i, c, d in hits(kit[0], 0):
                self.add(start + t + i, 1, DRUM, c, None, mix["drum"])
            for i, c, d in hits(kit[1], 0):
                if b == 0 and i == 0 and "K" in kit[0]:
                    c = "C"                                        # a section opens with a crash
                self.add(start + t + i, 1, HAT, c, None, mix["hat"] + (0 if i % 4 == 0 else -2.5 if i % 2 == 0 else -5))
        self.marks.append(self.frame(start))
        return start + nbars * bar

    # ----------------------------------------------------------------------- the registers

    def level(self, ins, note, db):
        """The carrier's level register, for it to sound this loud"""
        m = self.levels[ins]
        if note is None:
            at = m["db"][0]
        else:
            x = min(max((note - 24) / 12, 0), len(m["db"]) - 1.001)
            at = m["db"][int(x)] + (m["db"][int(x) + 1] - m["db"][int(x)]) * (x % 1)
        return min(63, max(0, round((at - MASTER - db) / 0.75)))

    def writes(self, end):
        """{frame: [(register, value)]}. An echo that runs past the end is heard at the loop."""
        at = {}

        def put(frame, order, *regs):
            at.setdefault(frame % end if frame >= end else frame, []).append((order, regs))
        by_ch = {}
        for n in sorted(self.notes, key=lambda n: n[0]):
            by_ch.setdefault(n[2], []).append(n)
        for ch, notes in by_ch.items():
            for k, (f0, f1, _, ins, note, db) in enumerate(notes):
                nxt = notes[k + 1][0] if k + 1 < len(notes) else end + 999
                drum = note is None
                patch, fall, rel = DRUMS[ins] if drum else (INSTRUMENTS[ins], None, 0)
                m, c = MOD[ch], CAR[ch]
                tl = self.level(ins, note, db + rel)
                f, b = fnum(fall[0] if drum else hz(note) * (1.0015 if ch == SECOND else 1))
                put(f0, 1, (0xB0 + ch, 0), (0x20 + m, patch[0]), (0x40 + m, patch[1]), (0x60 + m, patch[2]),
                    (0x80 + m, patch[3]), (0xE0 + m, patch[4]), (0x20 + c, patch[5]), (0x40 + c, tl),
                    (0x60 + c, patch[7]), (0x80 + c, patch[8]), (0xE0 + c, patch[9]), (0xC0 + ch, patch[10]),
                    (0xA0 + ch, f & 255), (0xB0 + ch, 0x20 | b << 2 | f >> 8))
                if drum:
                    for j, fr in enumerate(fall[1:], 1):
                        if f0 + j < nxt:
                            f, b = fnum(fr)
                            put(f0 + j, 1, (0xA0 + ch, f & 255), (0xB0 + ch, 0x20 | b << 2 | f >> 8))
                # let go a frame early, or the next note has no attack
                off = min(f1, nxt) - 1 if not drum else min(f0 + 24, nxt - 1)
                if off > f0:
                    put(off, 0, (0xB0 + ch, (b << 2 | f >> 8)))
        return {f: [r for _, regs in sorted(w, key=lambda w: w[0]) for r in regs] for f, w in at.items()}

    def vgm(self):
        at = 0
        for sec in self.song["sections"]:
            at = self.section(sec, at)
        end, loop_frame = self.frame(at), self.marks[self.song["loop"]]
        data, have, loop, wait = bytearray(), {}, 0, 0

        def flush():
            nonlocal wait
            while wait:
                n = min(wait, 65535 // 735)
                data.extend(b"\x62" if n == 1 else b"\x61" + struct.pack("<H", 735 * n))
                wait -= n
        writes = self.writes(end)
        for frame in range(end):
            if frame == loop_frame:
                flush()
                have, loop = {}, len(data)
            for reg, val in ([(0x01, 0x20), (0xBD, 0)] if frame == loop_frame or not frame else []) + writes.get(frame, []):
                # only what changes; but a key let go and pressed again is two writes
                if have.get(reg) != val:
                    flush()
                    have[reg] = val
                    data += bytes((0x5A, reg, val))
            wait += 1
        flush()
        data.append(0x66)
        head = bytearray(0x80)
        head[:4] = b"Vgm "
        for off, v in ((0x04, 0x80 + len(data) - 4), (0x08, 0x151), (0x18, end * 735), (0x1C, 0x80 + loop - 0x1C),
                       (0x20, (end - loop_frame) * 735), (0x24, 60), (0x34, 0x80 - 0x34), (0x50, 3579545)):
            struct.pack_into("<I", head, off, v)
        return bytes(head + data), end, max(len(w) for w in writes.values())

    def clashes(self):
        """Long notes of a tune, a semitone from the chord under them: a wrong note, or meant?"""
        out = []
        at = 0
        for s, sec in enumerate(self.song["sections"]):
            ch = self.chords(sec, 0)
            for part in ("lead", "second"):
                if (sec.get(part) or "echo") in ("echo", "harmony"):
                    continue
                for i, n, d in tune(sec[part]):
                    pcs = ch[i // self.bar][i % self.bar][1]
                    if d >= 4 and n % 12 not in pcs and ((n - 1) % 12 in pcs or (n + 1) % 12 in pcs):
                        out.append(f"{part} section {s} bar {i // self.bar + 1}: note {n % 12} for {d} over {pcs}")
        return out


def read_levels():
    levels = json.loads(LEVELS.read_text())
    for name, patch in [*INSTRUMENTS.items()] + [(k, v[0] + v[1]) for k, v in DRUMS.items()]:
        if levels.get(name, {}).get("crc") != crc(patch):
            sys.exit(f"{name} has changed since it was measured: run tools/hear_music.py --measure")
    return levels


def main():
    levels = read_levels()
    for name in sys.argv[1:] or SONGS:
        a = Arranger(name, SONGS[name], levels)
        data, end, most = a.vgm()
        (ROOT / "music" / f"{name}.vgm").write_bytes(data)
        print(f"music/{name}.vgm: {end / 60:.0f} s, {len(data)} bytes, at most {most} notes' writes in a frame")
        for c in a.clashes():
            print("   ", c)


if __name__ == "__main__":
    main()
