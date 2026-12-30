"""Tests of the rules that need many tries, or some arithmetic: galaxies, encounters, creatures, guns, battles."""

import json
import shutil
import struct
import zlib
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from saves import DAT, HEAD, LOAD, MAP, PICK, Sav, start
from voyage import SIZE, offset

HERE = Path(__file__).resolve().parent
SPACE, PLANET = 4, 5
EMPTY, PORT, PLANETS, NEBULA = range(4)
GX_SIZE = 268
CREATURE = 14                       # sizeof(creature_t)
SEEDS = [(i * 0x9E3779B1 + 1) & 0xFFFFFFFF for i in range(24)]


def new_galaxy(rom, out, sav, seed):
    """Have the game make the 2.0 galaxy of a seed: (what went wrong, g_gx, the relic's sector)."""
    from run import play
    s = Sav(sav)
    v = bytearray(s.read(DAT)[HEAD:])
    v[4:8] = struct.pack("<I", seed)
    v[offset("relic_sec")] = 0      # so that the generator chooses it
    v[offset("galaxy_gen")] = 2
    a, b = 1, 0
    for x in v:
        a = (a + x) & 255
        b = (b + a) & 255
    s.write(DAT, HEAD - 2, bytes([a, b]))
    s.write(DAT, HEAD, bytes(v))
    bad, d = play(LOAD + PICK[0] + f"expect g_mode {MAP}\ndump g_gx {GX_SIZE}\ndump voy.relic_sec 1\n", rom, out, sav)
    return bad, bytes(d[1]) if not bad else b"", d[2][0] if not bad else 0


def converted(rom, out):
    from run import play
    sav = start(out, "base")
    return play(LOAD + PICK[0] + f"expect g_mode {MAP}\n", rom, out, sav)[0], sav


def level(gx, s):
    lv = 1 + sum(s >= n for n in (10, 16, 28, 44))
    return max(1, lv - bool(gx[128 + s] & 0x20))


def galaxies(rom, out):
    """2.0's galaxies: the 7800's rules, and each seed's stays as it was when 2.0 came out."""
    bad, base = converted(rom, out)
    if bad:
        return bad

    def one(seed):
        sav = out / f"{seed:08x}.sav"
        shutil.copyfile(base, sav)
        return seed, new_galaxy(rom, out, sav, seed)

    kept = HERE / "galaxies_2.json"
    want = json.loads(kept.read_text()) if kept.exists() else {}
    crcs, nebulae, relics = {}, 0, set()
    with ThreadPoolExecutor(4) as pool:
        for seed, (b, gx, relic) in pool.map(one, SEEDS):
            if b:
                bad += b
                continue
            kind = [i & 3 for i in gx[128:192]]
            ports, blink = sorted(gx[256:267]), gx[267]

            def check(ok, what):
                if not ok:
                    bad.append(f"seed {seed:08x}: {what}")
            check([s for s in range(64) if kind[s] == PORT] == ports and len(set(ports)) == 11, "ports")
            check(all(kind[a:a + 5].count(PLANETS) == 2 for a in range(0, 64, 5)), "not two planets in every five sectors")
            check(NEBULA not in kind[:10], "a nebula in safe space")
            check(all(any(lo <= p < hi for p in ports) for lo, hi in
                      ((15, 23), (23, 31), (31, 40), (40, 48), (48, 56), (56, 64))), "ports not spread out")
            check(kind[relic] == PLANETS and relic >= 40, "the relic isn't on an outer-rim planet")
            check(any(kind[s] == PLANETS and level(gx, s) >= 4 and (s + blink) % 10 == 0 for s in range(64)), "no SKITTER")
            nebulae += kind.count(NEBULA)
            relics.add(relic)
            crcs[f"{seed:08x}"] = zlib.crc32(gx)
    if not bad and not 3 <= nebulae / len(SEEDS) <= 9:
        bad.append(f"{nebulae / len(SEEDS):.1f} nebulae a galaxy")
    if len(relics) < 8:
        bad.append(f"the relic is only ever in {sorted(relics)}")
    if want and crcs != want:
        bad.append("not the galaxies 2.0 came out with")
    (out / "galaxies_2.json").write_text(json.dumps(crcs, indent=1) + "\n")
    return bad


