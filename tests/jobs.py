"""Tests of the people at the starports: their offers against the rules worked out here, and what
jobs, amends, favours and keepsakes do."""

import shutil
import struct
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from rules import GX_SIZE, NEBULA, PLANETS, PORT, SPACE, converted, level
from saves import DAT, HEAD, LOAD, MAP, PICK, Sav
from voyage import SIZE, offset

HERE = Path(__file__).resolve().parent
PORT_MODE, TALK = 2, 3
OMA, PELL, QUILL, ZILL, SIX, VANE, ANSEL, JUNO, DUVAL, MARROW, WREN = range(11)
EVIL = (ZILL, JUNO, DUVAL, MARROW)
SPEC, PARCEL, HUNT, GIVE, FREE, HARD = 1, 2, 3, 4, 0x40, 0x80
KINDS = [0, 1, 2, 2, 3]             # by level: the first of a planet's three
JOB = struct.Struct("<BBHBHBB5B")   # job_t
STEPS = [(0, -1), (1, -1), (1, 0), (1, 1), (0, 1), (-1, 1), (-1, 0), (-1, -1)]
LEAVE, TO_TALK = "tap x 25\n", "tap e 5\ntap e 5\ntap e 8\nexpect pt_tab 3\n"


def dock(sector, *pokes):
    """From the map: to a sector's port. The map builds its menu on entry."""
    return "".join(f"poke {p}\n" for p in pokes) + (f"poke voy.sector {sector}\ntap q 10\ntap x 10\ntap z 30\n"
                                                   f"expect g_mode {PORT_MODE}\n")


class Voyage:
    """A saved voyage to start from, and its galaxy."""

    def __init__(self, rom, out):
        from run import play
        self.rom, self.out = rom, out
        self.bad, self.base = converted(rom, out)
        if not self.bad:
            _, d = play(LOAD + PICK[0] + f"dump g_gx {GX_SIZE}\ndump g_voy {SIZE}\n", rom, out, self.base)
            self.gx, self.seed = d[0], d[1][4:8]
            self.kind = [i & 3 for i in self.gx[128:192]]
            self.tier = [i >> 6 for i in self.gx[128:192]]
            self.ports = [s for s in range(64) if self.kind[s] == PORT]
            self.cell = {c: s for s, c in enumerate(self.gx[64:128])}

    def play(self, name, script, story=12):
        from run import play
        sav = self.out / f"{name}.sav"
        shutil.copyfile(self.base, sav)
        # sector 1's port is Oma's; Juno's favour, so that nobody waits outside any port
        # and the story done with, for they'd talk of it first
        return play(LOAD + PICK[0] + f"poke voy.stand+{JUNO} 14\npoke voy.story {story}\n" + script, self.rom, self.out, sav)

    def ways(self, start):
        dist, todo = {start: 0}, [start]
        for s in todo:
            for d, (dx, dy) in enumerate(STEPS):
                to = self.cell.get(self.gx[64 + s] + dy * 16 + dx)
                if self.gx[s] >> d & 1 and to is not None and to not in dist:
                    dist[to] = dist[s] + 1
                    todo.append(to)
        return dist


