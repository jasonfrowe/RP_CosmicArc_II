"""Tests of the story: the opening, what each chapter waits for, Lady Zill's deals, and both endings."""

import shutil
import struct
from concurrent.futures import ThreadPoolExecutor

from jobs import ANSEL, JUNO, LEAVE, OMA, QUILL, SIX, TO_TALK, WREN, ZILL, Voyage, dock
from jobs import HERE
from rules import NEBULA, SPACE
from saves import DAT, HEAD, LOAD, MAP, PICK, Sav
from voyage import offset

PORT_MODE = 2
VAULT, AWAY, LAMP, BASKET, DRAWING_ROOM, NO_SCENE = range(6)
PG_TALK, PG_STORY = 0, 3
POOR, STRANGER, TRUSTED, FRIEND = 2, 8, 16, 26
ARK_BIT = 2  # in ach_more
LENS, END = 10, 12
NEW = "run 20\ntap z 10\ntap z 25\n"


def money(n):
    return "voy.credits " + " ".join(map(str, struct.pack("<I", n)))


def opening(rom, out):
    """Read through, and skipped at each place: docked at sector 1 either way, once, and saved."""
    from run import play
    done = f"expect pt_tab 0\nexpect pt_scene {NO_SCENE}\nexpect voy.sector 0\nexpect voy.story 0\nexpect voy.stardate 1 0\n"
    papers = f"expect g_mode {PORT_MODE}\nexpect pt_tab 3\nexpect page {PG_STORY}\n"
    read = (NEW + f"expect pt_scene {VAULT}\n" + "".join(f'shot "{{out}}/vault{i}.png"\ntap z 10\n' for i in range(3))
            + f"run 10\nexpect pt_scene {AWAY}\n" + "".join(f'shot "{{out}}/away{i}.png"\ntap z 10\n' for i in range(3)) + "run 20\n" + papers
            # nothing but on: no tabs, no leaving by the cursor
            + "tap e 5\ntap s 5\nexpect pt_tab 3\nexpect pt_sel 0\n"
            + "".join(f'expect moment_page {i}\nshot "{{out}}/papers{i}.png"\ntap z 10\n' for i in range(6)) + done + 'shot "{out}/port.png"\n')
    cases = {
        "read": read,
        "skip_vault": NEW + "tap x 25\n" + papers + "tap x 10\n" + done,
        "skip_away": NEW + "tap z 10\ntap z 10\ntap z 20\n" + f"expect pt_scene {AWAY}\ntap x 25\n" + papers + "tap z 10\ntap x 10\n" + done,
    }
    bad = []
    for name, script in cases.items():
        sav = out / f"{name}.sav"
        sav.unlink(missing_ok=True)
        bad += [f"{name}: {b}" for b in play(script, rom, out, sav)[0]]
        # loading it goes to the map: the opening's only for a new one
        bad += [f"{name}, loaded: {b}" for b in play(LOAD + PICK[0] + f"expect g_mode {MAP}\nexpect voy.stardate 1 0\n", rom, out, sav)[0]]
    return bad


def pages(n, name):
    return "".join(f'expect page {PG_STORY}\nexpect moment_page {i}\nshot "{{out}}/{name}{i}.png"\ntap z 10\n' for i in range(n))


