#!/usr/bin/env python3
"""Run an emulator script against the built ROM, for a look at one thing. The tests are tests/run.py.

  tools/playtest.py SCRIPT.txt [--out DIR] [--save FILE] [--seed N] [--phi2 KHZ]
  tools/playtest.py docs         make the README's screenshots again, in docs/

Scripts name the program's variables (poke g_voy+19 5): the emulator reads their addresses from
the .sym beside the ROM. {out} in a script is the folder for screenshots. The save file is a new
one, or a copy of --save: never the .sav beside the ROM, which is the player's own.
"""

import argparse
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
BUILD = ROOT / "build" / "llvm-mos" / "release" / "RP_CosmicArc_II"
ROM = BUILD / "RP_CosmicArc_II.rp6502"
# The build puts the emulator beside the ROM.
EMU = BUILD / ("rp6502-emu.exe" if sys.platform == "win32" else "rp6502-emu")


def tap(key, frames=12):
    return f"press {key}\nrun 2\nrelease {key}\nrun {frames}\n"


# New voyage -> port -> sector -> warp -> chart -> close-up -> achievements
DOCS = ("run 20\nshot \"{out}/m1_title.png\"\n"
        + tap("z") + tap("z", 20) + "shot \"{out}/m5_vault.png\"\n" + tap("z") * 2 + tap("z", 20)
        + "shot \"{out}/m5_away.png\"\n" + tap("x", 20) + tap("x", 15)  # past the opening
        + "shot \"{out}/m4_port.png\"\n" + tap("e") * 3 + "shot \"{out}/m5_talk.png\"\n"
        + tap("x", 15) + "shot \"{out}/m4_sector.png\"\n" + tap("s", 5) + tap("z")
        + tap("e") + "shot \"{out}/m4_chart.png\"\n"
        + tap("e") + "shot \"{out}/m4_closeup.png\"\n"
        + tap("e") + "shot \"{out}/m4_achieve.png\"\n")
# The practice modes, from the title: wave 4's battle, and a planet
QUICK = "run 20\npoke title_sel {}\n" + tap("z", 0)
DOCS_SPACE = (QUICK.format(2) + "run 160\npoke s_wave 4\npoke s_raiders_left 2\npoke s_guns_left 2\npoke s_pirate_tm 1 0\n"
              + "press a\npress z\nrun 150\nrelease a\npress x\nrun 2\nrelease x\npress d\nrun 40\nrelease d\nrun 6\nshot \"{{out}}/m2_fighter.png\"\nrelease z\npress x\nrun 2\nrelease x\n"
              + "run 215\npress z\npress w\nrun 25\nshot \"{{out}}/m2_space.png\"\nrelease z\n").replace("{{", "{").replace("}}", "}")
DOCS_PLANET = QUICK.format(3) + "run 75\npress s\nrun 35\nrelease s\npress d\nrun 45\nrelease d\npress z\nrun 12\nshot \"{out}/m3_planet.png\"\n"


def main():
    ap = argparse.ArgumentParser(description="Run an emulator script against the built ROM.")
    ap.add_argument("script")
    ap.add_argument("--out")
    ap.add_argument("--save", help="start with a copy of this .sav")
    ap.add_argument("--seed", default="42")
    ap.add_argument("--phi2", help="6502 clock in kHz (default 8000)")
    args = ap.parse_args()
    if not ROM.exists() or not EMU.exists():
        sys.exit(f"{ROM} or its emulator is missing: build the llvm-mos/Release preset first")
    docs = args.script == "docs"
    texts = (DOCS, DOCS_SPACE, DOCS_PLANET) if docs else (Path(args.script).read_text(),)
    out = args.out or (ROOT / "docs" if docs else tempfile.gettempdir())
    Path(out).mkdir(parents=True, exist_ok=True)
    failed = 0
    for text in texts:
        with tempfile.TemporaryDirectory() as tmp:
            script, sav = Path(tmp) / "script.txt", Path(tmp) / "test.sav"
            script.write_text(text.replace("{out}", str(out)))
            if args.save:
                shutil.copyfile(args.save, sav)
            cmd = [str(EMU), str(ROM), "--mute", "--memseed", args.seed, "--save-file", str(sav), "--script", str(script)]
            if args.phi2:
                cmd += ["--phi2", args.phi2]
            failed |= subprocess.run(cmd).returncode
    sys.exit(failed)


if __name__ == "__main__":
    main()