def offers(rom, out):
    """What everyone offers, by standing and stardate: what's asked, by when, and for how much."""
    v = Voyage(rom, out)
    if v.bad:
        return v.bad
    away = {s: v.ways(s) for s in range(64)}
    seen = {}

    def one(who):
        s, script, visits = v.ports[who], "", []
        for stand in (8, 16, 16, 26, 2, 2):
            for _ in range(3):
                day = 20 + 13 * len(visits)
                visits.append((stand, day))
                script += dock(s, f"voy.stand+{who} {stand}", f"voy.stardate {day & 255} {day >> 8}", "voy.shut 0 0",
                               "voy.stand+7 14" if who != JUNO else "voy.sector 0")
                # and again on the same visit, after leaving: the same offer
                script += f"dump offer 14\n{'' if who == JUNO else LEAVE + dock(s)}dump offer 14\n"
                script += LEAVE if who != JUNO else f"poke voy.stand+7 14\n{LEAVE}"
        return who, visits, *v.play(f"offers{who}", script)

    def check(who, visits, b, d):
        bad = list(b)
        if b:
            return bad
        jobs = [x for x in d if len(x) == JOB.size]
        s, last = v.ports[who], set()
        for (stand, day), a, again in zip(visits, jobs[::2], jobs[1::2]):
            st, owner, due, time, pay, dst, size, *want = JOB.unpack(bytes(a))
            where = f"person {who}, standing {stand}, day {day}: {st:#x} {time} ${pay} to {dst + 1}, {size} holds, {want}"

            def ok(yes, what):
                if not yes:
                    bad.append(f"{where}: {what}")
            ok(a == again, "another offer on the same visit")
            ok(owner == who and due == 0, "whose?")
            kind, free, hard = st & 7, bool(st & FREE), bool(st & HARD)
            ok(free == (stand < 4), "amends")
            ok(not hard or stand >= 14, "hard, for a stranger")
            seen.setdefault(who, set()).add((kind, free, hard))
            extra = 1.5 if who in EVIL else 1
            if stand >= 24:
                extra *= 1.25
            if kind == PARCEL:
                way = away[s].get(dst)
                ok(dst in v.ports and way, "no port there")
                near = [p for p in v.ports if 2 <= away[s].get(p, 99) <= 8]
                ok(v.ports.index(dst) >= 8 if hard else (dst in near or not near), "too far, or not far enough")
                ok(size == 4 if hard else size in (2, 3), "size")
                ok(time == 2 * way + 4 + 3 * (who == PELL and stand >= 14), "time")  # his favour
                ok(abs(pay - (0 if free else (50 + 40 * way + 30 * size) * extra)) < 3, "pay")
                ok(sum(want) == 0, "creatures too")
            elif kind == SPEC:
                n = sum(want)
                asked = {k for k in range(5) if want[k]}
                ok(want == [2 * (k in asked) for k in range(5)] and asked <= set(range(5)) and n == 2 if free else
                   (n == 3 == len(asked) and 0 not in asked) if hard else (n in (2, 3) and len(asked) < 3), "how many")
                ok(not asked <= last, f"nothing new since {last}")
                last = asked
                far = 0
                for k in asked:
                    homes = [p for p in range(64) if v.kind[p] == PLANETS and p in away[s]
                             and KINDS[level(v.gx, p) - 1] <= k < KINDS[level(v.gx, p) - 1] + 3]
                    near = min(away[s][p] for p in homes)
                    ok(near <= 8 or hard, f"kind {k} is {near} warps off")
                    far = max(far, *(near + away[p][s] for p in homes if away[s][p] == near))
                # (of several planets as near, the game takes one)
                ok(10 + 4 * n < time <= 10 + 4 * n + 2 * far, f"time: {far} there and back")
                ok(abs(pay - (0 if free else sum((30 + 8 * k) * (2 + v.tier[s]) * want[k] for k in asked) * extra)) < 3, "pay")
                ok(dst == s and size == 0, "to where?")
            else:
                ok(free and kind in (HUNT, GIVE), "what?")
                ok(time == (5, 6, 8, 9)[v.tier[s]] if kind == HUNT else pay == (1000, 1500, 2000, 3000)[v.tier[s]], "how much")
        return bad

    bad = []
    with ThreadPoolExecutor(6) as pool:
        for r in pool.map(one, [w for w in range(11)]):
            bad += check(*r)
    kinds = {OMA: {PARCEL}, PELL: {PARCEL}, QUILL: {SPEC}, ZILL: {SPEC}, SIX: {PARCEL}, VANE: {PARCEL},
             ANSEL: {SPEC, PARCEL}, JUNO: {PARCEL}, DUVAL: {SPEC}, MARROW: {SPEC, PARCEL}, WREN: {SPEC}}
    for who, got in seen.items():
        if {k for k, free, _ in got if not free} - kinds[who]:
            bad.append(f"person {who} offers {got}")
    every = set().union(*seen.values())
    for want in ((SPEC, False, True), (PARCEL, False, True), (SPEC, True, False), (PARCEL, True, False), (HUNT, True, False),
                 (GIVE, True, False)):
        if not bad and want not in every:
            bad.append(f"never offered: {want}")
    return bad