def chapters(rom, out):
    """Every step in turn: not before what it waits for, then its pages, then the next."""
    v = Voyage(rom, out)
    if v.bad:
        return v.bad
    p = v.ports

    def nothing(who, *pokes):
        """Whoever it is has nothing of the story to say."""
        return dock(p[who], *pokes) + TO_TALK + f"expect page {PG_TALK}\n" + LEAVE

    def told(who, n, name, step, *pokes):
        return dock(p[who], *pokes) + 'tap e 5\nshot "{out}/next_' + name + '.png"\n' + "tap e 5\ntap e 8\n" + pages(n, name) + f"expect voy.story {step}\n"

    calm = "voy.job 0"
    s = nothing(OMA, calm, f"voy.stand+{OMA} {STRANGER}")
    s += told(OMA, 2, "ledger", 1, f"voy.stand+{OMA} {TRUSTED}") + LEAVE
    # Six's second waits for trust; with it, it follows at once
    s += told(SIX, 1, "six", 2, f"voy.stand+{SIX} {POOR}") + f"expect page {PG_TALK}\n" + LEAVE
    s += told(SIX, 2, "memory", 3, f"voy.stand+{SIX} {TRUSTED}") + LEAVE
    # half read: from its first page again the next time
    s += dock(p[ANSEL]) + TO_TALK + "tap z 10\nexpect moment_page 1\n" + LEAVE + "expect voy.story 3\n"
    s += told(ANSEL, 2, "ansel", 4) + LEAVE
    s += nothing(QUILL, f"voy.stand+{QUILL} {STRANGER}")
    s += told(QUILL, 2, "pairs", 5, f"voy.stand+{QUILL} {TRUSTED}", "voy.keep 1 1 1 1 0 2") + f"expect page {PG_TALK}\n" + LEAVE
    s += told(QUILL, 2, "five", 6, "voy.keep 1 1 1 1 1 0") + LEAVE
    s += nothing(WREN, f"voy.stand+{WREN} {POOR}")
    s += told(WREN, 2, "wren", 7, f"voy.stand+{WREN} {STRANGER}") + f"expect page {PG_TALK}\n" + LEAVE
    s += told(WREN, 2, "relic", 8, "voy.relic_state 1") + "expect voy.relic_state 1\n" + LEAVE
    s += nothing(ZILL, f"voy.stand+{ZILL} {POOR}", "voy.relic_state 1")
    s += told(ZILL, 2, "zill", 9, f"voy.stand+{ZILL} {STRANGER}") + f"expect showing 1\nexpect deal 1\n" + 'shot "{out}/deal.png"\n' + LEAVE
    s += f"poke voy.story {LENS}\n" + told(OMA, 1, "home", 11) + f"expect page {PG_TALK}\n"
    return v.play("chapters", s, story=0)[0]


