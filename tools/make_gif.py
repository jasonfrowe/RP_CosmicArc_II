#!/usr/bin/env python3
"""Make the showcase GIF for Discord and the README, with rp6502-emu and ffmpeg.

Output: docs/cosmic_arc_ii_showcase.gif, 640x480, 20 frames a second; Discord takes up to 10 MB.
The battle's moves were picked from many random plays, and the planet's timed to one creature, so a
change to the game's rules may spoil a scene: look at the result.
"""

import shutil
import subprocess
import tempfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
BUILD = ROOT / "build" / "llvm-mos" / "release" / "RP_CosmicArc_II"
ROM = BUILD / "RP_CosmicArc_II.rp6502"
EMU = BUILD / "rp6502-emu"
OUT = ROOT / "docs" / "cosmic_arc_ii_showcase.gif"
VOYAGES = ROOT / "tests" / "voyages_1x.sav"
STEP = 3  # game frames to one of the GIF's

# Wave 4, two raiders and then bombers: (keys, frames, launch the fighter first?)
BATTLE = [
    ("wd", 30, False), ("a", 24, False), ("wa", 9, False), ("sa", 9, False),
    ("wd", 30, False), ("a", 12, False), ("d", 30, False), ("sd", 24, False),
    ("d", 12, True), ("", 9, False), ("s", 24, False), ("d", 24, False),
    ("a", 9, False), ("sd", 18, False), ("sa", 9, False), ("s", 9, False),
    ("s", 9, False), ("wd", 9, False), ("", 30, False), ("sa", 12, False),
    ("s", 30, False), ("sd", 18, False), ("w", 12, False), ("sd", 18, False),
]


def tap(key, wait):
    return f"press {key}\nrun 2\nrelease {key}\nrun {wait}\n"


def film(frames):
    """Run, taking a picture every STEP frames"""
    return f"run {STEP}\nshot\n" * (frames // STEP)


def title():
    return "run 15\n" + film(48)


def battle():
    s = ("run 15\n" + tap("s", 4) + tap("z", 130)
         + "poke s_wave 4\npoke s_raiders_left 2\npoke s_guns_left 4\npoke s_pirate_tm 1 0\nrun 30\npress z\n")
    for keys, frames, launch in BATTLE:
        if launch:
            s += "press x\nrun 2\nrelease x\n"
        s += "".join(f"press {k}\n" for k in keys) + "poke g_voy+17 90\npoke s_pirate_tm 1 0\n"  # (its energy)
        s += film(frames) + "".join(f"release {k}\n" for k in keys)
    return s


def planet():
    """Down from the Ark, a WALKER up the beam, and home with it"""
    return ("run 15\n" + tap("s", 3) + tap("s", 3) + tap("z", 95)
            + "poke pulse_tm 0xFF 0x7F\npoke g_arena+128 1 0 0 1 0 0 250 0 42 2 180 0 0 0\nrun 12\n"
            + "press s\n" + film(21) + "press d\n" + film(30) + "release d\n" + film(12) + "release s\n" + film(6)
            + "press z\n" + film(60) + "release z\n" + film(3) + "press w\npress a\n" + film(27) + "release a\n" + film(66) + "release w\n" + film(24))


def world(kind, moves):
    """In orbit of another world, by way of a saved voyage"""
    return ("run 20\n" + tap("z", 20) + tap("z", 25) + f"poke g_voy+8 12\npoke g_gx+140 {2 | kind << 2}\n"
            + tap("q", 15) + tap("x", 15) + tap("z", 130) + "press s\nrun 40\n" + moves + "release s\n")


def toxis():
    return world(5, "press d\nrun 40\npoke pulse_tm 40 0\n" + film(60) + "release d\npress z\n" + film(30) + "release z\n")


def glacis():
    return world(2, "press a\nrun 40\npoke pulse_tm 30 0\n" + film(72) + "release a\n")


def voyage():
    """The opening's picture, someone at the port, and the trade"""
    return ("run 15\n" + tap("z", 12) + tap("s", 5) * 2 + tap("z", 40) + film(54) + tap("x", 25) + film(48) + tap("x", 25))


SCENES = [title, battle, planet, toxis, glacis, voyage]


def shoot(i, folder):
    """A scene's pictures, in a folder of its own; and never with the player's voyages, beside the ROM"""
    own = folder / f"{i}"
    own.mkdir()
    n, lines = 0, []
    for ln in SCENES[i]().splitlines():
        if ln == "shot":
            ln = f'shot "{own}/f_{n:04d}.png"'
            n += 1
        lines.append(ln)
    script, sav = own / "script.txt", own / "voyages.sav"
    script.write_text("\n".join(lines) + "\n")
    shutil.copyfile(VOYAGES, sav)
    seed = "77" if SCENES[i] is battle else "42"
    subprocess.run([str(EMU), str(ROM), "--mute", "--memseed", seed, "--save-file", str(sav), "--script", str(script)], check=True)
    return sorted(own.glob("f_*.png"))


def main():
    with tempfile.TemporaryDirectory() as tmp:
        tmp = Path(tmp)
        with ThreadPoolExecutor(4) as pool:
            shots = [p for scene in pool.map(lambda i: shoot(i, tmp), range(len(SCENES))) for p in scene]
        for n, p in enumerate(shots):
            p.rename(tmp / f"f_{n:04d}.png")
        big, pics = "scale=640:480:flags=neighbor", ["-framerate", str(60 // STEP), "-i", str(tmp / "f_%04d.png")]
        subprocess.run(["ffmpeg", "-loglevel", "error", "-y", *pics, "-lavfi",
                        f"{big},split[a][b];[a]palettegen=max_colors=256:stats_mode=full[p];[b][p]paletteuse=dither=none:diff_mode=rectangle",
                        "-loop", "0", str(OUT)], check=True)
    print(f"Created {OUT.relative_to(ROOT)}: {OUT.stat().st_size / 1e6:.2f} MB, {len(shots)} frames, {len(shots) * STEP / 60:.1f} s")


if __name__ == "__main__":
    main()