def job(st, who, due=0, time=9, pay=0, dst=0, size=0, want=(0,) * 5):
    return "voy.job " + " ".join(map(str, JOB.pack(st, who, due, time, pay, dst, size, *want)))


def stands(**changed):
    """The 11 standings, all strangers' but Juno's (Voyage.play) and those given."""
    s = [8] * 11
    s[JUNO] = 14
    for name, n in changed.items():
        s[globals()[name.upper()]] = n
    return "expect voy.stand " + " ".join(map(str, s)) + "\n"


def jobs(rom, out):
    """Jobs taken, done, late, given up and lost, and what everyone thinks of it."""
    v = Voyage(rom, out)
    if v.bad:
        return v.bad
    p = v.ports
    credits = "poke voy.credits 0 0 0 0\n"
    money = lambda n: "expect voy.credits " + " ".join(map(str, struct.pack("<I", n))) + "\n"
    cases = {
        # Quill's 1 walker and 2 hoppers: taken at the tab, then brought
        "specimens": dock(p[QUILL], "voy.stardate 30 0", "voy.stasis 0 0 0 0 0 0") + credits + TO_TALK
        + "poke offer " + job(SPEC, QUILL, 0, 20, 300, p[QUILL], 0, (1, 2, 0, 0, 0))[8:] + "\ntap z 10\n"
        + "expect voy.job 1 2 50 0\nshot \"{out}/taken.png\"\npoke voy.stasis 1 1 0 0 0 0\ntap x 25\n" + dock(p[QUILL]) + TO_TALK
        + "tap z 5\nexpect sure 1\ntap s 5\nexpect sure 0\ntap w 5\n"               # one short: it only asks about giving up
        + "poke voy.stasis 2 2 0 0 0 0\ntap q 5\nshot \"{out}/yard.png\"\ntap q 8\nshot \"{out}/bio.png\"\ntap e 5\ntap e 8\ntap z 10\n"
        + "shot \"{out}/done.png\"\nexpect voy.job 0\nexpect voy.stasis 1 0 0 0 0 0\n" + money(300) + stands(quill=10, zill=7)
        + "expect voy.shut 4 0\ntap z 5\nexpect page 0\nexpect offer 0\nshot \"{out}/shut.png\"\n",
        # Juno's hard parcel, to Pell, her opposite number: -2 and +1
        "parcel": credits + dock(p[PELL], job(PARCEL | HARD, JUNO, 60, 9, 480, p[PELL], 4), "voy.stardate 60 0",
                                 "voy.ore 0 0 0", "voy.stasis 0 0 0 0 0 0")
        + "expect pt_tab 3\nshot \"{out}/parcel.png\"\nexpect voy.job 0\n" + money(480) + stands(juno=17, pell=7)
        + "tap z 5\nexpect page 0\n",
        # ... and one of Oma's to Dr Quill
        "receiver": dock(p[QUILL], job(PARCEL, OMA, 60, 9, 100, p[QUILL], 2), "voy.stardate 40 0") + stands(oma=10, quill=9),
        # one given up that leaves them POOR: they ask for amends at once
        "poor": dock(p[QUILL], job(SPEC, QUILL, 60, 9, 100, p[QUILL], 0, (0, 0, 1, 1, 0)), "voy.stardate 40 0", "voy.stand+2 5")
        + TO_TALK + "tap z 5\ntap z 5\n" + stands(quill=3) + "tap z 5\nexpect level 0\nmoves player+273 2 40\ndump offer 14\nexpect offer+1 2\n"
        + "shot \"{out}/poor.png\"\n",
        "given_up": dock(p[OMA], job(SPEC, WREN, 60, 9, 100, p[WREN], 0, (0, 0, 1, 1, 0)), "voy.stardate 40 0") + TO_TALK
        + "tap z 5\nexpect voy.job 1\nshot \"{out}/sure.png\"\ntap z 5\nexpect voy.job 0\n" + stands(wren=6) + "expect voy.shut 0 4\n",
        # a warp past the last day, but not on it
        "late": "".join(f"poke {x}\n" for x in ("voy.sector 0", "voy.stardate 48 0", job(PARCEL, VANE, 50, 9, 100, p[WREN], 2)))
        + "tap q 10\ntap x 10\nshot \"{out}/job.png\"\ntap s 5\ntap z 30\nexpect voy.stardate 49 0\nexpect voy.job 2\n"
        + "poke voy.sector 0\ntap q 10\ntap x 10\nshot \"{out}/red.png\"\ntap s 5\ntap z 30\nexpect voy.stardate 50 0\nexpect voy.job 2\n"
        + "poke voy.sector 0\ntap q 10\ntap x 10\ntap s 5\ntap z 30\nexpect voy.stardate 51 0\nexpect voy.job 0\n"
        + stands(vane=4) + "shot \"{out}/late.png\"\n",
        # amends: credits, there and then; and back to a stranger, no more
        "donation": dock(p[ZILL], f"voy.stand+{ZILL} 1", "voy.stardate 30 0", "voy.credits 0xDB 5 0 0") + TO_TALK
        + "poke offer " + job(GIVE | FREE, ZILL, 0, 0, 1500)[8:] + "\ntap z 10\n" + stands(zill=1) + "poke voy.credits 0xDC 5 0 0\n"
        + "tap z 10\n" + money(0) + stands() + "shot \"{out}/amends.png\"\nexpect voy.shut 8 0\n",
        # ... pirates, counted from when it's taken; given up, it costs nothing
        "hunt": dock(p[MARROW], f"voy.stand+{MARROW} 2", "voy.kills 9 0", "voy.stardate 30 0") + TO_TALK
        + "poke offer " + job(HUNT | FREE, MARROW, 0, 9)[8:] + "\ntap z 10\nexpect voy.job 67 9 9 0 9\npoke voy.kills 17 0\n"
        + "tap z 5\ntap z 5\nexpect voy.job 0\n" + stands(marrow=2) + "tap z 5\nexpect page 0\npoke voy.kills 9 0\n"
        + "poke offer " + job(HUNT | FREE, MARROW, 0, 9)[8:] + "\ntap z 10\npoke voy.kills 18 0\n"
        + "tap q 5\ntap e 8\nshot \"{out}/hunt.png\"\ntap z 5\n" + stands(),
        "no_room": dock(p[OMA], "voy.stardate 30 0", "voy.ore 9 0 0", "voy.u_holds 0", "voy.stasis 0 0 0 0 0 0") + TO_TALK
        + "poke offer " + job(PARCEL, OMA, 0, 9, 100, 5, 2)[8:] + "\ntap z 5\nexpect voy.job 0\npoke voy.ore 8\ntap z 5\nexpect voy.job 2\n",
        # keepsakes: Tender Six's has a hull upgrade, and the last of 11 is an achievement
        "keepsake": dock(p[SIX], f"voy.stand+{SIX} 24", "voy.u_hull 3", "voy.keepsakes 0xEF 7", "voy.stardate 30 0") + TO_TALK
        + "expect page 2\nshot \"{out}/gift.png\"\nexpect voy.u_hull 4\nexpect voy.keepsakes 0xFF 7\nexpect voy.ach_more 1\n"
        + "tap z 5\nexpect page 0\ntap q 5\ntap e 5\nexpect page 0\nexpect voy.u_hull 4\ntap x 25\nexpect g_mode 1\n"
        + "tap q 15\nexpect g_mode 3\ntap w 5\nexpect ac_sel 16\nshot \"{out}/achieve.png\"\ntap a 5\nexpect ac_sel 17\ntap s 5\nexpect ac_sel 1\n",
        # the favours at a port: a quarter more, half price, and no glut
        "bounty": credits + dock(p[ZILL], f"voy.stand+{ZILL} 14", "voy.stasis 1 0 0 0 0 0", "voy.port_glut 0 0 0 0 0 0 0 0 0 0 0")
        + "tap e 8\ntap z 5\n" + money((30 * (2 + v.tier[p[ZILL]]) // 2) * 5 // 4),
        "glut": credits + dock(p[DUVAL], f"voy.stand+{DUVAL} 14", "voy.stasis 1 0 0 0 0 0", "voy.port_glut 8 8 8 8 8 8 8 8 8 8 8")
        + "tap e 8\ntap z 5\n" + money(30 * (2 + v.tier[p[DUVAL]]) // 2),
        "repairs": dock(p[SIX], f"voy.stand+{SIX} 14", "voy.u_hull 0", "voy.energy 90", "voy.credits 100 0 0 0")
        + "tap e 5\ntap e 8\ntap z 5\nexpect voy.energy 100\n" + money(100 - 10 * ((4, 5, 6, 8)[v.tier[p[SIX]]] // 2)),
        # the chart: where the job ends, every port, and a world with SKITTERs
        "chart": "".join(f"poke {x}\n" for x in (f"voy.stand+{VANE} 14", f"voy.stand+{WREN} 14", job(PARCEL, OMA, 90, 9, 100, p[WREN], 2)))
        + "tap q 10\ntap x 10\ntap e 9\nshot \"{out}/chart1.png\"\nrun 16\nshot \"{out}/chart2.png\"\n",
    }

    def one(item):
        name, script = item
        return [f"{name}: {x}" for x in v.play(name, script)[0]]
    with ThreadPoolExecutor(6) as pool:
        return [x for b in pool.map(one, cases.items()) for x in b]


def ark_lost(rom, out):
    """With the Ark goes the job, but for Oma's and Dr Quill's favours less of the rest."""
    v = Voyage(rom, out)
    if v.bad:
        return v.bad
    lose = "expect g_mode 5\npoke p_timer 2 0\npoke p_state 4\nrun 130\nexpect g_mode 6\ntap z 30\nexpect g_mode 1\n"
    planet = next(s for s in range(64) if v.kind[s] == PLANETS)

    def run(name, *pokes):
        return "".join(f"poke {x}\n" for x in (*pokes, "voy.credits 0xE8 3 0 0", "voy.keep 1 2 0 0 0 0",
                                              f"voy.planet_miss+{planet} 0", f"voy.sector {planet}")) + "tap q 10\ntap x 10\ntap z 60\n" + lose
    cases = {
        "lost": run("lost", job(PARCEL, ANSEL, 90, 9, 100, 5, 2)) + "expect voy.credits 100 0 0 0\nexpect voy.keep 0 0\n"
        + "expect voy.job 0\n" + stands(ansel=6) + "shot \"{out}/lost.png\"\n",
        "favours": run("favours", f"voy.stand+{OMA} 14", f"voy.stand+{QUILL} 14", job(SPEC | FREE, ZILL, 0, 9, 0, 5, 0, (2, 0, 0, 0, 0)))
        + "expect voy.credits 200 0 0 0\nexpect voy.keep 1 2\nexpect voy.job 0x41\n" + stands(oma=14, quill=14),
    }
    return [f"{n}: {x}" for n, s in cases.items() for x in v.play(n, s)[0]]


def lady_zill(rom, out):
    """She steals now and then, never what she shouldn't; and in a temper she sends pirates."""
    v = Voyage(rom, out)
    if v.bad:
        return v.bad
    p, bad, took = v.ports, [], {"creature": 0, "credits": 0, "nothing": 0}
    have = [2, 0, 1, 0, 3, 1]

    def theft(n):
        # five visits in one run, each ten stardates on
        s = "poke voy.keep 1 1 1 1 1 1\npoke voy.bank 77 0 0 0\n"
        for i in range(5):
            s += dock(p[ZILL], f"voy.stardate {30 + 10 * i} 0", "voy.stasis " + " ".join(map(str, have)), "voy.credits 0x58 2 0 0",
                      job(SPEC, QUILL, 250, 9, 1, 5, 0, (2, 0, 0, 0, 3)), f"rng_x {(n * 53 + i * 7) & 255} {n + 1}")
            s += LEAVE + f"dump voy.stasis 6\ndump voy.credits 4\ndump voy.thief_era 2\nshot \"{{out}}/theft{n}_{i}.png\"\n"
        s += "expect voy.bank 77 0 0 0\nexpect voy.keep 1 1 1 1 1 1\n"
        return v.play(f"theft{n}", s)

    def leave(job):
        name, who, stand, sector, n = job
        # Juno's favour is for ports, so without it here: leaving a port as if elsewhere
        s = dock(p[OMA], f"voy.stand+{JUNO} {14 if name == 'juno' else 8}", f"voy.stand+{who} {stand}")
        return name, *v.play(f"{name}{n}", s + f"run {n * 7}\npoke voy.sector {sector}\ntap x 25\ndump g_mode 1\n")

    nebula = next(s for s in range(63, 0, -1) if v.kind[s] == NEBULA and v.tier[s] == 3)
    with ThreadPoolExecutor(6) as pool:
        thefts = pool.map(theft, range(8))
        # an outer-rim nebula with her in a temper: always. Safe space: never.
        runs = pool.map(leave, [(name, who, st, sec, n) for name, who, st, sec in (
            ("temper", ZILL, 0, nebula), ("safe", ZILL, 0, 5), ("juno", ZILL, 0, nebula)) for n in range(6)])
        for b, d in thefts:
            bad += b
            if b:
                continue
            d = [x for x in d if len(x) in (6, 4, 2)]
            for stasis, money, _ in zip(d[0:15:3], d[1:15:3], d[2:15:3]):
                lost, cr = [a - b for a, b in zip(have, stasis)], 600 - struct.unpack("<I", bytes(money))[0]
                what = "creature" if sum(lost) else "credits" if cr else "nothing"
                took[what] += 1
                if (sum(lost), cr) not in ((0, 0), (1, 0), (0, 60)) or lost[0] or lost[4] or lost[5]:
                    bad.append(f"she took {lost} and ${cr}")
        met = {}
        for name, b, d in runs:
            bad += b
            if not b:
                met.setdefault(name, []).append(d[-1][0] == SPACE)
    if not bad and not (took["creature"] and took["credits"] and took["nothing"] > 24):
        bad.append(f"of 40 visits: {took}")
    if not bad and not (all(met["temper"]) and not any(met["safe"]) and not any(met["juno"])):
        bad.append(f"encounters: {met}")
    return bad


def version_2(rom, out):
    """A voyage saved before there were people: everyone's a stranger. And a job is saved."""
    from run import play
    sav = out / "v2.sav"
    shutil.copyfile(HERE / "voyages_2.sav", sav)
    was = Sav(sav).read(DAT)
    strangers = "expect voy.stand" + " 8" * 11 + "\n"
    bad, d = play(LOAD + PICK[0] + f"expect g_mode {MAP}\ndump g_voy {SIZE}\n" + strangers + "expect voy.job 0\n", rom, out, sav)
    if not bad and bytes(d[1][:220]) != was[HEAD:]:
        bad.append("not the voyage that was saved")
    parcel = job(PARCEL, VANE, 90, 9, 100, 5, 2)
    bad += play(LOAD + PICK[0] + f"poke {parcel}\npoke voy.sector 0\ntap q 10\ntap x 10\ntap z 30\ntap x 25\nexpect g_mode {MAP}\n",
                rom, out, sav)[0]
    bad += play(LOAD + PICK[0] + f"expect {parcel}" + "\n" + strangers, rom, out, sav)[0]
    return bad


TESTS = {"offers": offers, "jobs": jobs, "ark_lost": ark_lost, "lady_zill": lady_zill, "version_2": version_2}