def deals(rom, out):
    """The lens at each price, or not now; the Relic sold to her, and bought back; and sold at a port."""
    v = Voyage(rom, out)
    if v.bad:
        return v.bad
    p = v.ports

    def zill(stand, step=9, *pokes):
        return dock(p[ZILL], f"voy.story {step}", f"voy.stand+{ZILL} {stand}", "voy.keepsakes 0xFF 7", *pokes) + TO_TALK

    deal = f"expect page {PG_STORY}\nexpect showing 1\n"
    cases = {}
    for name, stand, price in (("stranger", STRANGER, 10000), ("trusted", TRUSTED, 5000), ("friend", FRIEND, 0)):
        s = zill(stand, 9, "voy.relic_state 0", money(max(price, 1) - 1)) + deal + f'shot "{{out}}/{name}.png"\n'
        if price:
            s += "tap z 10\nexpect voy.story 9\n" + deal + 'shot "{out}/poor.png"\n' + f"poke {money(price + 7)}\n"
        cases[name] = s + "tap z 10\n" + f"expect voy.story {LENS}\n" + pages(2, "lens_" + name) + f"expect voy.story {LENS}\nexpect {money(7 if price else 0)}\nexpect page 0\n"
    # not now: her ordinary work, until the next visit
    cases["refused"] = (zill(STRANGER, 9, "voy.relic_state 0") + deal + "tap s 5\ntap z 10\nexpect page 0\nexpect pt_sel 0\nexpect voy.story 9\n" + LEAVE
                        + zill(STRANGER) + deal)
    # selling her the Relic is asked twice, and moving away is no
    sell = zill(STRANGER, 9, "voy.relic_state 1", money(100)) + deal + "tap s 5\ntap z 10\nexpect sell_sure 1\nexpect pt_sel 1\n" + 'shot "{out}/sure.png"\n'
    cases["sold_to_her"] = (
        sell + "tap s 5\nexpect sell_sure 0\ntap w 5\nexpect voy.relic_state 1\ntap z 10\nexpect sell_sure 1\ntap z 25\n"
        + f"expect pt_scene {DRAWING_ROOM}\nexpect voy.relic_state 2\nexpect voy.relic_buyer 2\nexpect {money(10100)}\n"
        + 'shot "{out}/drawing_room0.png"\ntap x 10\ntap z 10\nshot "{out}/drawing_room1.png"\ntap z 20\n'
        + f"expect pt_scene {NO_SCENE}\nexpect pt_tab 0\nexpect voy.story 9\n" + 'shot "{out}/after.png"\n' + TO_TALK + deal + "expect deal 0\n"
        + 'shot "{out}/buy_back.png"\n' + f"tap z 10\nexpect voy.relic_state 2\npoke {money(15001)}\ntap z 10\nexpect voy.relic_state 1\nexpect {money(1)}\n"
        # and now the lens again
        + deal + "expect deal 1\n")
    # sold at a port: she has it, for 10000
    cases["sold_to_a_port"] = (
        dock(p[OMA], "voy.story 7", "voy.relic_state 1", "voy.ach_bits 0 0", money(0)) + "dump voy.ach_bits 2\n" + 'shot "{out}/trade.png"\n'
        + "tap s 5\ntap s 5\ntap s 5\ntap z 10\nexpect voy.relic_state 2\nexpect voy.relic_buyer 1\nexpect pt_sel 0\n" + f"expect {money(5000)}\n"
        + 'shot "{out}/sold.png"\ntap e 5\nshot "{out}/next_relic.png"\n' + LEAVE
        + zill(STRANGER, 7, money(10000)) + deal + 'expect deal 0\nshot "{out}/from_a_port.png"\ntap z 10\nexpect voy.relic_state 1\n' + f"expect {money(0)}\n")
    # 1.0's port took it, with no choice given: 5000. Not before the story asks for it
    cases["taken_by_1x"] = (zill(STRANGER, 6, "voy.relic_state 2", "voy.relic_buyer 0", money(5000)) + "expect page 0\n" + LEAVE
                            + zill(STRANGER, 7) + deal + f"tap z 10\nexpect voy.relic_state 1\nexpect {money(0)}\n")
    # in a temper she deals with nobody
    cases["temper"] = zill(POOR) + "expect page 0\n"
    bad = []
    with ThreadPoolExecutor(4) as pool:
        for name, (b, d) in zip(cases, pool.map(lambda c: v.play(c[0], c[1]), cases.items())):
            bad += [f"{name}: {x}" for x in b]
            if name == "sold_to_a_port" and not b and [0, 0] in [x for x in d if len(x) == 2]:
                bad.append("docking with the Relic didn't earn RELIC")
    return bad


