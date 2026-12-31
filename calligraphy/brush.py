"""An unseen brush writes ancient 寧 and 靜 in one flowing movement; then the ink blooms and breathes.

Stroke centre lines are traced from the sourced glyphs, so the structure is theirs. The order, the pressure,
the dry streaks and the faint threads between strokes are our interpretation, not a historical record.

python brush.py --notes notes.json --audio track.flac --seal-font seal.ttf --seconds 60 --out clip.mp4
python brush.py ... --still 12 --out still.png
"""
import argparse, json, subprocess, tempfile
import numpy as np
from fontTools.ttLib import TTFont
from numba import njit
from PIL import Image, ImageDraw, ImageFont
from scipy import ndimage as nd
from scipy.spatial import cKDTree
from skimage.graph import route_through_array
from skimage.morphology import skeletonize

ap = argparse.ArgumentParser()
ap.add_argument('--notes', required=True); ap.add_argument('--audio')
ap.add_argument('--oracle-font', default='fonts/oracular.woff2'); ap.add_argument('--seal-font', required=True)
ap.add_argument('--out', required=True); ap.add_argument('--still', type=float)
ap.add_argument('--start', type=float, default=0); ap.add_argument('--seconds', type=float, default=60)
ap.add_argument('--width', type=int, default=1280); ap.add_argument('--fps', type=int, default=24)
ap.add_argument('--crf', type=int, default=18); ap.add_argument('--plan', default='sample')
a = ap.parse_args()
W = a.width; H = W * 9 // 16; K = H / 720
smooth = lambda x: np.clip(x, 0, 1) ** 2 * (3 - 2 * np.clip(x, 0, 1))
rng = np.random.default_rng(7)

def noise(scale, shape=None, r=rng):
    n = nd.gaussian_filter(r.standard_normal(shape or (H, W)), scale, mode='wrap')
    return (n / n.std()).astype(np.float32)

fib = Image.new('L', (W, H), 0); d = ImageDraw.Draw(fib)
for _ in range(1500):
    x, y, an = rng.random() * W, rng.random() * H, rng.random() * 6.28
    pts = []
    for _ in range(12):
        pts.append((x, y)); an += rng.normal(0, .22); x += np.cos(an) * 7 * K; y += np.sin(an) * 7 * K
    d.line(pts, fill=int(rng.integers(60, 200)))
fibre = nd.gaussian_filter(np.asarray(fib, np.float32) / 255, .7 * K)
SLOW = 5  # joy's pace: strokes take five times longer than a quick hand
paper = 247 + .7 * noise(.7) + noise(26 * K) - 7 * fibre
grain = .5 * noise(1.5 * K) + .7 * noise(5 * K) + 4 * (fibre - fibre.mean())
pool = noise(22 * K)
dither = rng.random((H, W, 1)).astype(np.float32)
MH, MW = 90, 480  # mist is soft, so it is worked out small and enlarged
mist_a, mist_b = noise((9, 34), (MH, MW)), noise((5, 20), (MH, MW))

