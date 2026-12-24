#!/usr/bin/env python3
"""Paint the backdrops: images/space/*.png (the title's and each region's) and images/worlds/*_sky.png
and *_ground.png. Needs numpy and Pillow; the build doesn't, as the PNGs are committed.

  gen_backdrops.py [NAME...]     all of them, or some (title, safe, verda ...)

It paints over what's there: look for hand edits first. tools/backdrops.py packs them, and has the
limits: how many different tiles and colours. fit() keeps to them, by making the most alike tiles one.
"""

import sys
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFilter

sys.path.insert(0, str(Path(__file__).resolve().parent))
import backdrops as bd  # noqa: E402

IMG = Path(__file__).resolve().parent.parent / "images"
SPACE = ["title", "safe", "core", "rim", "outer"]
BAYER = np.array([[0]])
for _ in range(3):
    BAYER = np.block([[4 * BAYER, 4 * BAYER + 2], [4 * BAYER + 3, 4 * BAYER + 1]])
BAYER = (BAYER + 0.5) / 64 - 0.5


# ---- noise ----------------------------------------------------------------

def noise(rng, w, h, cell, wrap=True):
    """Smooth noise, 0 to 1, that repeats across (cell pixels a bump)."""
    nx, ny = max(1, round(w / cell)), max(2, round(h / cell) + 2)
    g = rng.random((ny, nx))
    x, y = np.arange(w) * nx / w, np.arange(h) / cell
    x0, y0 = x.astype(int), y.astype(int)
    fx, fy = x - x0, y - y0
    fx, fy = fx * fx * (3 - 2 * fx), (fy * fy * (3 - 2 * fy))[:, None]
    a, b = g[y0][:, x0 % nx], g[y0][:, (x0 + 1) % nx]
    y1 = np.minimum(y0 + 1, ny - 1)
    c, d = g[y1][:, x0 % nx], g[y1][:, (x0 + 1) % nx]
    return (a * (1 - fx) + b * fx) * (1 - fy) + (c * (1 - fx) + d * fx) * fy


def fbm(rng, w, h, cell, octaves=5, gain=0.5):
    out, amp, total = np.zeros((h, w)), 1.0, 0.0
    for _ in range(octaves):
        out += noise(rng, w, h, cell) * amp
        total += amp
        amp *= gain
        cell = max(1.5, cell / 2)
    return out / total


def warp(field, dx, dy):
    h, w = field.shape
    y, x = np.mgrid[0:h, 0:w]
    return field[np.clip(y + dy, 0, h - 1).astype(int), (x + dx).astype(int) % w]


def smooth(a, lo, hi):
    t = np.clip((a - lo) / (hi - lo), 0, 1)
    return t * t * (3 - 2 * t)


def rgb(*c):
    return np.array(c, float)


def mix(img, colour, a):
    """Lay a colour over the picture, a (0 to 1) thick."""
    a = np.asarray(a)[..., None]
    img[:] = img * (1 - a) + np.asarray(colour) * a


# ---- to what the VGA shows ------------------------------------------------