def encounters(rom, out):
    """No stronger than wave 6, but always wave 7 in sectors 62-64."""
    from run import play
    bad, base = converted(rom, out)
    met = []

    def one(job):
        sector, wait = job
        sav = out / f"s{sector}_{wait}.sav"
        shutil.copyfile(base, sav)
        # into port at home, then leave it as if it were in another sector
        b, d = play(LOAD + PICK[0] + "poke voy.sector 0\ntap q 15\ntap x 15\ntap z 25\nexpect g_mode 2\n"
                    + f"run {wait}\npoke voy.sector {sector}\ntap x 25\ndump g_mode 1\ndump s_wave 1\ndump g_gx+{192 + sector} 1\n",
                    rom, out, sav)
        return sector, b, d
    with ThreadPoolExecutor(4) as pool:
        for sector, b, d in pool.map(one, [(s, w) for s in (45, 58, 60, 61, 62, 63) for w in (1, 8, 15, 23)]):
            bad += b
            if b or d[1][0] != SPACE:
                continue
            wave, danger = d[2][0], d[3][0]
            met.append(sector)
            ok = wave == 7 if sector >= 61 else wave in (min(danger, 6), min(danger + 1, 6))
            if not ok:
                bad.append(f"sector {sector + 1}, {danger} jumps out: wave {wave}")
    if not bad and (len(met) < 8 or not {61, 62, 63} & set(met)):
        bad.append(f"too few encounters to tell: {met}")
    return bad


QUICK = "run 20\ntap w 5\ntap w 5\ntap z {wait}\n" + f"expect g_mode {PLANET}\n"


def creatures(rom, out):
    """Low over it, a creature may dodge the beam: never high up, mostly at the bottom."""
    from run import play
    bad, taken = [], {}

    def one(job):
        y, wait = job
        # A walker right under the shuttle, away from the others; the guns stopped; the beam on.
        c = "g_arena+128"
        b, d = play(QUICK.format(wait=wait) + "poke pulse_tm 0xFF 0x7F\npoke g_arena+142 0\npoke g_arena+156 0\n"
                    "poke g_arena+170 0\npoke g_arena+192 0\npoke g_arena+198 0\n"
                    f"poke shu_wx 0x90 0\npoke shu_y {y} 0\npoke shu_st 2\n"
                    f"poke {c} 1 0 0 1 0 0 0 0 0x90 0\npoke rng_x {wait * 37 & 255} {wait * 11 & 255} {wait} 1\npress z\nrun 3\ndump {c} 1\nrelease z\n",
                    rom, out, out / f"c{y}_{wait}.sav", seed=wait)
        return y, b, d
    jobs = [(150, w) for w in range(100, 116)] + [(172, w) for w in range(100, 140)]
    with ThreadPoolExecutor(4) as pool:
        for y, b, d in pool.map(one, jobs):
            bad += b
            if not b:
                taken.setdefault(y, []).append(d[1][0] == 2)
    if not bad and not all(taken[150]):
        bad.append("one dodged the beam high up")
    if not bad and not 1 <= sum(taken[172]) <= 30:
        bad.append(f"at the bottom, {sum(taken[172])} of 40 taken in 3 frames")
    return bad


