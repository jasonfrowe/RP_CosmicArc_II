"""The text screens: drawn in time, never seen half drawn, and trades saved once the player pauses."""

import struct
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "tools"))
from png2bin import read_png  # noqa: E402
from saves import DAT, HEAD, Sav  # noqa: E402
from voyage import offset  # noqa: E402

PORT = "run 20\ntap z\ntap z 20\ntap x 20\ntap x 20\npoke voy.story 12\n"  # a new voyage, past the opening


def fresh(sav):
    """No save file, not even an earlier run's in the same --out"""
    sav.unlink(missing_ok=True)
    return sav


def in_time(rom, out):
    """No press in a port's menus makes a slow frame (the music slows with them)."""
    from run import play
    keys = {"trade": "zzzszz", "bio": "zczsz", "yard": "zzsz", "bank": "zzsz", "talk": "sw"}
    text = PORT
    for i, tab in enumerate(["trade", "bio", "yard", "talk", "bank"]):
        text += ("tap e 60\n" if i else "") + "".join(f"dump lag_frames 2\ntap {k} 20\ndump lag_frames 2\n" for k in keys[tab])
    bad, dumps = play(text, rom, out, fresh(out / "in_time.sav"))
    names = [f"{tab}: {k}" for tab in ["trade", "bio", "yard", "talk", "bank"] for k in keys[tab]]
    return bad + [f"{n}: a slow frame" for n, a, b in zip(names, dumps[::2], dumps[1::2]) if a != b]


def pixels(path):
    return read_png(path)[3]


def no_flash(rom, out):
    """A refused trade changes the message line alone, in every frame that is shown."""
    from run import play
    text = PORT + "poke voy.credits 0 0 0 0\ntap e\ntap q 30\nshot \"{out}/before.png\"\npress z\n"
    text += "".join(f"run 1\nshot \"{{out}}/f{i}.png\"\n" for i in range(8)) + "release z\n"
    bad, _ = play(text, rom, out, fresh(out / "no_flash.sav"))
    if bad:
        return bad
    was, changed = pixels(out / "before.png"), set()
    for i in range(8):
        now = pixels(out / f"f{i}.png")
        # Rows of text that differ anywhere inside the port's boxes (the stars beside the text twinkle)
        rows = {y * 30 // len(was) for y in range(len(was)) if now[y] != was[y]}
        changed |= rows - set(range(4, 5)) - {21, 27, 28, 29}
    return [] if changed == {24} else [f"text rows {sorted(changed)} changed, not 24 alone"]


def trades_shown(rom, out):
    """What a trade draws again leaves the screen as if all of it had been drawn."""
    from run import play
    bad = []
    for name, tab, keys in (("trade", 0, "zszszwz"), ("bio", 1, "zcz"), ("yard", 2, "zszsz"), ("bank", 4, "zszszszz")):
        text = PORT + "poke voy.credits 0x40 0x9C 0 0\npoke voy.energy 50\npoke voy.stasis 3 1 0 0 0 0\n"
        text += "poke voy.ore 2\npoke voy.org 1\ntap d\ntap a\n" + "tap e\n" * tab
        text += "".join(f"tap {k}\n" for k in keys) + "tap a\ntap d\nrun 60\nshot \"{out}/%s_whole.png\"\n" % name
        # The same, but looked at before leaving the tab
        part = text.replace("tap a\ntap d\nrun 60", "tap w\n" * keys.count("s") + "tap s\n" * keys.count("w") + "run 72")
        part = part.replace("_whole", "_part")
        for t, sav in ((text, "whole"), (part, "part")):
            bad += [f"{name}: {b}" for b in play(t, rom, out, fresh(out / f"{name}_{sav}.sav"))[0]]
        if bad:
            return bad
        a, b = pixels(out / f"{name}_whole.png"), pixels(out / f"{name}_part.png")
        n = len(a)
        rows = {y * 30 // n for y in range(n) if a[y] != b[y]}
        rows -= {4, 21, 22, 23, 24, 25, 26, 27, 28, 29}  # stars, and the message
        if rows:
            bad.append(f"{name}: rows {sorted(rows)} differ")
    return bad


def trade_saved(rom, out):
    """A trade is saved once no button's been pressed for a while, and at once on leaving."""
    from run import play
    sav, at = out / "trade.sav", HEAD + offset("credits")
    credits = lambda: struct.unpack_from("<I", Sav(sav).read(DAT), at)[0]
    bad = []
    for wait, saved in ((10, False), (60, True)):
        fresh(sav)
        b, dumps = play(PORT + "poke voy.energy 50\ntap e\ntap e 60\n" + f"tap z {wait}\ndump voy.credits 4\n", rom, out, sav)
        bad += b
        now = struct.unpack("<I", bytes(dumps[0]))[0]
        if now == 500:
            bad.append("nothing was bought")
        if (credits() == now) != saved:
            bad.append(f"{wait} frames after a trade: {credits()} saved, {now} aboard")
    fresh(sav)
    b, dumps = play(PORT + "poke voy.energy 50\ntap e\ntap e 60\ntap z 5\ntap x 20\ndump voy.credits 4\n", rom, out, sav)
    if credits() != struct.unpack("<I", bytes(dumps[0]))[0]:
        bad.append("left the port, and the trade wasn't saved")
    return bad + b


TESTS = {f.__name__: f for f in (in_time, no_flash, trades_shown, trade_saved)}