def shown(img, dither=1.0):
    """15-bit colours, dithered: a dark sky has few steps."""
    h, w = img.shape[:2]
    b = np.tile(BAYER, (h // 8 + 1, w // 8 + 1))[:h, :w, None]
    return np.clip(np.round(img / 8 + b * dither), 0, 31).astype(int) * 8


def fit(img, size, most, fixed=None):
    """Make the most alike tiles one, until there are no more than most."""
    h, w = img.shape[:2]
    t = img.reshape(h // size, size, w // size, size, -1).swapaxes(1, 2).reshape(-1, size * size, img.shape[2])
    flat, idx, count = np.unique(t.reshape(len(t), -1), axis=0, return_inverse=True, return_counts=True)
    idx = idx.reshape(-1)
    n0 = len(flat)
    if n0 > most:
        # Compare them blurred a little: where a star or the grain falls matters less than the light
        f = flat.reshape(n0, size, size, -1).astype(float)
        soft = f.reshape(n0, size // 4, 4, size // 4, 4, -1).mean((2, 4)).reshape(n0, -1) * 2
        v = np.concatenate([soft, f.reshape(n0, -1) * 0.12], 1)
        d = ((v[:, None] - v[None]) ** 2).sum(2)
        cnt = count.astype(float)
        np.fill_diagonal(d, np.inf)
        cost = d * np.minimum(cnt[:, None], cnt[None])
        left = n0
        while left > most:
            a, b = np.unravel_index(np.argmin(cost), cost.shape)
            if cnt[a] < cnt[b]:
                a, b = b, a
            idx[idx == b] = a
            cnt[a] += cnt[b]
            cost[b, :] = cost[:, b] = np.inf
            d[b, :] = d[:, b] = np.inf
            row = d[a] * np.minimum(cnt[a], cnt)
            cost[a, :] = cost[:, a] = row
            left -= 1
    out = flat[idx].reshape(h // size, w // size, size, size, -1).swapaxes(1, 2).reshape(img.shape)
    return out, n0


def few_colours(imgs, most):
    """The rarest colours, over all the pictures, become the nearest that stay."""
    px = np.concatenate([i.reshape(-1, i.shape[-1])[:, :3][i.reshape(-1, i.shape[-1])[:, 3] > 0] if i.shape[-1] == 4
                         else i.reshape(-1, 3) for i in imgs])
    c, n = np.unique(px, axis=0, return_counts=True)
    if len(c) <= most:
        return imgs
    order = np.argsort(-n)
    keep, gone = c[order[:most]], c[order[most:]]
    to = {tuple(g): keep[((keep - g) ** 2).sum(1).argmin()] for g in gone}
    out = []
    for i in imgs:
        i = i.copy()
        f = i.reshape(-1, i.shape[-1])
        for g, k in to.items():
            f[(f[:, :3] == g).all(1), :3] = k
        out.append(i)
    return out


# ---- space ----------------------------------------------------------------

def stars(rng, img, n, dim=1.0, avoid=None):
    """Mostly faint, a few bright, and of a star's colours. Four twinkle: backdrops.TWINKLE."""
    h, w = img.shape[:2]
    tint = [(255, 255, 255), (190, 215, 255), (255, 236, 200), (255, 205, 170), (170, 200, 255)]
    for _ in range(n):
        x, y = rng.integers(2, w - 2), rng.integers(2, h - 2)
        if avoid is not None and avoid[y, x]:
            continue
        m = rng.random() ** 5
        c = np.array(tint[rng.integers(len(tint))]) * (0.22 + 0.78 * m) * dim
        img[y, x] = np.maximum(img[y, x], c)
        if m > 0.72:  # a glint
            for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                img[y + dy, x + dx] = np.maximum(img[y + dy, x + dx], c * 0.36)


def twinkles(rng, img, n, avoid=None):
    h, w = img.shape[:2]
    for i in range(n):
        x, y = rng.integers(4, w - 4), rng.integers(4, h - 4)
        if avoid is not None and avoid[y, x]:
            continue
        img[y, x] = bd.TWINKLE[i % 4]


def nebula(rng, w, h, colours, tilt=0.35, width=0.30, cover=0.5, centre=0.5):
    """A band of lit gas with dust across it."""
    img = np.zeros((h, w, 3))
    y, x = np.mgrid[0:h, 0:w]
    dx, dy = (fbm(rng, w, h, 90, 3) - 0.5) * 120, (fbm(rng, w, h, 90, 3) - 0.5) * 120
    gas = warp(fbm(rng, w, h, 72, 6, 0.55), dx, dy)
    fine = warp(fbm(rng, w, h, 34, 5, 0.6), dx * 0.6, dy * 0.6)
    band = np.exp(-(((y / h - centre) - tilt * (x / w - 0.5) + (dx / 120) * 0.25) / width) ** 2)
    light = smooth(gas * band, cover * 0.45, cover * 1.25)
    hue = smooth(warp(fbm(rng, w, h, 110, 3), dy, dx), 0.35, 0.65)
    deep, mid, hot = (rgb(*c) for c in colours)
    body = deep * (1 - hue[..., None]) + mid * hue[..., None]
    img += body * light[..., None]
    core = smooth(gas * band * (0.55 + fine), 0.52, 0.86)
    img += hot * core[..., None]
    dust = smooth(fine, 0.52, 0.72) * smooth(band, 0.3, 0.9)
    img *= (1 - 0.72 * dust)[..., None]
    return img


REGIONS = {
    # The colours of its gas (deep, middle, where it's lit), and how it lies
    "safe": (((10, 26, 64), (14, 58, 78), (40, 74, 92)), 0.55, 0.26, 0.47, 0.50, 11),
    "core": (((44, 14, 66), (70, 20, 62), (96, 48, 70)), -0.50, 0.27, 0.46, 0.50, 23),
    "rim": (((62, 24, 14), (74, 44, 16), (104, 70, 36)), 0.42, 0.25, 0.46, 0.55, 37),
    "outer": (((8, 44, 40), (22, 30, 66), (44, 88, 66)), -0.62, 0.25, 0.46, 0.45, 58),
}


def far_galaxy(img, cx, cy, r, squash, turn, colour):
    h, w = img.shape[:2]
    y, x = np.mgrid[0:h, 0:w].astype(float)
    x, y = x - cx, y - cy
    u, v = x * np.cos(turn) + y * np.sin(turn), (-x * np.sin(turn) + y * np.cos(turn)) / squash
    d, a = np.hypot(u, v), np.arctan2(v, u)
    arms = 0.55 + 0.45 * np.cos(2 * a - 5.5 * np.log(d + 2))
    img += rgb(*colour) * (np.exp(-d / (r * 0.38)) * arms * (d < r * 1.6))[..., None] * 0.75
    img += rgb(255, 236, 210) * np.exp(-(d / (r * 0.13)) ** 2)[..., None] * 0.55


def globe(img, cx, cy, r, colours, light=(-0.6, -0.55), bands=0.0, seed=1, rim=None, air=0.0, rough=0.35):
    """A world hanging there: lit from one side, with the air's glow round it."""
    h, w = img.shape[:2]
    rng = np.random.default_rng(seed)
    y, x = np.mgrid[0:h, 0:w].astype(float)
    u, v = (x + 0.5 - cx) / r, (y + 0.5 - cy) / r
    d2 = u * u + v * v
    inside = d2 < 1
    z = np.sqrt(np.clip(1 - d2, 0, 1))
    lz = np.sqrt(max(0.05, 1 - light[0] ** 2 - light[1] ** 2))
    lit = np.clip(u * light[0] + v * light[1] + z * lz, 0, 1)
    tex = fbm(rng, w, h, max(6, r * 0.6), 5)
    if bands:
        tex = 0.5 + 0.5 * np.sin(v * bands + (tex - 0.5) * 3)
    tex = np.clip(0.5 + (tex - 0.5) * (1 + rough * 4), 0, 1)
    a, b = rgb(*colours[0]), rgb(*colours[1])
    face = (a * (1 - tex[..., None]) + b * tex[..., None]) * (0.04 + 0.96 * lit[..., None] ** 0.8)
    if rim:
        face += rgb(*rim) * (np.clip(1 - z, 0, 1) ** 3 * lit)[..., None] * 0.9
        d = np.sqrt(d2)
        glow = np.exp(-np.clip(d - 1, 0, None) * r / max(air, 0.1)) * (d >= 1)
        side = np.clip((u * light[0] + v * light[1]) / np.maximum(d, 0.01) + 0.35, 0, 1)
        img += rgb(*rim) * (glow * side)[..., None] * 0.75
    cover = np.clip((1 - np.sqrt(d2)) * r + 0.5, 0, 1)
    mix(img, face, cover)
    return inside


# The title's letters: strokes in a box 1 wide and 1 high
LETTERS = {
    "C": [[(1, .16), (.84, 0), (.16, 0), (0, .16), (0, .84), (.16, 1), (.84, 1), (1, .84)]],
    "O": [[(.16, 0), (.84, 0), (1, .16), (1, .84), (.84, 1), (.16, 1), (0, .84), (0, .16), (.16, 0)]],
    "S": [[(1, .14), (.84, 0), (.16, 0), (0, .15), (0, .36), (.16, .5), (.84, .5), (1, .64), (1, .85), (.84, 1), (.16, 1), (0, .86)]],
    "M": [[(0, 1), (0, 0), (.5, .55), (1, 0), (1, 1)]],
    "I": [[(.5, 0), (.5, 1)]],
    "A": [[(0, 1), (0, .3), (.3, 0), (.7, 0), (1, .3), (1, 1)], [(0, .62), (1, .62)]],
    "R": [[(0, 1), (0, 0), (.82, 0), (1, .16), (1, .4), (.82, .55), (0, .55)], [(.5, .55), (1, 1)]],
}
WIDE = {"I": 0.30, "M": 1.12}


def logo(img, text, y0, high, wide, stroke, gap, slant=0.18):
    """The name in chrome: a lit edge, a horizon across it, a glow behind."""
    h, w = img.shape[:2]
    k = 4
    total = sum(0.6 * wide if c == " " else wide * WIDE.get(c, 1) + gap for c in text) - gap
    mask = Image.new("L", (w * k, h * k))
    dr = ImageDraw.Draw(mask)
    x = (w - total) / 2
    for c in text:
        if c == " ":
            x += 0.6 * wide
            continue
        cw = wide * WIDE.get(c, 1)
        for line in LETTERS[c]:
            pts = [((x + px * cw + (0.5 - py) * high * slant) * k, (y0 + py * high) * k) for px, py in line]
            dr.line(pts, fill=255, width=round(stroke * k), joint="curve")
            for p in (pts[0], pts[-1]):
                r = stroke * k / 2 - 1
                dr.rectangle((p[0] - r, p[1] - r, p[0] + r, p[1] + r), fill=255)
        x += cw + gap
    a = np.asarray(mask.resize((w, h), Image.BOX), float) / 255
    big = Image.fromarray((a * 255).astype("uint8"))
    glow = np.asarray(big.filter(ImageFilter.GaussianBlur(3)), float) / 255
    row = np.mgrid[0:h, 0:w][0]
    glow = glow * np.clip(np.minimum(row - 15, 48 - row) / 3, 0, 1)  # in two rows of tiles
    img += rgb(20, 90, 170) * glow[..., None] * 1.1
    edge = np.asarray(big.filter(ImageFilter.MaxFilter(3)), float) / 255
    mix(img, rgb(6, 12, 34), edge)
    t = (np.mgrid[0:h, 0:w][0] - y0 + stroke / 2) / (high + stroke)
    sky = [(0, (54, 110, 190)), (.30, (170, 214, 250)), (.47, (250, 253, 255)), (.52, (92, 48, 30)),
           (.62, (206, 118, 30)), (.80, (255, 206, 76)), (1, (255, 246, 190))]
    face = np.stack([np.interp(t, [s[0] for s in sky], [s[1][i] for s in sky]) for i in range(3)], -1)
    mix(img, face, a)
    up = np.roll(a, 1, 0)
    img += 90 * np.clip(a - up, 0, 1)[..., None]
    return edge > 0.02


def space(name):
    w, h = 320, 240
    if name == "title":
        rng = np.random.default_rng(5)
        img = nebula(rng, w, h, ((18, 26, 84), (66, 26, 84), (110, 64, 100)), -0.22, 0.17, 0.42, 0.42)
        y, x = np.mgrid[0:h, 0:w]
        img *= (smooth(np.abs(x - 160) - 24.0, 0, 90) * smooth(y - 50.0, 0, 20) * smooth(178.0 - y, 0, 40))[..., None]
        stars(rng, img, 130)
        # Home, from orbit, with the day coming up over it
        solid = globe(img, 160, 704, 490, ((3, 12, 24), (8, 28, 36)), light=(0.25, -0.70), seed=9, rough=0.6)
        d = np.hypot(x + 0.5 - 160, y + 0.5 - 704) - 490
        day = 0.35 + 0.65 * np.exp(-((x - 214) / 85.0) ** 2)
        img += rgb(70, 160, 255) * (np.where(d > 0, np.exp(-d / 3.2), np.exp(d / 7.0)) * day)[..., None] * 0.8
        img += rgb(255, 236, 200) * (np.exp(-np.abs(d + 0.5) / 1.3) * np.exp(-((x - 214) / 34.0) ** 2))[..., None]
        solid |= logo(img, "COSMIC ARC II", 20, 24, 18.5, 4.8, 6.4)
        img = np.clip(img, 0, 255)
        out = shown(img, 0.9)
        twinkles(rng, out, 26, solid)
    else:
        colours, tilt, width, cover, centre, seed = REGIONS[name]
        rng = np.random.default_rng(seed)
        img = nebula(rng, w, h, colours, tilt, width, cover, centre)
        stars(rng, img, 230)
        if name == "core":
            far_galaxy(img, 262, 196, 26, 0.5, -0.5, (120, 110, 170))
        elif name == "outer":
            far_galaxy(img, 52, 200, 32, 0.38, 0.6, (90, 150, 140))
        elif name == "safe":
            globe(img, 40, 208, 20, ((30, 66, 90), (92, 130, 140)), light=(0.6, -0.5), seed=4, rim=(110, 180, 230), air=2)
        elif name == "rim":
            globe(img, 284, 54, 24, ((96, 44, 26), (170, 104, 60)), light=(-0.65, 0.35), bands=11, seed=8, rim=(230, 150, 90), air=2)
        out = shown(np.clip(img, 0, 255), 0.9)
        twinkles(rng, out, 34)
    out, n = fit(out, bd.SKY_TILE, bd.SPACE_TILES)
    out, = few_colours([out], bd.COLOURS)
    save(IMG / "space" / f"{name}.png", out)
    return n


# ---- worlds ---------------------------------------------------------------

SW, SH, HORIZON = 512, 208, 176   # the sky: line 0 is the screen's 16. The ground hides it from the horizon down


def gradient(stops):
    t = np.arange(SH)
    g = np.stack([np.interp(t, [s[0] for s in stops], [s[1][i] for s in stops]) for i in range(3)], -1)
    return np.repeat(g[:, None], SW, 1).copy()


def ridge(rng, base, tall, cell, octaves=5, sharp=False, gain=0.5, w=512):
    """A skyline: the line where it starts, for each column. The nearest hills repeat (w 256), and fill
    the last two rows of tiles, so that there are enough left for the far ones and what's in the sky."""
    n = np.tile(fbm(rng, w, 4, cell, octaves, gain)[0], SW // w)
    n = (n - n.min()) / (n.max() - n.min())
    if sharp:
        n = 1 - np.abs(2 * n - 1)
    return base - n * tall


def land(img, top, near, far, shade=None, fade=46):
    """Hills from a skyline down, paler at the foot, where the haze is."""
    y = np.arange(SH)[:, None]
    a = np.clip(y - top[None] + 0.5, 0, 1)
    depth = np.clip((y - top[None]) / fade, 0, 1)[..., None]
    c = rgb(*near) * (1 - depth) + rgb(*far) * depth
    if shade is not None:
        c = c * shade[..., None]
    mix(img, c, a)


def slopes(rng, top, amount, cell=14, w=512, soft=5):
    """Light on the sides that face left, for a ridge with some shape to it."""
    fall = np.gradient(np.convolve(np.tile(top, 3), np.ones(soft) / soft, "same"))[SW:2 * SW]
    y, x = np.mgrid[0:SH, 0:SW]
    n = np.tile(fbm(rng, w, SH, cell, 4), (1, SW // w))
    lean = fall[(x + ((y - top[None]) * 0.5 * np.sign(fall)[None])).astype(int) % SW]
    if soft > 5:
        lean = sum(np.roll(lean, k, 1) for k in range(-soft, soft + 1)) / (2 * soft + 1)
    return 1 + np.clip(-lean * amount, -0.35, 0.5) + (n - 0.5) * 0.5


def near_hills(rng, img, top, near, foot, amount, cell=14, fade=30, soft=5):
    land(img, top, near, foot, slopes(rng, top, amount, cell, 256, soft), fade)
    img[HORIZON:] = rgb(*foot)


def sky_of(name):
    rng = np.random.default_rng(sum(map(ord, name)))
    y, x = np.mgrid[0:SH, 0:SW].astype(float)
    if name == "verda":
        img = gradient([(0, (6, 12, 40)), (60, (14, 40, 78)), (112, (36, 92, 104)), (150, (124, 160, 118)), (176, (190, 190, 120))])
        stars(rng, img[:80], 40, 0.8)
        globe(img, 376, 48, 28, ((130, 150, 160), (214, 224, 214)), light=(-0.45, 0.45), seed=3, rough=0.4)
        globe(img, 440, 72, 7.5, ((150, 130, 120), (226, 206, 180)), light=(-0.45, 0.45), seed=6)
        far = ridge(rng, 146, 32, 110, 5)
        land(img, far, (44, 98, 112), (96, 146, 122), slopes(rng, far, 0.35, soft=15))
        trees = ridge(rng, 158, 9, 60, 3, w=256) + np.abs((np.arange(SW) % 8) - 4) * 1.1 - np.tile(rng.random(32).repeat(8) * 5, 2)
        near_hills(rng, img, trees, (16, 64, 56), (10, 40, 34), 0.0)
    elif name == "rubra":
        img = gradient([(0, (30, 8, 20)), (60, (84, 24, 32)), (112, (170, 66, 44)), (150, (232, 132, 72)), (176, (250, 176, 104))])
        stars(rng, img[:50], 20, 0.6)
        globe(img, 120, 48, 15, ((140, 84, 76), (226, 168, 138)), light=(0.5, 0.45), seed=2)
        globe(img, 184, 24, 6, ((120, 70, 70), (210, 150, 130)), light=(0.5, 0.45), seed=5)
        for base, tall, near, foot, cell, w in ((152, 38, (136, 52, 48), (206, 106, 70), 74, 512), (159, 12, (84, 26, 32), (58, 18, 26), 44, 256)):
            n = np.tile(fbm(rng, w, 4, cell, 3)[0], SW // w)
            step = np.floor(smooth(n, 0.36, 0.62) * 3.99) / 3  # mesas
            wall = np.convolve(np.tile(step, 3), np.ones(4) / 4, "same")[SW:2 * SW]
            top = base - wall * tall - np.tile(fbm(rng, w, 4, 9, 2)[0], SW // w) * 3
            wave, grain = (np.tile(fbm(rng, w, SH, c, 2), (1, SW // w)) for c in (60, 5))
            land(img, top, near, foot, 1 + 0.16 * np.sin(y * 0.9 + wave * 5) + (grain - 0.5) * 0.3, 60)
        img[HORIZON:] = rgb(58, 18, 26)
    elif name == "glaci":
        img = gradient([(0, (4, 10, 34)), (80, (12, 36, 84)), (136, (60, 118, 168)), (176, (170, 214, 232))])
        stars(rng, img[:110], 44, 0.9)
        line = 60 + 6 * np.sin(x[0] * 2 * np.pi / 128) + 3 * np.sin(x[0] * 2 * np.pi / 64 + 1)  # the aurora: it repeats, every 128
        up = line[None] - y
        ray = np.tile(np.convolve(np.tile(rng.random(32).repeat(4), 3), np.ones(7) / 7, "same")[128:256], 4)
        glow = np.where(up > 0, np.exp(-up / 17), np.exp(up / 2.2)) * (0.45 + 0.75 * ray[None]) * smooth(y, 14, 30)
        low = np.clip(up / 34, 0, 1)[..., None]
        img += (rgb(60, 240, 170) * (1 - low) + rgb(90, 110, 240) * low) * glow[..., None] * 0.55
        far = ridge(rng, 152, 40, 96, 6, True, 0.52)
        land(img, far, (126, 172, 214), (150, 198, 226), slopes(rng, far, 0.42, 9))
        top = ridge(rng, 159, 16, 64, 5, True, 0.55, w=256)
        near_hills(rng, img, top, (206, 234, 250), (104, 158, 202), 0.5, 8, 22)
    elif name == "umbra":
        img = gradient([(0, (10, 4, 28)), (80, (40, 16, 76)), (130, (96, 38, 120)), (176, (190, 84, 150))])
        stars(rng, img[:110], 60, 0.9)
        # A giant with rings: the far half of them, the globe, the near half
        u, v = x - 328, y - 56
        a = -0.30
        ru, rv = u * np.cos(a) + v * np.sin(a), (-u * np.sin(a) + v * np.cos(a)) / 0.22
        d = np.hypot(ru, rv)
        ring = ((d > 38) & (d < 62) & ~((d > 49) & (d < 51.5))) * (0.62 + 0.25 * np.sin(d * 0.9))
        for front in (False, True):
            if front:
                globe(img, 328, 56, 29, ((92, 44, 120), (226, 146, 170)), light=(-0.62, 0.30), bands=13, seed=7, rim=(255, 170, 220), air=1.5, rough=0.2)
            mix(img, rgb(222, 180, 206), ring * ((rv > 0) == front) * np.clip(1.1 - (u > 6) * 0.35, 0, 1))
        far = ridge(rng, 150, 22, 90, 5)
        land(img, far, (92, 40, 116), (150, 70, 140), slopes(rng, far, 0.3))
        top = ridge(rng, 159, 5, 60, 3, w=256)
        for _ in range(11):  # crystal spires
            c, tall, wd = rng.integers(256), rng.integers(10, 30), rng.integers(4, 8)
            dx = (np.arange(SW) - c + 128) % 256 - 128
            top = np.minimum(top, 159 - tall * np.clip(1.15 - np.abs(dx) / wd, 0, 1) ** 0.6 * (np.abs(dx) < wd))
        steep = np.gradient(top)[None]
        lit = np.where(steep < -0.6, 1.8, np.where(steep > 0.6, 0.7, 0.95)) * np.clip((186 - y) / 26, 0, 1)
        land(img, top, (58, 22, 92), (40, 16, 68), np.maximum(lit, 0.75))
        img[HORIZON:] = rgb(30, 12, 51)
    elif name == "arena":
        img = gradient([(0, (28, 28, 62)), (56, (104, 66, 88)), (104, (208, 120, 82)), (142, (252, 190, 104)), (176, (255, 224, 150))])
        stars(rng, img[:40], 12, 0.5)
        d = np.hypot(x - 152, y - 104)
        img += rgb(255, 150, 70) * (np.clip(1 - (d - 22) / 24, 0, 1) ** 2 * (d > 21))[..., None] * 0.32
        mix(img, rgb(255, 244, 196), np.clip(22.5 - d, 0, 1))
        n = fbm(rng, SW, 4, 70, 3)[0]
        step = np.convolve(np.tile(np.floor(smooth(n, 0.42, 0.62) * 2.99) / 2, 3), np.ones(5) / 5, "same")[SW:2 * SW]
        mesa = 150 - step * 30 - fbm(rng, SW, 4, 8, 2)[0] * 3
        land(img, mesa, (150, 74, 62), (214, 134, 84), 1 + 0.13 * np.sin(y * 0.8 + fbm(rng, SW, SH, 50, 2) * 4) + (fbm(rng, SW, SH, 6, 2) - 0.5) * 0.3)
        dune = ridge(rng, 159, 14, 128, 2, w=256)
        near_hills(rng, img, dune, (238, 172, 98), (150, 86, 56), 1.0, 60, 24, 45)
    else:  # toxis
        img = gradient([(0, (8, 18, 16)), (70, (28, 54, 26)), (124, (90, 120, 34)), (154, (160, 176, 58)), (176, (206, 206, 96))])
        globe(img, 100, 42, 20, ((90, 104, 50), (180, 180, 96)), light=(0.4, 0.5), seed=12, rough=0.6)
        far = ridge(rng, 150, 24, 80, 5)
        land(img, far, (70, 96, 36), (130, 150, 56), slopes(rng, far, 0.3))
        for c, tall, cap in ((52, 58, 18), (196, 44, 13), (308, 70, 20), (376, 36, 11), (456, 50, 15)):
            dx = (x - c + SW // 2) % SW - SW // 2  # great fungi
            ty = 176 - tall
            stem = (np.abs(dx + 2 * np.sin(y / 11 + c)) < 2.2 + (y - ty) / 26) & (y > ty)
            mix(img, rgb(54, 72, 34), stem * 1.0)
            dome = (dx / cap) ** 2 + ((y - ty) / (cap * 0.62)) ** 2
            hat = (dome < 1) & (y <= ty + 2)
            c2 = rgb(92, 110, 30)[None, None] * (0.45 + 0.9 * np.clip(-(dx / cap) * 0.5 - (y - ty) / cap, 0, 1))[..., None]
            img[hat] = c2[hat] * np.where(((x * 7 + y * 13 + c).astype(int) % 47 < 3), 1.7, 1.0)[hat][:, None]
            img[(np.abs(dx) < cap * 0.86) & (y > ty + 2) & (y < ty + 5)] = rgb(180, 220, 80)
        top = ridge(rng, 159, 9, 50, 4, w=256)
        near_hills(rng, img, top, (40, 62, 26), (20, 32, 16), 0.2)
    return np.clip(img, 0, 255)


# The ground's top line for each of the 32 columns between two towers: planet.c's ground_y
def ground_line():
    ht = [0 if 14 <= c <= 18 else 1 if c in (13, 19) else 2 if (c >> 3) & 1 else 1 for c in range(32)]
    x = np.arange(256)
    line = np.array(ht).repeat(8) * 4.0 + 176  # the picture's line 0 is the screen's 16
    k = np.ones(9) / 9
    return np.convolve(np.tile(line, 3), k, "same")[256:512][x]


GROUND = {
    # crust (lit, and its shade), soil (upper, deep), stones, what grows, the tower's metal (dark, light, lamp)
    "verda": ((116, 200, 84), (44, 124, 62), (104, 70, 46), (42, 28, 26), (138, 104, 74), "grass", (68, 84, 104), (184, 204, 220), (120, 255, 200)),
    "rubra": ((232, 130, 76), (164, 70, 46), (128, 48, 38), (50, 16, 22), (186, 92, 62), "pebbles", (84, 62, 74), (206, 178, 180), (255, 190, 90)),
    "glaci": ((244, 252, 255), (164, 212, 240), (88, 144, 196), (28, 58, 110), (190, 230, 250), "ice", (70, 96, 130), (220, 238, 250), (120, 230, 255)),
    "umbra": ((206, 122, 230), (124, 60, 164), (72, 36, 104), (26, 12, 48), (168, 108, 226), "crystals", (74, 64, 108), (190, 180, 224), (255, 130, 220)),
    "arena": ((255, 220, 134), (222, 160, 82), (170, 104, 56), (84, 44, 32), (214, 156, 96), "dunes", (110, 84, 70), (226, 206, 176), (255, 240, 140)),
    "toxis": ((196, 236, 74), (108, 148, 40), (70, 78, 34), (24, 32, 18), (146, 164, 72), "slime", (74, 84, 66), (184, 200, 166), (200, 255, 90)),
}


def ground_of(name):
    lit, edge, soil, deep, stone, grows, metal, shine, lamp = GROUND[name]
    w, h = 256, 208
    rng = np.random.default_rng(99 + sum(map(ord, name)))
    top = ground_line()
    y, x = np.mgrid[0:h, 0:w].astype(float)
    if grows == "dunes":
        top = top + 1.0 * np.sin(np.arange(w) * 2 * np.pi / 32)
    img, alpha = np.zeros((h, w, 3)), np.zeros((h, w))
    down = y - np.round(top)[None]
    solid = down >= 0
    n = fbm(rng, w, h, 22, 4)
    n = (n + np.roll(n, 128, 1)) / 2
    t = np.clip(down / 30, 0, 1)[..., None]
    body = rgb(*soil) * (1 - t) + rgb(*deep) * t
    body = body * (0.72 + 0.6 * n)[..., None]
    if grows in ("pebbles", "dunes", "ice"):  # layers
        body *= (1 + 0.13 * np.sign(np.sin((down + 5 * n) * (0.9 if grows != "dunes" else 0.6))))[..., None]
    img[solid] = body[solid]
    for _ in range(46):  # stones, lit from above
        cx, cy, r = rng.integers(w), rng.integers(186, 206), rng.uniform(1.2, 3.4)
        dx = (x - cx + w // 2) % w - w // 2
        d = (dx / 1.4) ** 2 + (y - cy) ** 2
        s = (d < r * r) & (down > 5)
        img[s] = (rgb(*stone) * np.clip(0.85 - (y - cy) / r * 0.4, 0.35, 1.3)[..., None])[s]
        if grows == "crystals":
            img[s & (dx < 0)] = rgb(*lit)
    crust = 3 + (fbm(rng, w, 4, 7, 3)[0] * 5).astype(int)
    c = solid & (down < crust[None])
    img[c] = (rgb(*edge) * (1.12 - 0.09 * down)[..., None])[c]
    img[solid & (down < 1.5)] = rgb(*lit)
    alpha[solid] = 1

    def put(px, py, colour):
        px %= w
        if 0 <= py < h:
            img[int(py), int(px)] = colour
            alpha[int(py), int(px)] = 1
    keep_off = set(range(120, 145))
    for cx in range(0, w):  # what grows, above the line
        if cx in keep_off:
            continue
        g = int(np.round(top[cx]))
        r = rng.random()
        if grows == "grass" and r < 0.42:
            for k in range(rng.integers(1, 4)):
                put(cx, g - 1 - k, rgb(*lit) * (0.75 + 0.12 * k))
        elif grows == "grass" and r > 0.985:
            for k in range(5):
                put(cx, g - 1 - k, rgb(*edge))
            put(cx, g - 6, rgb(255, 214, 90)); put(cx - 1, g - 5, rgb(255, 160, 80)); put(cx + 1, g - 5, rgb(255, 160, 80))
        elif grows == "pebbles" and r < 0.06:
            put(cx, g - 1, rgb(*lit)); put(cx + 1, g - 1, rgb(*edge)); put(cx, g - 2, rgb(*lit) * 1.05)
        elif grows in ("ice", "crystals") and r < 0.035:
            tall = rng.integers(4, 10 if grows == "crystals" else 7)
            for k in range(tall):
                wd = max(0, (tall - k) // 3)
                for q in range(-wd, wd + 1):
                    put(cx + q + k // 4, g - 1 - k, rgb(*lit) if q < 0 or wd == 0 else rgb(*edge))
        elif grows == "slime" and r < 0.05:
            tall = rng.integers(2, 6)
            for k in range(tall):
                put(cx, g - 1 - k, rgb(*edge))
            for q in (-1, 0, 1):
                put(cx + q, g - 1 - tall, rgb(*lit))
    if grows == "slime":  # it drips
        for cx in range(0, w, 5):
            for k in range(rng.integers(3, 12)):
                put(cx + int(rng.random() * 2), int(top[cx]) + 2 + k, rgb(*edge) * (1.15 - k * 0.05))
    # The tower, about x 132: a lattice mast on a footing, a lamp at its head. The gun runs up and down it.
    m0, m1, m2 = rgb(*metal) * 0.55, rgb(*metal), rgb(*shine)
    for yy in range(82, 178):
        k = (yy - 82) % 8
        for xx in range(127, 138):
            col = None
            if xx in (127, 137):
                col = m0
            elif xx == 128:
                col = m2
            elif xx in (129, 136):
                col = m1
            elif k == 7:
                col = m1
            elif xx - 130 in (k * 5 // 6, 5 - k * 5 // 6):
                col = m1 * 0.85
            if col is not None:
                put(xx, yy, col)
    for yy, x0, x1 in ((80, 125, 139), (81, 124, 140), (82, 125, 139), (174, 123, 141), (175, 121, 143), (176, 120, 144), (177, 120, 144), (178, 121, 143)):
        for xx in range(x0, x1 + 1):
            put(xx, yy, m2 if yy in (80, 174) else (m0 if yy in (82, 178) else m1))
    for yy, x0, x1 in ((74, 131, 133), (75, 130, 134), (76, 130, 134), (77, 130, 134), (78, 129, 135), (79, 129, 135)):
        for xx in range(x0, x1 + 1):
            put(xx, yy, rgb(*lamp) * (1.0 if xx < 133 else 0.7) if yy < 78 else m1)
    return np.clip(img, 0, 255), alpha > 0


def world(k, name):
    sky, ns = fit(shown(sky_of(name), 0.9), bd.SKY_TILE, bd.WORLD_TILES)
    g, a = ground_of(name)
    g = shown(g, 0.25)
    g[~a] = 0
    full = np.dstack([g, a * 255])
    full, ng = fit(full, 8, bd.GROUND_TILES)
    sky, full = few_colours([sky, full], bd.COLOURS)
    save(IMG / "worlds" / f"{k}_{name}_sky.png", sky)
    save(IMG / "worlds" / f"{k}_{name}_ground.png", full)
    return ns, ng


def save(path, a):
    path.parent.mkdir(parents=True, exist_ok=True)
    Image.fromarray(a.astype("uint8"), "RGBA" if a.shape[2] == 4 else "RGB").save(path, optimize=True)


def main():
    names = sys.argv[1:] or SPACE + list(GROUND)
    for n in names:
        print(n, "tiles before fitting:", space(n) if n in SPACE else world(list(GROUND).index(n), n))


if __name__ == "__main__":
    main()