def ending(rom, out):
    """Home with the lens, the lamp and six pairs: the Ark calls. Not with anything missing, and once."""
    v = Voyage(rom, out)
    if v.bad:
        return v.bad
    home = v.ports[OMA]
    ready = [f"voy.story {LENS}", "voy.relic_state 1", "voy.keep 2 2 2 2 2 2", "voy.ach_more 0", f"voy.stand+{QUILL} {TRUSTED}", f"voy.stand+{SIX} {POOR}"]
    no = f"expect pt_scene {NO_SCENE}\n" + LEAVE
    s = dock(home, *ready, "voy.keep 2 2 2 2 2 1") + no
    s += dock(home, "voy.keep 2 2 2 2 2 2", "voy.story 9") + no
    s += dock(home, f"voy.story {LENS}", "voy.relic_state 0") + no
    s += dock(v.ports[WREN], "voy.relic_state 1") + no
    s += dock(home) + f"expect pt_scene {LAMP}\n" + 'shot "{out}/lamp0.png"\ntap x 10\ntap z 10\nshot "{out}/lamp1.png"\ntap z 25\n'
    for i, who in enumerate([w for w in range(11) if w != ZILL] + [ZILL]):
        s += f'expect pt_tab 3\nexpect aboard {i}\nexpect who {who}\nshot "{{out}}/aboard{i:02}.png"\ntap x 5\ntap e 5\ntap z 10\n'
    s += f"run 15\nexpect pt_scene {BASKET}\nexpect voy.story {LENS}\n" + 'shot "{out}/basket0.png"\ntap z 10\nshot "{out}/basket1.png"\ntap z 25\n'
    s += (f"expect pt_scene {NO_SCENE}\nexpect pt_tab 0\nexpect who {OMA}\nexpect voy.story {END}\nexpect voy.relic_state 2\n"
          f"expect voy.ach_more {ARK_BIT}\n" + 'shot "{out}/home.png"\n' + LEAVE)
    s += dock(home) + no + dock(v.ports[ZILL], f"voy.stand+{ZILL} {TRUSTED}") + TO_TALK + "expect page 0\n" + LEAVE
    s += 'tap q 15\nshot "{out}/achievements.png"\n'
    bad = v.play("ending", s)[0]
    from run import play
    bad += play(LOAD + PICK[0] + f"expect voy.story {END}\nexpect voy.ach_more {ARK_BIT}\n", rom, out, out / "ending.sav")[0]
    return bad


def hunted(rom, out):
    """With the Relic aboard, wanted, and no lens, she sends pirates; not before, nor once the lens is had."""
    v = Voyage(rom, out)
    if v.bad:
        return v.bad
    sector = next(s for s in range(63, 0, -1) if v.kind[s] == NEBULA and v.tier[s] == 3)
    home, bad = v.ports[OMA], []

    def one(job):
        step, relic, n = job
        s = dock(home, f"voy.stand+{JUNO} 8", f"voy.story {step}", f"voy.relic_state {relic}", "voy.keep 0 0 0 0 0 0")
        b, d = v.play(f"hunt{step}{relic}_{n}", s + f"poke voy.sector {sector}\npoke rng_x {n * 53 & 255} {n * 91 & 255} {n + 1} 1\ntap x 25\ndump g_mode 1\n")
        return step, relic, b, not b and d[-1][0] == SPACE
    tries = 14
    met = {}
    with ThreadPoolExecutor(6) as pool:
        for step, relic, b, space in pool.map(one, [(s, r, n) for s, r in ((9, 1), (9, 0), (LENS, 1)) for n in range(tries)]):
            bad += b
            met[step, relic] = met.get((step, relic), 0) + space
    # an outer-rim nebula: always, with her; without, some get by
    if met[9, 1] != tries or met[9, 0] == tries or met[LENS, 1] == tries:
        bad.append(f"met, of {tries}: {met}")
    return bad


def version_3(rom, out):
    """A voyage saved before the story starts it; the Relic it delivered can be bought back."""
    from run import play
    sav = out / "v3.sav"
    shutil.copyfile(HERE / "voyages_3.sav", sav)
    was = Sav(sav).read(DAT)[HEAD:]
    bad, d = play(LOAD + PICK[0] + f"expect g_mode {MAP}\ndump g_voy {len(was)}\nexpect voy.story 0\nexpect voy.relic_buyer 0\nexpect voy.relic_state 2\n",
                  rom, out, sav)
    if len(was) != offset("story"):
        bad.append(f"a voyage of {len(was)} bytes, but the story's at {offset('story')}")
    if not bad and bytes(d[1]) != was:
        bad.append("not the voyage that was saved")
    if Sav(sav).read(DAT)[:5] != b"CA2V\5":
        bad.append("not converted")
    return bad


TESTS = {"opening": opening, "chapters": chapters, "deals": deals, "ending": ending, "hunted": hunted, "version_3": version_3}
