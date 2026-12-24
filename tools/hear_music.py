#!/usr/bin/env python3
"""Measures the music on an OPL2 emulator, and plays it into WAVs. Needs numpy, a C compiler, and Nuked OPL2 Lite.

  hear_music.py --measure            every instrument's loudness, into tools/music_levels.json
  hear_music.py [--out DIR] [songs]  WAVs, and how loud each part comes out; --mix only, for no parts

--opl2 DIR is Nuked OPL2 Lite's source: Furnace's copy, beside this repo's folder, if not given."""

import argparse
import json
import struct
import subprocess
import sys
import tempfile
import wave
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import gen_music as gm  # noqa: E402

RATE = 49716


def weight(freqs):
    """The ear's, about: A-weighting, but kinder to the bass, as music is played louder than it's defined for"""
    f2 = np.maximum(freqs, 1.0) ** 2
    a = 12194 ** 2 * f2 ** 2 / ((f2 + 20.6 ** 2) * np.sqrt((f2 + 107.7 ** 2) * (f2 + 737.9 ** 2)) * (f2 + 12194 ** 2))
    return (a * 1.2589) ** 0.6


def loudness(x, window=0.1):
    """dB of each window, weighted"""
    n = int(RATE * window)
    x = np.concatenate([np.zeros(n // 2), x, np.zeros(n)]) / 32768.0       # so that a window is centred on the start
    x = np.lib.stride_tricks.sliding_window_view(x, n)[:: n // 4]
    spec = np.fft.rfft(x * np.hanning(n), axis=1) * weight(np.fft.rfftfreq(n, 1 / RATE))
    return 10 * np.log10(np.sum(np.abs(spec) ** 2, axis=1) * 2 / (n * n * 0.375) + 1e-12)


def build(src, tmp):
    exe = Path(tmp) / "opl_render"
    subprocess.run(["cc", "-O2", "-w", f"-I{src}", "-o", exe, Path(__file__).with_name("opl_render.c"), src / "opl2.c", "-lm"],
                   check=True)
    return exe


def play(exe, tmp, files, secs, mask=0x1FF):
    args, outs = [], []
    for f in files:
        outs.append(Path(tmp) / f"{f.stem}_{mask:x}.raw")
        args += [str(f), str(outs[-1])]
    subprocess.run([exe, str(secs), f"{mask:x}", *args], check=True)
    return [np.fromfile(o, dtype="<i2").astype(float) for o in outs]


def one_note(patch, freqs, secs=0.45):
    """A VGM of one note, as the arranger would write it"""
    m, c = gm.MOD[0], gm.CAR[0]
    d = bytearray(b"\x5a\x01\x20")
    regs = [(0x20 + m, 0), (0x40 + m, 1), (0x60 + m, 2), (0x80 + m, 3), (0xE0 + m, 4),
            (0x20 + c, 5), (0x40 + c, 6), (0x60 + c, 7), (0x80 + c, 8), (0xE0 + c, 9), (0xC0, 10)]
    for r, i in regs:
        d += bytes((0x5A, r, patch[i]))
    for fr in freqs:
        f, b = gm.fnum(fr)
        d += bytes((0x5A, 0xA0, f & 255, 0x5A, 0xB0, 0x20 | b << 2 | f >> 8, 0x62))
    for _ in range(int(secs * 60)):
        d += b"\x62"
    head = bytearray(0x80)
    struct.pack_into("<I", head, 0x34, 0x4C)
    return bytes(head + d + b"\x66")


def measure(exe, tmp):
    out, files, keys = {}, [], []
    for name, patch in gm.INSTRUMENTS.items():
        out[name] = dict(crc=gm.crc(patch), db=[])
        for octave in range(7):
            keys.append((name, patch, (gm.hz(24 + 12 * octave),)))
    for name, (patch, fall, _) in gm.DRUMS.items():
        out[name] = dict(crc=gm.crc(patch + fall), db=[])
        keys.append((name, patch, fall))
    for i, (_, patch, fr) in enumerate(keys):
        files.append(Path(tmp) / f"n{i}.vgm")
        files[-1].write_bytes(one_note(patch, fr))
    for (name, _, _), x in zip(keys, play(exe, tmp, files, 0.45)):
        out[name]["db"].append(round(float(np.max(loudness(x))), 1))
    gm.LEVELS.write_text("{\n" + ",\n".join(f'  "{k}": {json.dumps(v)}' for k, v in out.items()) + "\n}\n")
    for k, v in out.items():
        print(f"{k:10}", v["db"])


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("songs", nargs="*")
    ap.add_argument("--measure", action="store_true")
    ap.add_argument("--mix", action="store_true")
    ap.add_argument("--out", type=Path)
    ap.add_argument("--opl2", type=Path, default=gm.ROOT.parents[1] / "furnace/extern/Nuked-OPL2-Lite")
    a = ap.parse_args()
    with tempfile.TemporaryDirectory() as tmp:
        exe = build(a.opl2, tmp)
        if a.measure:
            return measure(exe, tmp)
        songs = a.songs or list(gm.SONGS)
        parts = [("all", 0x1FF)] + ([] if a.mix else [("lead", 1), ("second", 2), ("bass", 4), ("pad", 0x38), ("arp", 0x40),
                                                      ("drums", 0x80), ("hats", 0x100)])

        def job(s):
            f = gm.ROOT / "music" / f"{s}.vgm"
            secs = struct.unpack_from("<I", f.read_bytes(), 0x18)[0] / 44100 + 2
            return [play(exe, tmp, [f], secs, m)[0] for _, m in parts]
        print(f"{'':9}{'peak':>6}" + "".join(f"{p:>8}" for p, _ in parts) + "   (dB, the loud half's average)")
        with ThreadPoolExecutor(4) as pool:
            for s, xs in zip(songs, pool.map(job, songs)):
                row = []
                for x in xs:
                    lv = np.sort(loudness(x))
                    row.append(10 * np.log10(np.mean(10 ** (lv[len(lv) // 2:] / 10))))
                print(f"{s:9}{np.max(np.abs(xs[0])) / 32768:6.2f}" + "".join(f"{r:8.1f}" for r in row))
                if a.out:
                    a.out.mkdir(parents=True, exist_ok=True)
                    with wave.open(str(a.out / f"{s}.wav"), "wb") as w:
                        w.setparams((1, 2, RATE, 0, "NONE", ""))
                        w.writeframes(xs[0].astype("<i2").tobytes())


if __name__ == "__main__":
    main()