def movement(rom, out):
    """Each kind under the shuttle, as on the 7800: who runs from it, who only hurries, and how fast."""
    from run import play

    def one(job):
        kind, wait = job
        # 30 to the right of the shuttle and coming towards it; its nerve gone; alone, the guns stopped
        c, x, y = "g_arena+128", 0x90 + 30, 146
        b, d = play(QUICK.format(wait=wait) + "poke pulse_tm 0xFF 0x7F\npoke g_arena+142 0\npoke g_arena+156 0\npoke g_arena+170 0\n"
                    "poke g_arena+192 0\npoke g_arena+198 0\npoke shu_wx 0x90 0\npoke shu_y 150 0\npoke shu_st 2\n"
                    f"poke {c} 1 {kind} {int(kind == 4)} 255 0 1 80 0 {x} 0 {y} 0 0 0\n" + f"dump {c} {CREATURE}\nrun 2\n" * 200,
                    rom, out, out / f"m{kind}_{wait}.sav", seed=wait)
        s16 = lambda lo, hi: (lo | hi << 8) - (hi >> 7 << 16)
        return kind, b, [(s16(*q[8:10]), s16(*q[10:12]), q[3] - (q[3] >> 7 << 8), q[2]) for q in d[1:]]   # x, y, way, state
    bad = []
    with ThreadPoolExecutor(5) as pool:
        for kind, b, t in pool.map(one, [(k, 100 + k) for k in range(5)]):
            bad += b
            if b:
                continue
            xs, ys, ways = [p[0] for p in t], [p[1] for p in t], [p[2] for p in t]
            turns = [i for i in range(1, len(t)) if ways[i] != ways[i - 1]]
            if kind == 0 and len([i for i in turns if i < 40]) < 4:
                bad.append(f"a WALKER turned about {len(turns)} times")
            if kind == 1:
                air = next(i for i, p in enumerate(t[1:], 1) if p[3] == 0) * 2
                if not 38 <= air <= 48 or not 26 <= max(ys[2:5]) + 5 - min(ys[2:22]) <= 34 or not 38 <= xs[21] - xs[0] <= 48:
                    bad.append(f"a HOPPER: {air} frames, {max(ys[2:5]) + 5 - min(ys[2:22])} up, {xs[21] - xs[0]} along")
            if kind in (2, 3) and not (ways[1] == 1 and 13 <= xs[10] - xs[1] <= 30):
                bad.append(f"kind {kind} didn't sprint away: {xs[1]} to {xs[10]}")
            if kind == 4:
                if ways[20] != -1 or not 70 <= xs[0] - xs[20] <= 84:
                    bad.append(f"a GLIDER ran from the shuttle, or didn't hurry: {xs[0]} to {xs[20]} in 40 frames")
                if not 1 <= len(turns) <= 6:
                    bad.append(f"a GLIDER turned {len(turns)} times in 400 frames")
                if not (127 <= min(ys) <= 130 and 162 <= max(ys) <= 165):
                    bad.append(f"a GLIDER between lines {min(ys)} and {max(ys)}")
    return bad


def skitters(rom, out):
    """One SKITTER on a planet that has them, none on another; and the kinds a level has."""
    from run import play
    bad, base = converted(rom, out)
    # (sector, its level, the kinds there): g_gx.blink is set to 0, so sector 50 has one
    for sector, skitter, kinds in ((50, 1, (3, 4)), (51, 0, (3, 4)), (20, 0, (2, 3, 4)), (12, 0, (1, 2, 3)), (5, 0, (0, 1, 2))):
        sav = out / f"k{sector}.sav"
        shutil.copyfile(base, sav)
        b, d = play(LOAD + PICK[0] + f"poke voy.sector {sector}\npoke g_gx+{128 + sector} 2\npoke g_gx+267 0\n"
                    f"poke voy.planet_miss+{sector} 0\ntap q 15\ntap x 15\ntap z 30\nexpect g_mode {PLANET}\n"
                    f"dump g_arena+128 {4 * CREATURE}\n", rom, out, sav)
        bad += b
        if not b:
            got = [d[1][i * CREATURE + 1] for i in range(4) if d[1][i * CREATURE]]
            if got.count(5) != skitter or any(k not in kinds for k in got if k != 5):
                bad.append(f"sector {sector + 1}: kinds {got}")
    return bad


def creature_count(rom, out):
    """2 to 4 creatures are out, but never more than the planet has left."""
    from run import play
    bad, base = converted(rom, out)

    def one(job):
        miss, wait = job
        sav = out / f"n{miss}_{wait}.sav"
        shutil.copyfile(base, sav)
        b, d = play(LOAD + PICK[0] + f"poke voy.sector 5\npoke g_gx+133 2\npoke voy.planet_miss+5 {miss}\n"
                    f"tap q 15\ntap x 15\npoke rng_x {wait * 37 & 255} {wait}\ntap z 30\nexpect g_mode {PLANET}\ndump p_pop_init 1\n"
                    f"dump g_arena+128 {4 * CREATURE}\n", rom, out, sav)
        return miss, b, d
    seen = {}
    with ThreadPoolExecutor(4) as pool:
        for miss, b, d in pool.map(one, [(m, w) for m in (0, 3) for w in range(15, 27)]):
            bad += b
            if not b:
                n = d[1][0]
                seen.setdefault(miss, set()).add(n)
                if sum(d[2][::CREATURE]) != n:
                    bad.append(f"{n} creatures, but {d[2][::CREATURE]}")
    if not bad and seen != {0: {2, 3, 4}, 3: {1}}:
        bad.append(f"creatures out, by those taken: {seen}")
    return bad