# Strokes as waypoints on the glyph's own skeleton (glyph drawn 1000 units tall), with a weight.
GLYPHS = {
    'shang-ning': ('oracle', '寍', [
        ([(492, 10), (230, 348)], 1.25), ([(492, 40), (766, 335)], 1.35),
        ([(463, 372), (390, 325), (378, 420), (397, 517), (505, 655)], 1.0), ([(467, 462), (397, 517)], .75),
        ([(540, 370), (607, 330), (628, 430), (597, 525), (505, 655)], 1.05), ([(536, 462), (597, 525)], .75),
        ([(300, 562), (455, 826), (552, 826), (707, 562)], 1.3),
        ([(455, 826), (420, 975)], .85), ([(552, 826), (590, 973)], .85), ([(377, 976), (646, 975)], 1.25)]),
    'shang-ning-2': ('oracle', '寧', [
        ([(296, 42), (442, 393), (566, 393), (690, 10)], 1.35), ([(442, 393), (412, 508)], .8),
        ([(566, 393), (592, 483)], .8), ([(384, 525), (412, 508), (592, 483), (620, 500)], 1.0),
        ([(346, 662), (628, 634)], 1.15), ([(490, 655), (418, 988)], 1.4)]),
    'han-ning': ('seal', '寧', [
        ([(440, 42), (440, 58), (135, 473)], 1.2), ([(440, 58), (806, 458)], 1.3),
        ([(328, 150), (265, 240), (393, 308), (455, 362)], .8), ([(381, 192), (393, 308)], .65),
        ([(510, 202), (512, 295), (455, 362)], .65), ([(560, 151), (640, 240), (512, 295)], .8),
        ([(455, 362), (470, 458)], .6), ([(277, 402), (405, 475), (512, 473), (625, 455), (661, 375)], .95),
        ([(270, 497), (247, 640)], .65), ([(405, 475), (402, 632)], .65), ([(515, 473), (518, 627)], .65),
        ([(625, 455), (670, 627)], .65), ([(151, 655), (754, 635)], 1.15),
        ([(236, 749), (728, 729)], 1.05), ([(455, 748), (592, 900), (466, 970)], 1.35)]),
    'han-ning-2': ('seal', '寍', [
        ([(428, 5), (425, 92), (119, 922)], 1.15), ([(425, 92), (796, 914)], 1.25),
        ([(336, 160), (265, 320), (383, 418), (443, 499)], .85), ([(375, 282), (383, 418)], .7),
        ([(520, 171), (637, 330), (517, 384), (443, 499)], .9), ([(515, 279), (517, 384)], .7),
        ([(443, 499), (497, 664)], .9), ([(290, 546), (376, 674), (516, 670), (599, 532)], 1.05),
        ([(291, 725), (279, 843)], .85), ([(376, 674), (380, 950)], .85), ([(516, 670), (522, 945)], .85),
        ([(611, 714), (661, 852)], .85), ([(243, 966), (691, 943)], 1.2)]),
    'han-jing': ('seal', '靜', [
        ([(167, 2), (330, 125), (488, 3)], .95), ([(319, 10), (333, 308)], .9), ([(191, 211), (457, 209)], .75),
        ([(153, 326), (486, 310)], 1.05), ([(211, 442), (228, 497), (231, 726), (195, 976)], 1.05),
        ([(228, 497), (445, 465)], .7), ([(437, 419), (449, 712), (470, 945)], 1.05), ([(318, 595), (365, 593)], .8),
        ([(231, 726), (449, 712)], .7),
        ([(870, 40), (690, 62), (620, 248)], 1.05), ([(690, 62), (733, 230)], .75), ([(816, 48), (855, 226)], .75),
        ([(605, 321), (770, 340), (877, 450), (833, 518)], .9), ([(556, 428), (712, 450), (833, 518)], .75),
        ([(552, 552), (712, 583), (833, 543), (903, 790)], .95), ([(775, 271), (730, 346), (698, 575), (648, 967)], 1.3)]),
}
FONTS = {'oracle': a.oracle_font, 'seal': a.seal_font}

def draw(which, ch, size):
    """The glyph as a mask with its ink `size` units tall, centred in a size x size square."""
    t = TTFont(FONTS[which]); t.flavor = None
    tmp = tempfile.NamedTemporaryFile(suffix='.ttf', delete=False); t.save(tmp.name)
    b = ImageFont.truetype(tmp.name, 900).getbbox(ch)
    f = ImageFont.truetype(tmp.name, int(900 * size / (b[3] - b[1]))); b = f.getbbox(ch)
    im = Image.new('L', (size, size), 0)
    ImageDraw.Draw(im).text((size / 2 - (b[0] + b[2]) / 2, size / 2 - (b[1] + b[3]) / 2), ch, font=f, fill=255)
    return np.asarray(im)

