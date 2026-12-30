#!/usr/bin/env python3
"""Run the tests: emulator scripts that check the game's variables.

  python3 tests/run.py               everything, eight at a time
  python3 tests/run.py modes         some of them; --list names them all
  python3 tests/run.py --rom FILE    another build's ROM, with its .sym and emulator beside it

A test is tests/<name>.txt, an emulator script with a few commands more:

  tap KEY [N]         press it, two frames, let go, and run N frames (default 10); pad:a is the gamepad's A
  expect NAME B...    the variable's bytes must be these; NAME may be voy.FIELD, a field of the voyage
  poke voy.FIELD B... set one
  expect exit N       the program must have ended, with that code
  moves NAME N F      its N bytes must change within F frames
  repeat N ... end    the lines between, N times

"save FILE" at the top starts it with a copy of that save file. {out} is the folder for
screenshots. Each run has a save file of its own. The tests of saves themselves, which edit
the save file between runs, are in saves.py, rules that need many tries in rules.py, and the people and
their jobs in jobs.py, the story in chapters.py, and the text screens in menus.py.
"""

import argparse
import re
import shutil
import subprocess
import sys
import tempfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "tools"))
import playtest  # noqa: E402
from voyage import offset  # noqa: E402


def variable(name):
    if not name.startswith("voy."):
        return name
    field, _, more = name[4:].partition("+")
    return f"g_voy+{offset(field) + int(more or 0)}"


def expand(lines):
    out, stack = [], []
    for ln in lines:
        ln = ln.strip()
        word, _, rest = ln.partition(" ")
        if not ln or ln.startswith("#"):
            continue
        if word == "repeat":
            stack.append((out, int(rest)))
            out = []
        elif word == "end":
            body, (out, n) = out, stack.pop()
            out += body * n
        elif word == "tap":
            key, _, n = rest.partition(" ")
            down, up = (f"pad 0 {w} {key[4:]}" if key.startswith("pad:") else f"{w} {key}" for w in ("press", "release"))
            out += [down, "run 2", up, f"run {n or 10}"]
        else:
            out.append(ln)
    return out


def compile_script(text):
    """The emulator's script, and what each of its dumps should show."""
    script, checks = [], []
    for ln in expand(text.splitlines()):
        word, *rest = ln.split()
        if ln.startswith("expect exit "):
            script.append(ln)
            continue
        if word in ("expect", "moves", "poke", "dump"):
            rest[0] = variable(rest[0])
        if word == "expect":
            want = [int(b, 0) for b in rest[1:]]
            script.append(f"dump {rest[0]} {len(want)}")
            checks.append((ln, want))
        elif word == "moves":
            script += [f"dump {rest[0]} {rest[1]}", f"run {rest[2]}", f"dump {rest[0]} {rest[1]}"]
            checks += [(ln, None), (ln, "moved")]
        elif word == "dump":
            script.append(" ".join([word, *rest]))
            checks.append((ln, None))
        elif word == "poke":
            script.append(" ".join([word, *rest]))
        else:
            script.append(ln)
    return "\n".join(script) + "\n", checks


def play(text, rom, out, sav, seed=3):
    """Run a script. Returns what went wrong, and the bytes of each dump and check."""
    script, checks = compile_script(text.replace("{out}", str(out)))
    path = out / f"{sav.stem}.txt"
    path.write_text(script)
    try:
        r = subprocess.run([str(rom.parent / playtest.EMU.name), str(rom), "--memseed", str(seed), "--mute",
                            "--save-file", str(sav), "--script", str(path)], capture_output=True, text=True, timeout=150)
    except subprocess.TimeoutExpired:
        return ["timed out"], []
    # A long dump goes over several lines: join them by the length asked for.
    got = [int(b, 16) for ln in r.stdout.splitlines() if re.fullmatch(r"([0-9A-F]{2} ?)+", ln.strip()) for b in ln.split()]
    sizes = [int(ln.split()[2], 0) for ln in script.splitlines() if ln.startswith("dump ")]
    bad = [] if r.returncode == 0 else [r.stderr.strip().split("\n")[0] or f"the emulator returned {r.returncode}"]
    if not bad and len(got) != sum(sizes):
        bad.append(f"{sum(sizes)} bytes asked for, but {len(got)} came")
    dumps = []
    for n in sizes:
        dumps.append(got[:n])
        got = got[n:]
    if not bad:
        for i, ((what, want), have) in enumerate(zip(checks, dumps)):
            if want == "moved" and have == dumps[i - 1]:
                bad.append(f"{what}: stands still")
            elif isinstance(want, list) and have != want:
                bad.append(f"{what}: is {' '.join(map(str, have))}")
    return bad, dumps


def script_test(path):
    def run(rom, out):
        text = path.read_text()
        save = re.search(r"^save (\S+)$", text, re.M)
        sav = out / "test.sav"
        sav.unlink(missing_ok=True)  # an earlier run's, in the same --out
        if save:
            shutil.copyfile(HERE / save[1], sav)
        return play(re.sub(r"^save .*$", "", text, flags=re.M), rom, out, sav)[0]
    return run


def main():
    import jobs
    import rules
    import saves
    import chapters
    import menus
    ap = argparse.ArgumentParser(description="Run the tests.")
    ap.add_argument("names", nargs="*", help="tests to run, by name (default: all)")
    ap.add_argument("--rom", type=Path, default=playtest.ROM)
    ap.add_argument("--out", type=Path, help="folder for scripts and screenshots (default: a new temporary one)")
    ap.add_argument("--jobs", type=int, default=8)
    ap.add_argument("--list", action="store_true")
    args = ap.parse_args()
    tests = {p.stem: script_test(p) for p in sorted(HERE.glob("*.txt"))} | saves.TESTS | rules.TESTS | jobs.TESTS | chapters.TESTS | menus.TESTS
    if args.list:
        print("\n".join(tests))
        return
    if set(args.names) - set(tests):
        sys.exit("no such test: see --list")
    if not args.rom.exists():
        sys.exit(f"{args.rom} is missing: build the llvm-mos/Release preset first")
    root = (args.out or Path(tempfile.mkdtemp(prefix="ca2-tests-"))).resolve()

    def run(name):
        out = root / name
        out.mkdir(parents=True, exist_ok=True)
        return name, tests[name](args.rom.resolve(), out)

    failed, names = 0, args.names or list(tests)
    with ThreadPoolExecutor(args.jobs) as pool:
        for name, bad in pool.map(run, names):
            print(f"{'FAIL' if bad else 'ok  '} {name}", *(f"       {b}" for b in bad[:4]), sep="\n", flush=True)
            failed += bool(bad)
    print(f"{len(names) - failed} of {len(names)} pass. Scripts and pictures: {root}")
    sys.exit(failed != 0)


if __name__ == "__main__":
    main()