def no_scramble(rom, out):
    """A new screen is only shown once its maps are filled: the last one's would be drawn in its tiles."""
    from run import play
    bad, base = converted(rom, out)
    # sector 6 is made VERDA: its colours and the end of its ground, in the sixth of the backdrops
    back = (Path(rom).parent.parent / "backdrops.bin").read_bytes()[5 * 39424:]
    want = (4, back[8:24], back[1728:1760])
    look = "run 1\ndump shown 1\ndump xram:XRAM_BACK_PAL+8 16\ndump xram:XRAM_MAP_GROUND+800 32\n"
    b, d = play(LOAD + PICK[0] + "poke voy.sector 5\npoke g_gx+133 2\npoke voy.planet_miss+5 0\ntap e 15\nexpect mv_mode 1\n"
                f"tap x 15\ntap q 15\ntap x 15\npress z\n{look * 30}release z\nexpect g_mode {PLANET}\n", rom, out, base)
    bad += b
    if not b:
        seen = [(d[1 + i][0], bytes(d[2 + i]), bytes(d[3 + i])) for i in range(0, 90, 3)]
        # colours 1 to 4 twinkle, so the look is from the fifth's on
        seen = [(m, c[2:], g) for m, c, g in seen]
        want = (want[0], want[1][2:], want[2])
        if want not in seen:
            bad.append(f"the planet never came: {seen[-1]}, not {want}")
        if any(x[0] == 4 and x != want for x in seen):
            bad.append("the planet's planes were on before its backdrop was in")
    return bad


def guns(rom, out):
    """The guns' sweep, in lines a second, by the planet's level."""
    from run import play
    bad = []
    for lv, lines in enumerate((15, 15, 30, 45, 60), 1):
        b, d = play(QUICK.format(wait=120) + f"poke p_level {lv}\npoke pulse_tm 0xFF 0x7F\npoke gun_y 104 0\npoke gun_dir 1\n"
                    "poke gun_dwell 0\ndump gun_y 1\nrun 60\ndump gun_y 1\n", rom, out, out / "g.sav")
        bad += b
        if not b and abs(d[2][0] - d[1][0] - lines) > 1:
            bad.append(f"level {lv}: {d[2][0] - d[1][0]} lines in a second, not {lines}")
    return bad


def gunships(rom, out):
    """A gunship parks on the side it came in by, so it never flies over the Ark."""
    from run import play
    bad, seen = [], 0
    for wait in (60, 67, 75, 83):
        shots = "dump pirates 78\nrun 15\n" * 26
        b, d = play(f"run 20\ntap s 5\ntap z {wait}\nexpect g_mode {SPACE}\nrun 90\npoke voy.energy 100\n"
                    "poke s_raiders_left 0\npoke s_guns_left 1\npoke s_pirate_tm 0 0\npoke s_rocks_left 0\nrun 3\n" + shots,
                    rom, out, out / "p.sav")
        bad += b
        if b:
            continue
        for f in d[1:]:  # the first pirate, the gunship
            t, x, y = f[0], *struct.unpack_from("<hh", bytes(f), PIRATE_XY)
            if t == 2:
                seen += 1
                if abs(x / FP - 160) < 34 and abs(y / FP - 128) < 18:
                    bad.append(f"over the Ark at {x // FP}, {y // FP}")
                    break
    if not bad and seen < 40:
        bad.append(f"only {seen} sightings")
    return bad


# In a battle of QUICK DEEP SPACE, with nothing in it and nothing to come
BATTLE = (f"run 20\ntap s 5\ntap z 60\nexpect g_mode {SPACE}\nrun 90\nexpect s_state 2\npoke voy.energy 100\n"
          "poke s_raiders_left 0\npoke s_guns_left 0\npoke s_rocks_left 5\npoke s_rock_tm 255\n")


def i16(*v):
    return " ".join(str(b) for b in struct.pack(f"<{len(v)}h", *v))


def pirate(kind, hp, x, y):
    return f"poke pirates {kind} {hp} 0 0 200 {i16(x * FP, y * FP, 0, 0)}\n"


