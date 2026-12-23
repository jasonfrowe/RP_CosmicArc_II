#!/usr/bin/env python3
"""Generate Cosmic Arc II's sound effects: PSG streams, and PCM samples.

An effect is one or two PSG voices, each a list of steps (step_t in src/sfx.c): so many
60 Hz frames with the channel's registers set one way and its pitch sliding. The big
moments are samples instead. After MegaGammaForce's gen_sfx.py, without numpy.

Writes:
  music/sfx.bin          the PSG streams, loaded at XRAM_SFX_DATA
  src/gen/sfx_ids.h      an id per effect, its lane and its voices' offsets
  music/pcm/<name>.wav   the samples, 22050 Hz mono, 16-bit: the build packs these (mkpcm.py),
                         so they can be edited or replaced. Existing ones are kept without --pcm.

Usage: python3 tools/gen_sfx.py [--pcm]
"""

import math
import random
import struct
import sys
import wave
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
RATE = 22050

SINE, SQUARE, SAW, TRI, NOISE = range(5)
RESTART = 0x80

# The PSG's tables: levels, and the ms that a full change of volume takes.
LEVEL = [256, 204, 168, 142, 120, 102, 86, 73, 61, 50, 40, 31, 22, 14, 7, 0]
ATTACK = [2, 8, 16, 24, 38, 56, 68, 80, 100, 250, 500, 800, 1000, 3000, 5000, 8000]
DECAY = [6, 24, 48, 72, 114, 168, 204, 240, 300, 750, 1500, 2400, 3000, 9000, 15000, 24000]