def trace(name):
    which, ch, strokes = GLYPHS[name]
    sk = skeletonize(nd.gaussian_filter((draw(which, ch, 1000) > 127).astype(float), 7) > .5)
    on = np.argwhere(sk); tree = cKDTree(on); cost = np.where(sk, 1, 400)
    out = []
    for pts, weight in strokes:
        px = [tuple(on[tree.query((y, x))[1]]) for x, y in pts]
        path = np.concatenate([route_through_array(cost, p, q)[0] for p, q in zip(px, px[1:])]).astype(float)[:, ::-1]
        n = max(len(path) // 2, 12)
        path = np.stack([np.interp(np.linspace(0, len(path) - 1, n), np.arange(len(path)), path[:, i]) for i in (0, 1)], 1)
        out.append((nd.gaussian_filter1d(path, min(9, n / 8), axis=0, mode='nearest'), weight))
    return out

def hand(p, w, r):
    """How a hand moves along path p. Returns the time (0..1) at each point and the speed (mean 1).

    A single stroke's speed is a skewed bell: a fast rise and a longer settling (Plamondon's lognormal model).
    Curves slow the hand: speed follows curvature to the power -1/3 (the two-thirds power law).
    """
    n = len(p); ds = np.hypot(*np.gradient(p, axis=0).T) + 1e-3; u = np.cumsum(ds); u = (u - u[0]) / (u[-1] - u[0])
    x = u * .93 + .035
    bell = np.exp(-(np.log(x / (1.04 - x)) + .35) ** 2 / 2.6) / (x * (1.04 - x)) ** .15
    turn = np.unwrap(np.arctan2(*np.gradient(p, axis=0).T[::-1]))
    k = np.abs(nd.gaussian_filter1d(turn, 5, order=1)) / ds
    v = (bell / bell.max() + .05) * ((k + .0022) / .0022) ** (-1 / 3)
    v = nd.gaussian_filter1d(v, max(n / 40, 1), mode='nearest')
    v *= 1 + .10 * nd.gaussian_filter1d(r.standard_normal(n), n / 7) * np.sqrt(n / 2)
    v = v.clip(.05 * v.max()); t = np.cumsum(ds / v); t = (t - t[0]) / (t[-1] - t[0])
    return t, v / v.mean()

notes = [(n['t'], n['vel']) for n in json.load(open(a.notes)) if n['kind'] in ('pan', 'bowl')]

STEP = .1; AGES = 200; AGE = np.arange(AGES, dtype=np.float32) * STEP  # a wisp lasts 20 s
LAYERS = [(0, 30), (30, 75), (75, 130), (130, 200)]; SOFT = [1.5, 2.4, 4.2, 7.5]
_e = np.random.default_rng(11)
EDDIES = [(np.cos(q) / l, np.sin(q) / l, _e.uniform(0, 6.28), m) for l, m, k in ((95, 11, 4), (42, 9, 5), (20, 5, 5))
          for q in _e.uniform(0, 6.28, k)]

class Word:
    def __init__(s, name, cx, cy, height, start, end, write=15, stamp=False, phase=0, gain=1, only=None, wisps=.55):
        start = next((n for n, v in notes if start <= n < start + 4 and v > .3), start)  # the first touch lands on a note
        s.start, s.end, s.phase, s.gain = start, end, phase, gain
        r = np.random.default_rng(sum(map(ord, name)) + int(start))  # no two writings are the same
        scale = H * height / 1000
        lines = trace(name)[:only]
        # One movement: the brush swings from stroke to stroke, trailing a thread when the next one is near.
        legs, cost = [], []
        for i, (p, w) in enumerate(lines):
            if i:
                q = legs[-1][0]; gap = np.hypot(*(p[0] - q[-1]))
                unit = lambda z: z / (np.hypot(*z) + 1e-6)
                c1 = q[-1] + unit(q[-1] - q[-6]) * gap * .45; c2 = p[0] - unit(p[5] - p[0]) * gap * .45
                u = np.linspace(0, 1, max(int(gap / 3), 12))[:, None]
                legs.append(((1-u)**3*q[-1] + 3*(1-u)**2*u*c1 + 3*(1-u)*u*u*c2 + u**3*p[0], 0 if 25 < gap < 125 else -1))
                cost.append(.30 + .0011 * gap + (.55 if gap > 300 else 0))  # a longer lift between parts of the word
            legs.append((p, w))
            # Long strokes are written faster than short ones, so time grows slower than length.
            cost.append(.32 + .058 * np.hypot(*np.diff(p, axis=0).T).sum() ** .52 * (.9 + .25 * r.random()))
        # `write` is the time a quick hand would need. Lifts slow down less, so the page never seems stuck.
        cost = np.array(cost) / sum(cost) * write * np.where([w > 0 for _, w in legs], SLOW, SLOW * .4)
        at = start + np.concatenate([[0], np.cumsum(cost)]); s.written = at[-1]
        g = 70  # units of room around the word
        pts = np.concatenate([p for p, _ in legs])
        x0 = int(max(W * cx + (pts[:, 0].min() - 500 - g) * scale, 0)); x1 = int(min(W * cx + (pts[:, 0].max() - 500 + g) * scale, W))
        y0 = int(max(H * cy + (pts[:, 1].min() - 500 - g) * scale, 0)); y1 = int(min(H * cy + (pts[:, 1].max() - 500 + g) * scale, H))
        s.box = np.s_[y0:y1, x0:x1]
        gr, s.pool = grain[s.box], pool[s.box]
        s.legs = []
        for (p, w), t0, t1 in zip(legs, at, at[1:]):
            q = np.stack([(W * cx + (p[:, 0] - 500) * scale) - x0, (H * cy + (p[:, 1] - 500) * scale) - y0], 1)
            n = len(q); u = np.linspace(0, 1, n)
            if w < 0: continue
            tm, v = hand(p, w, r)
            if w:
                # A slow brush spreads and a fast one thins, so the width comes from the motion itself.
                size = np.hypot(*np.diff(p, axis=0).T).sum()
                half = 27 * nd.gaussian_filter1d(v, n / 22, mode='nearest').clip(.25, 3) ** -.42
                half = np.minimum(half, 40) * w * (.62 + .38 * min(size / 420, 1))
                half *= .58 + .42 * smooth(u * size / 55)                       # the tip lands, then the belly
                lift = .30 if size > 260 else .14
                half *= 1 - .90 * smooth((u - 1 + lift) / lift) ** 1.3          # lifting to a point
                dry = (.05 + .95 * smooth((u - .40) / .55) * min(size / 480, 1)) * v.clip(.6, 1.5) ** .5 * (.6 + .6 * r.random())
            else:
                half = np.maximum(1.8 + 5 * np.abs(2 * u - 1) ** 3, 1.1 / scale); dry = np.full(n, .2)
            half = half.clip(1) * scale
            m = int(half.max() * 1.4 + 4)
            bx = np.s_[max(int(q[:, 1].min()) - m, 0):int(q[:, 1].max()) + m, max(int(q[:, 0].min()) - m, 0):int(q[:, 0].max()) + m]
            hh, ww = s.pool[bx].shape
            yy, xx = np.mgrid[:hh, :ww]; gx = np.stack([xx + bx[1].start, yy + bx[0].start], -1).reshape(-1, 2)
            dist, k = cKDTree(q).query(gx, distance_upper_bound=m); ok = k < n; k = np.where(ok, k, 0)
            tan = np.gradient(q, axis=0); tan /= np.hypot(*tan.T)[:, None] + 1e-6
            off = ((gx - q[k]) * np.stack([-tan[k][:, 1], tan[k][:, 0]], 1)).sum(1)
            v = off / half[k]; lane = (off / half.max()).clip(-1.1, 1.1)
            # Bristles keep their lane along the stroke, and gaps open between them as the brush runs dry.
            tex = nd.gaussian_filter(r.standard_normal((72, n)), (1.0, 30), mode='nearest'); tex /= tex.std()
            b = nd.map_coordinates(tex, [(lane + 1.1) * 32, k], order=1)
            edge = (half[k] - dist) + gr[bx].ravel() * (.55 if w else .1) * K + np.minimum(b, 0) * dry[k] * 1.6 * K
            body = smooth(edge / (1.6 * K) + .5) * smooth((b + 2.7 - 2.6 * dry[k]) / .9)
            tone = .90 + .08 * np.abs(v).clip(0, 1) ** 3 + .02 * b.clip(-2, 2) if w else .42
            ink = np.where(ok, body * tone, 0).reshape(hh, ww).astype(np.float32)
            when = t0 + (t1 - t0) * tm
            s.legs.append((bx, ink, (when[k] + .035 * SLOW * np.abs(b)).reshape(hh, ww).astype(np.float32), t0, t1))
        s.full = np.zeros(s.pool.shape, np.float32); s.arrive = np.full(s.pool.shape, s.written, np.float32)
        for bx, ink, when, *_ in s.legs:
            s.arrive[bx] = np.where(ink > s.full[bx], when, s.arrive[bx]); s.full[bx] = np.maximum(s.full[bx], ink)
        # Bleed follows the nearest ink, so the bloom trails the brush.
        i = nd.distance_transform_edt(s.full < .3, return_distances=False, return_indices=True)
        s.arrive = nd.gaussian_filter(s.arrive[tuple(i)], 3 * K)
        warp = nd.gaussian_filter(s.full, 2.2 * K)
        s.bleed = smooth((warp * (1 + .22 * gr) - .14) / .72) * .9
        s.halo = nd.gaussian_filter(s.full, 8 * K); s.melt = nd.gaussian_filter(s.full, 22 * K)
        s.wisps(legs, at, r, scale, cx, cy, wisps)
        s.stamp = None
        if stamp:
            n = int(44 * K); m = int(n * 1.72); h = int(n * .80)
            red = np.zeros((m, n), np.float32); red[2:-2, 2:-2] = 1
            for ch, y in (('寧', .275), ('靜', .725)):
                c = draw('seal', ch, 600); c = c[:, np.flatnonzero(c.max(0))[0]:np.flatnonzero(c.max(0))[-1] + 1]
                c = np.asarray(Image.fromarray(c).resize((h, h), Image.LANCZOS), np.float32) / 255
                yy = int(m * y - h / 2); xx = (n - h) // 2; red[yy:yy + h, xx:xx + h] -= c * 1.1
            rr = np.random.default_rng(3)
            red = nd.gaussian_filter(red.clip(0, 1), .35 * K) + .10 * noise(1.2 * K, (m, n), rr)
            red = smooth((red - .30) / .35) * (.90 + .06 * noise(5 * K, (m, n), rr)).clip(0, 1)
            X = int(x1 - g * scale * .8); Y = int(y1 - g * scale - m)
            s.stamp = (np.s_[Y:Y + m, X:X + n], red)

    def wisps(s, legs, at, r, scale, cx, cy, amount):
        """Threads of ink that lift off the wet strokes. Each follows a fixed curling path and sways as it goes,
        so any frame can be drawn on its own."""
        s.amount = amount
        P, T = [], []
        for (p, w), t0, t1 in zip(legs, at, at[1:]):
            if w <= 0: continue
            tm = hand(p, w, r)[0]
            for _ in range(max(int(np.hypot(*np.diff(p, axis=0).T).sum() / 55), 1)):
                k = r.integers(len(p)); a0 = r.uniform(0, 6.28)
                for j in range(5):  # neighbours travel together as a ribbon
                    P.append(p[min(k + j * 2, len(p) - 1)] + r.normal(0, 3, 2)); T.append((t0 + (t1 - t0) * tm[k], a0 + j * .13, r.uniform(.6, 1)))
        s.T = np.array(T, np.float32)
        x = np.stack([W * cx + (np.array(P)[:, 0] - 500) * scale, H * cy + (np.array(P)[:, 1] - 500) * scale], 1) / K
        path = [x]
        for i in range(AGES - 1):  # drift up and to the right, curling through a still field of eddies
            X, Y = path[-1].T; v = np.zeros_like(x)
            for kx, ky, ph, m in EDDIES:
                c = np.cos(kx * X + ky * Y + ph) * m; v += np.stack([c * ky, -c * kx], 1) / np.hypot(kx, ky)
            path.append(path[-1] + (v + [5.5, -5.0]) * smooth((i + 3) / 14) * STEP)
        s.path = np.stack(path, 1).astype(np.float32)

    def smoke(s, t, acc):
        """Add this word's wisps to acc, one half-size layer per range of ages."""
        if not s.amount or t < s.start: return
        sway = np.stack([np.sin(.42 * t - .33 * AGE[None] + s.T[:, 1:2]), np.cos(.31 * t - .27 * AGE[None] + 1.7 * s.T[:, 1:2])], -1)
        pos = (s.path + sway * (AGE ** 1.25 * .75)[None, :, None]) * K / 2
        born = t - AGE[None] - s.T[:, :1]  # how long after the brush passed this bit of ink left the stroke
        rate = smooth(born / 1.5) * (.38 + .62 * np.exp(-np.maximum(born, 0) / 14)) * smooth((s.end + 5 - (t - AGE[None])) / 5)
        rate = rate * s.T[:, 2:3] * (1 - AGE / AGE[-1])[None] ** 1.4 * smooth(AGE / 1.2)[None] * s.amount * s.gain
        h, w = H // 2, W // 2
        for i, (a0, a1) in enumerate(LAYERS):
            x, y, m = pos[:, a0:a1, 0].ravel(), pos[:, a0:a1, 1].ravel(), rate[:, a0:a1].ravel()
            ok = (m > .003) & (x >= 0) & (y >= 0) & (x < w - 1) & (y < h - 1); x, y, m = x[ok], y[ok], m[ok]
            xi, yi = x.astype(int), y.astype(int); fx, fy = x - xi, y - yi
            for dx, dy, q in ((0, 0, (1-fx)*(1-fy)), (1, 0, fx*(1-fy)), (0, 1, (1-fx)*fy), (1, 1, fx*fy)):
                acc[i] += np.bincount((yi + dy) * w + xi + dx, q * m, h * w).reshape(h, w)

    def live(s, t): return s.start <= t <= s.end + 11
    def out(s, t): return smooth((t - s.end) / 11)

    def ink(s, t, note):
        age = smooth((t - s.arrive - .3) / 9)
        breath = .5 - .5 * np.cos(2 * np.pi * t / 10 + s.phase)
        if t < s.written + 1:
            sharp = np.zeros_like(s.full)
            for bx, ink, when, t0, t1 in s.legs:
                if t < t0: break
                now = ink if t > t1 + 2 else ink * smooth((t - when) / (.07 * SLOW))
                sharp[bx] = np.maximum(sharp[bx], now)
        else: sharp = s.full
        wet = 1 - smooth((t - s.arrive) / 7)  # fresh ink is blacker, then settles
        tone = .95 + .05 * wet + .16 * note + .03 * s.pool.clip(-1.5, 1.5) - .05 * breath
        ink = np.maximum(sharp, s.bleed * age * (.55 + .35 * breath)) * tone + s.halo * age * (.07 + .10 * breath) * (1 - sharp)
        o = s.out(t); gone = smooth(o * 1.6 - .3 - .10 * s.pool)
        return s.gain * (ink * (1 - gone) + s.melt * .30 * np.sin(np.pi * o))

def sample():
    return [Word('shang-ning', .5, .5, .66, 2, 36, write=17, stamp=True),
            Word('han-ning', .5, .5, .70, 42, 1e4, write=20, stamp=True)]
def close():
    return [Word('shang-ning', .5, .60, 1.25, 1, 1e4, write=14, only=7, wisps=1.3)]
def words_only():
    return [Word(n, .11 + .195 * i, .5, .36, -30, 1e4, write=15) for i, n in enumerate(GLYPHS)]
def film():
    """30 minutes. The slow writing is the event; words come closer together early on and further apart later."""
    J, N, S = 'han-jing', 'han-ning', dict(stamp=True)
    plan = [  # name, x, y, height, start, end, quick-hand seconds of writing (times SLOW), extras
        ('shang-ning', .5, .5, .68, 2, 112, 17, S), ('shang-ning-2', .5, .5, .68, 122, 218, 13, S),
        ('han-ning-2', .5, .5, .70, 228, 360, 19, S),
        ('shang-ning', .5, .60, 1.25, 370, 500, 14, dict(only=7, wisps=1.3)),  # inside the ink
        (N, .5, .5, .70, 512, 660, 20, S), (J, .5, .5, .66, 672, 838, 22, S),
        (N, .5, .27, .42, 850, 1110, 20, {}), (J, .5, .735, .40, 946, 1112, 22, dict(stamp=True, phase=np.pi)),
        ('shang-ning', .5, .5, .90, 1122, 1398, 12, dict(gain=.24, phase=np.pi, wisps=1.2)), (N, .5, .47, .36, 1186, 1392, 22, S),
        (J, .68, .5, .46, 1412, 1768, 28, S)]
    t0, t1 = (a.still, a.still) if a.still is not None else (a.start, a.start + a.seconds)
    return [Word(n, x, y, h, s, e, write=w, **k) for n, x, y, h, s, e, w, k in plan if s <= t1 + 5 and e + 26 >= t0]

PLANS = {'sample': sample, 'close': close, 'words': words_only, 'film': film}
words = PLANS[a.plan]()

def mist(t):
    """Two slow banks of fog sliding past each other, thicker low on the page."""
    yy, xx = np.mgrid[:MH, :160].astype(np.float32)
    f = nd.map_coordinates(mist_a, [yy + 1.5 * np.sin(t / 37), xx + t * .9], order=1, mode='grid-wrap') \
        + .8 * nd.map_coordinates(mist_b, [yy, xx - t * .5 + 90], order=1, mode='grid-wrap')
    f = smooth((f + .5) / 3.2) * (.35 + .65 * smooth((yy / MH - .15) / .6))
    return np.asarray(Image.fromarray(f.astype(np.float32)).resize((W, H), Image.BICUBIC)) * .30

@njit(fastmath=True, cache=True)
def compose(out, paper, fog, ink, red, dither, lamp):
    """Paper, then mist, ink, seal and lamplight, one pixel at a time."""
    tint = (0., -1.5, -6.); mist = (150., 156., 164.); black = (20., 19., 23.); seal = (176., 38., 28.)
    for y in range(out.shape[0]):
        for x in range(out.shape[1]):
            f, k, r = fog[y, x], ink[y, x], red[y, x]
            for c in range(3):
                v = (paper[y, x] + tint[c]) * (1 - f) + mist[c] * f
                v = v * (1 - k) + black[c] * k
                v = (v * (1 - r) + seal[c] * r) * lamp[c] + dither[y, x]
                out[y, x, c] = int(min(max(v, 0.), 255.))

WISP = .85
def frame(t):
    e = sum(v * (1 - np.exp(-(t - s) / .2)) * np.exp(-(t - s) / 2) for s, v in notes if 0 < t - s < 13)
    ink = np.zeros((H, W), np.float32)
    for w in words:
        if w.live(t): ink[w.box] += w.ink(t, np.tanh(e * .7) - .3)
    acc = np.zeros((4, H // 2, W // 2))
    for w in words:
        if t < w.end + 26: w.smoke(t, acc)
    if acc.any():
        soft = sum(nd.gaussian_filter(l.astype(np.float32), g * K / 2) for l, g in zip(acc, SOFT))
        soft = np.asarray(Image.fromarray(.62 * (1 - np.exp(-soft * WISP * K * K))).resize((W, H), Image.BICUBIC))
        ink = 1 - (1 - ink) * (1 - soft.clip(0, 1))
    ink = ink.clip(0, .97).astype(np.float32)
    red = np.zeros((H, W), np.float32)
    for w in words:
        if w.stamp and w.written + 1.5 < t and w.live(t):
            red[w.stamp[0]] = w.stamp[1] * (smooth((t - w.written - 1.5) / .5) * (1 - w.out(t)))
    lamp = np.ones(3)
    if a.plan == 'film':  # white until 11:40, then a lamp slowly turned down until 28:20
        lamp = (1 - .70 * smooth((t - 700) / 1000)) ** np.array([1, 1.17, 1.45])
    out = np.empty((H, W, 3), np.uint8)
    compose(out, paper.astype(np.float32), mist(t).astype(np.float32), ink, red, dither[..., 0], lamp)
    return out

if a.still is not None:
    Image.fromarray(frame(a.still)).save(a.out)
else:
    cmd = ['ffmpeg', '-y', '-v', 'error', '-f', 'rawvideo', '-pix_fmt', 'rgb24', '-s', f'{W}x{H}', '-r', str(a.fps), '-i', '-']
    if a.audio: cmd += ['-ss', str(a.start), '-i', a.audio, '-af', f'afade=t=in:d=1,afade=t=out:st={a.seconds-3}:d=3', '-c:a', 'aac', '-b:a', '192k']
    cmd += ['-t', str(a.seconds), '-vf', 'scale=out_color_matrix=bt709:out_range=tv', '-colorspace', 'bt709', '-color_primaries', 'bt709', '-color_trc', 'bt709', '-c:v', 'libx264', '-crf', str(a.crf), '-pix_fmt', 'yuv420p', '-movflags', '+faststart', a.out]
    p = subprocess.Popen(cmd, stdin=subprocess.PIPE)
    for i in range(int(a.seconds * a.fps)): p.stdin.write(frame(a.start + i / a.fps).tobytes())
    p.stdin.close(); raise SystemExit(p.wait())