def pirates_order(rom, out):
    """Every raider comes in before the first gunship; and the first only after 200 frames."""
    from run import play
    bad, d = play(BATTLE + "poke s_raiders_left 3\npoke s_guns_left 2\n"
                  + ("dump s_raiders_left 1\ndump s_guns_left 1\npoke voy.energy 100\npoke pirates+0 0\nrun 20\n" * 45), rom, out, out / "o.sav")
    if bad:
        return bad
    left = [(d[i][0], d[i + 1][0]) for i in range(2, len(d) - 1, 2)]
    if list(dict.fromkeys(left)) != [(3, 2), (2, 2), (1, 2), (0, 2), (0, 1), (0, 0)]:
        bad.append(f"raiders and gunships still to come: {list(dict.fromkeys(left))}")
    return bad


def pirate_hits(rom, out):
    """The Ark's laser, a turret, the fighter's guns, a rock and the fighter itself all take one hit. The fighter
    then has a moment's grace, and a rock that struck something leaves no pieces."""
    from run import play
    bad = []
    at = i16(60 * FP, 60 * FP)
    rock = f"poke g_arena 1 0 2 0 {i16(60 * 64, 60 * 64, 0, 0)}\n"
    ways = {"laser": f"poke g_arena+128 20 6 {i16(60, 60)} 0 0\n", "fighter's gun": f"poke g_arena+176 1 20 {at} 0 0 0 0\n",
            "turret": f"poke g_arena+176 2 20 {at} 0 0 0 0\n", "rock": rock,
            "fighter": f"poke ft_x {i16(60 * FP)}\npoke ft_y {i16(60 * FP)}\npoke ft_st 1\n"}
    for name, how in ways.items():
        b, d = play(BATTLE + pirate(2, 5, 60, 60) + how + "run 2\ndump pirates 2\ndump g_arena 120\ndump ft_teth 1\nrun 10\ndump pirates 2\ndump ft_teth 1\n",
                    rom, out, out / "h.sav")
        bad += b
        if b:
            continue
        d = d[1:]  # after the second of BATTLE's looks
        if list(d[1]) != [2, 4] or list(d[4]) != [2, 4]:
            bad.append(f"{name}: a gunship's 5 hits became {d[1][1]}, then {d[4][1]}")
        if any(d[2][::12]):
            bad.append(f"{name}: rocks about: {list(d[2][::12])}")
        if name == "fighter" and not (d[3][0] == 72 and 70 <= d[5][0] <= 72):
            bad.append(f"ramming took the fighter's 96 to {d[3][0]}, then {d[5][0]}")
    return bad


def rock_speed(rom, out):
    """A large rock reaches the hull in the 7800's time, whichever lane: 188 frames on wave 1, 160 from wave 4."""
    from run import play
    bad, lanes = [], set()

    def one(job):
        wave, seed = job
        b, d = play(BATTLE + f"poke s_wave {wave}\npoke rng_x {seed * 37 & 255} {seed * 11 & 255} {seed} 1\npoke s_rock_tm 0\nrun 2\npoke s_rock_tm 255\ndump g_arena 2\nrun 140\n"
                    + "dump voy.energy 1\nrun 4\n" * 16, rom, out, out / f"r{wave}_{seed}.sav")
        return wave, b, d
    with ThreadPoolExecutor(4) as pool:
        for wave, b, d in pool.map(one, [(w, s) for w in (1, 4, 9) for s in range(1, 13)]):
            bad += b
            if b:
                continue
            d = d[1:]
            lanes.add(d[1][1])
            took = next((142 + 4 * i for i, e in enumerate(d[2:]) if e[0] < 100), 0)
            want = 188 if wave == 1 else 160
            if d[1][0] != 1 or abs(took - want) > 12:
                bad.append(f"wave {wave}, lane {d[1][1]}: {took} frames, not {want}")
    if not bad and len(lanes) < 6:
        bad.append(f"only lanes {sorted(lanes)}")
    return bad


TESTS = {"galaxies": galaxies, "encounters": encounters, "creatures": creatures, "movement": movement, "skitters": skitters,
         "creature_count": creature_count, "no_scramble": no_scramble,
         "guns": guns, "gunships": gunships, "pirates_order": pirates_order, "pirate_hits": pirate_hits,
         "rock_speed": rock_speed}
PIRATE_XY, FP = 5, 16      # x in pirate_t, and what a pixel is there