class Voice:
    """level and sustain: 0 loud to 15 silent. attack, decay, release: 0 fast to 15 slow."""

    def __init__(self, wave, level, attack=0, sustain=15, decay=8, release=3, duty=255, pan=0):
        self.regs = dict(wave=wave, level=level, attack=attack, sustain=sustain, decay=decay, release=release,
                         duty=duty, pan=pan)
        self.steps = []

    def to(self, hz, frames, end=None, new=False, **regs):
        """Hold hz for some frames, or slide to end over them. new starts a new note."""
        self.regs.update(regs)
        slide = round((end - hz) * 3 / frames) if end else 0
        self.steps.append((frames, slide, round(hz * 3), new or not self.steps, dict(self.regs)))
        return self

    def notes(self, freqs, frames):
        for f in freqs:
            self.to(f, frames, new=True)
        return self

    def louder(self, gain):
        """The same voice, its levels as near to gain times as loud as they go."""
        def level(n):
            return min(range(16), key=lambda i: abs(LEVEL[i] - LEVEL[n] * gain)) if n < 15 else 15
        v = Voice(**self.regs)
        v.steps = [(*s[:4], dict(s[4], level=level(s[4]["level"]), sustain=level(s[4]["sustain"]))) for s in self.steps]
        return v

    def stream(self):
        out = b""
        for frames, slide, freq, new, r in self.steps:
            assert 0 < frames < 128 and 0 <= freq + slide * frames < 65536 and -32768 <= slide < 32768
            out += struct.pack("<BhHBBBBB", frames | (RESTART if new else 0), slide, freq, r["duty"],
                               r["level"] << 4 | r["attack"], r["sustain"] << 4 | r["decay"],
                               r["wave"] << 4 | r["release"], (r["pan"] * 2 & 0xFE) | 1)
        return out + b"\0"

    def render(self):
        """What the PSG makes of it, near enough, at RATE."""
        rng, out, vol, phase, state = random.Random(1), [], 0.0, 0.0, "a"
        spf = RATE // 60
        tail = (0, 0, self.steps[-1][2], False, dict(self.steps[-1][4]))
        for frames, slide, freq, new, r in self.steps + [tail]:
            if new:
                state = "a"
            if frames == 0:
                state, frames = "r", DECAY[r["release"]] * 60 // 1000 + 1
            top, low, w, d = LEVEL[r["level"]], LEVEL[r["sustain"]], r["wave"], r["duty"] / 256
            up, down = 256000 / ATTACK[r["attack"]] / RATE, 256000 / DECAY[r["decay" if state != "r" else "release"]] / RATE
            for k in range(frames * spf):
                phase = (phase + (freq + slide * (k // spf)) / 3 / RATE) % 1
                if w == NOISE:
                    s = rng.uniform(-1, 1) if phase <= d else -1
                elif w == SQUARE:
                    s = 1 if phase <= d else -1
                elif w == SAW:
                    s = 1 - 2 * phase if phase <= d else -1
                elif abs(phase - 0.5) > d / 2:
                    s = -1
                else:
                    s = -math.cos(2 * math.pi * phase) if w == SINE else 1 - 4 * abs(phase - 0.5)
                out.append(s * vol / 256)
                if state == "a":
                    vol += up
                    if vol >= top:
                        vol, state = top, "d"
                else:
                    vol = max(vol - down, low if state == "d" else 0)
        return out


def add(*parts):
    """Lists of samples together, the shorter ones ending early."""
    out = [0.0] * max(map(len, parts))
    for p in parts:
        for i, v in enumerate(p):
            out[i] += v
    return out


def loudness(x):
    """The RMS of the loudest 50 ms."""
    n, best = RATE // 20, 0
    x = x + [0.0] * max(0, n - len(x))
    for i in range(0, len(x) - n + 1, n // 3):
        w = x[i:i + n]
        m = sum(w) / n
        best = max(best, sum((v - m) ** 2 for v in w) / n)
    return math.sqrt(best)


def matched(voices, target):
    """The voices as loud as target: between them their levels only say how they balance."""
    gain, best = 1.0, (1e9, voices)
    for _ in range(4):
        now = [v.louder(gain) for v in voices]
        got = loudness(add(*(v.render() for v in now))) * 32767 * 63 / 256
        best = min(best, (abs(got - target), now), key=lambda t: t[0])
        gain *= target / got
    return best[1]


# ---------------------------------------------------------------- the PSG's

def laser():
    """The Ark's bolt: a hard zap falling away."""
    return (Voice(SAW, 8, sustain=13, decay=5, release=5).to(1500, 6, 280),
            Voice(SQUARE, 11, sustain=14, decay=4, release=4, duty=70).to(2250, 4, 700))


def blaster():
    return (Voice(SQUARE, 9, sustain=14, decay=4, release=4, duty=90, pan=-16).to(1900, 4, 640),
            Voice(SQUARE, 9, sustain=14, decay=4, release=4, duty=60, pan=16).to(1925, 4, 600))


def launch():
    """Away: a rising whoosh."""
    return (Voice(TRI, 6, attack=3, sustain=9, decay=8, release=8).to(180, 14, 900),
            Voice(NOISE, 11, attack=8, sustain=12, decay=8, release=8).to(500, 14))


def beam():
    """The tractor beam: two tones that beat, up and down. Asked for again every 16 frames."""
    return (Voice(SINE, 8, attack=5, sustain=9, decay=8, release=6, pan=-30).to(340, 8, 520).to(520, 8, 340),
            Voice(TRI, 9, attack=5, sustain=10, decay=8, release=6, pan=30).to(347, 8, 531).to(531, 8, 347))


def dock():
    n = (523.25, 659.25, 783.99)
    return (Voice(TRI, 7, sustain=11, decay=6, release=8, pan=-16).notes(n, 4),
            Voice(SINE, 9, sustain=13, decay=6, release=8, pan=16).notes([f * 2 for f in n], 4))


def pickup():
    n = (587.33, 739.99, 880, 1174.66)
    return (Voice(TRI, 7, sustain=12, decay=6, release=8, pan=-20).notes(n, 3),
            Voice(SINE, 9, sustain=13, decay=5, release=8, pan=20).notes([f * 2 for f in n], 3))


def blip():
    return Voice(SINE, 9, sustain=13, decay=2, release=2).to(1046.5, 2),


def trade():
    """Coins: two bright notes."""
    return (Voice(SQUARE, 10, sustain=14, decay=6, release=7, duty=64).to(987.77, 3).to(1318.5, 10, new=True),
            Voice(SINE, 9, sustain=13, decay=7, release=7).to(1975.5, 3).to(2637, 10, new=True))


def deny():
    return (Voice(SQUARE, 9, sustain=12, decay=6, release=3, duty=110).to(155, 5).to(117, 8, new=True),
            Voice(SAW, 11, sustain=13, decay=6, release=3).to(156.5, 5).to(118.5, 8, new=True))


def fanfare():
    """Clear, or an achievement: a major run, and a held chord."""
    n = (523.25, 659.25, 783.99, 1046.5)
    a = Voice(TRI, 6, sustain=10, decay=6, release=6, pan=-20).notes(n, 5)
    b = Voice(SQUARE, 11, sustain=13, decay=6, release=6, duty=64, pan=20).notes([f / 2 for f in n], 5)
    a.to(1318.5, 34, new=True, sustain=11, decay=9, release=9)
    b.to(783.99, 34, new=True, sustain=13, decay=9, release=9)
    return a, b


def rock_hit():
    """Stone cracking."""
    return (Voice(NOISE, 7, sustain=15, decay=5, release=5).to(500, 6),
            Voice(SQUARE, 10, sustain=15, decay=4, release=4, duty=100).to(240, 5, 90))


def pshot():
    return Voice(SQUARE, 11, sustain=14, decay=5, release=4, duty=50).to(820, 6, 300),


def pulse():
    """The towers' pulse: a crackling discharge across the screen."""
    return (Voice(SAW, 7, sustain=11, decay=7, release=6).to(1300, 9, 160),
            Voice(NOISE, 10, sustain=14, decay=7, release=6).to(500, 9))


def ark_hit():
    """A heavy thud in the hull, and its ring."""
    return (Voice(TRI, 2, sustain=12, decay=7, release=8).to(150, 3, 95).to(95, 9, 45),
            Voice(SQUARE, 9, sustain=14, decay=7, release=7, duty=110).to(311, 12, 296))


def boom():
    """A crack of noise over a falling thump."""
    return (Voice(TRI, 2, sustain=11, decay=8, release=9).to(190, 3, 130).to(130, 15, 42),
            Voice(NOISE, 7, sustain=15, decay=8, release=8).to(500, 17))


# The lanes: two PSG voices each, and one lane's effects cut off no other's.
# Each effect with its loudness, near MegaGammaForce's.
PSG = [
    ("SHIP", ((laser, 1500), (blaster, 1500), (launch, 2200), (beam, 1300))),
    ("CHIME", ((dock, 2300), (pickup, 2400), (blip, 1000), (trade, 2200), (deny, 1800), (fanfare, 2600))),
    ("ENEMY", ((rock_hit, 1900), (pshot, 1300), (pulse, 2300))),
    ("BOOM", ((ark_hit, 2900), (boom, 3000))),
]


# ---------------------------------------------------------------- samples

def sweep(a, b, n, curve=1.0):
    """The phase of a tone going from a to b Hz over n samples."""
    out, p = [], 0.0
    for i in range(n):
        p += 2 * math.pi * a * (b / a) ** ((i / n) ** curve) / RATE
        out.append(p)
    return out


def lowpass(x, a, b):
    """Two poles, the cutoff going from a to b Hz."""
    out, p, q = [], 0.0, 0.0
    for i, v in enumerate(x):
        g = 1 - math.exp(-2 * math.pi * a * (b / a) ** (i / len(x)) / RATE)
        p += g * (v - p)
        q += g * (p - q)
        out.append(q)
    return out


def noise(n, seed):
    r = random.Random(seed)
    return [r.gauss(0, 1) for _ in range(n)]


def fall(i, tau):
    return math.exp(-i / RATE / tau)


def blast(secs, f0, f1, c0, c1, tau, seed):
    """An explosion: noise that darkens as it dies, over a falling thump."""
    n = int(secs * RATE)
    body = [v * fall(i, tau) / math.sqrt(c0 * (c1 / c0) ** (i / n)) for i, v in enumerate(lowpass(noise(n, seed), c0, c1))]
    top = max(map(abs, body))
    thump, crack = sweep(f0, f1, n, 0.5), noise(n, seed + 1)
    return [math.tanh(1.5 * (body[i] / top + 0.8 * math.sin(thump[i]) * fall(i, tau * 1.1) + 0.15 * crack[i] * fall(i, 0.012)))
            for i in range(n)]


def after(secs, gain, x):
    return [0.0] * int(secs * RATE) + [gain * v for v in x]


def ark_lost():
    """Three blasts running together into a long rumble."""
    return [math.tanh(v) for v in add(after(0, 0.7, blast(1.0, 160, 40, 5000, 200, 0.22, 31)),
                                      after(0.22, 0.8, blast(1.2, 140, 35, 5000, 150, 0.3, 41)),
                                      after(0.5, 1.2, blast(2.1, 110, 24, 6000, 80, 0.7, 51)))]


def ship_lost():
    """The shuttle or the fighter: a blast, and its engine falling away."""
    x = blast(1.3, 220, 30, 6000, 150, 0.33, 11)
    whine = [math.copysign(fall(i, 0.45), math.sin(p)) for i, p in enumerate(sweep(900, 50, len(x), 0.7))]
    return add(x, [0.35 * v for v in lowpass(whine, 3000, 200)])


def big_boom():
    """A gunship, or the storm's rock."""
    return blast(1.1, 130, 30, 4000, 120, 0.28, 21)


def klaxon():
    """The storm: a ship's horn, two harsh tones, twice."""
    tone, out = int(0.26 * RATE), []
    for hz in (466.16, 349.23) * 2:
        for i in range(tone):
            env = min(1, i / 200, (tone - i) / 500)
            out.append(env * math.tanh(2 * sum(math.sin(2 * math.pi * hz * d * m * i / RATE) / m
                                               for m in (1, 2, 3, 5) for d in (0.996, 1.004))))
    echo = [0.0] * int(0.09 * RATE) + [0.3 * v for v in out]
    return lowpass(add(out, echo), 3200, 3200)


def relic():
    """The Relic: a rush upward that opens into a shimmering chord."""
    up, n = int(0.5 * RATE), int(2.0 * RATE)
    rise = [sum(math.sin(m * p * d) / m for m in (1, 2, 3) for d in (0.995, 1.005)) for p in sweep(110, 880, up)]
    air = lowpass(noise(up, 3), 400, 6000)
    out = [(0.25 + 0.75 * i / up) * rise[i] * 0.3 + air[i] * i / up * 0.6 for i in range(up)]
    chord = [(f, d, 3 + k) for k, f in enumerate((440, 554.37, 659.25, 880, 1318.5, 1760)) for d in (0.997, 1.003)]
    for i in range(n - up):
        t = i / RATE
        out.append(0.2 * min(1, i / 60) * fall(i, 0.5)
                   * sum(math.sin(2 * math.pi * f * d * t) * (1 + 0.35 * math.sin(2 * math.pi * w * t)) for f, d, w in chord))
    return out


# In mkpcm.py's order (CMakeLists.txt); each with its loudness. The blasts first: sfx.c.
PCM = {"ark_lost": (ark_lost, 6500), "ship_lost": (ship_lost, 5200), "big_boom": (big_boom, 4200),
       "klaxon": (klaxon, 4000), "relic": (relic, 4200)}


def save(path, x):
    path.parent.mkdir(parents=True, exist_ok=True)
    with wave.open(str(path), "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(RATE)
        w.writeframes(b"".join(struct.pack("<h", round(max(-1, min(1, v)) * 32767)) for v in x))


def main():
    blob, rows = b"", []
    for lane, effects in PSG:
        for fn, target in effects:
            at = []
            for v in matched(fn(), target):
                at.append(len(blob))
                blob += v.stream()
            rows.append((fn.__name__.upper(), lane, at))
    (ROOT / "music" / "sfx.bin").write_bytes(blob)

    for name, (fn, target) in PCM.items():
        path = ROOT / "music" / "pcm" / f"{name}.wav"
        if path.exists() and "--pcm" not in sys.argv:
            continue
        x = fn()
        n, gain = int(0.05 * RATE), target / loudness(x) / 32767
        save(path, [v * gain * min(1, (len(x) - i) / n) for i, v in enumerate(x)])  # to silence, without a click

    h = ["/* Generated by tools/gen_sfx.py: do not edit by hand. */", "#ifndef SFX_IDS_H", "#define SFX_IDS_H", "",
         "enum {", "    /* On the PSG */"]
    h += [f"    SFX_{name}," for name, _, _ in rows]
    h += ["    /* Samples, in the order of pcm.bin (CMakeLists.txt) */", "    SFX_PCM,"]
    h += [f"    SFX_{name.upper()}{' = SFX_PCM' if i == 0 else ''}," for i, name in enumerate(PCM)]
    h += ["    SFX_COUNT", "};", "", f"#define SFX_BLOB_SIZE {len(blob)}", "", "/* Two PSG voices each */", "enum {"]
    h += [f"    LANE_{lane}," for lane, _ in PSG]
    h += ["    LANE_COUNT", "};", "", "#ifdef SFX_TABLES", "#define SFX_NO_VOICE 0xFFFF", "static const struct {",
          "    uint8_t lane;", "    uint16_t voice[2]; /* offsets in the blob */", "} sfx_table[SFX_PCM] = {"]
    h += [f"    {{LANE_{lane}, {{{at[0]}, {at[1] if len(at) > 1 else 'SFX_NO_VOICE'}}}}}, /* {name} */"
          for name, lane, at in rows]
    h += ["};", "#endif", "", "#endif /* SFX_IDS_H */", ""]
    (ROOT / "src" / "gen" / "sfx_ids.h").write_text("\n".join(h))
    print(f"{len(rows)} PSG effects, {len(blob)} bytes; {len(PCM)} samples")


if __name__ == "__main__":
    main()
