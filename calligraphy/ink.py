"""Ink-on-rice-paper calligraphy that blooms, breathes and answers the handpan.

python ink.py --look parts --notes notes.json --audio track.mp3 --seal-font seal.ttf --out clip.mp4
python ink.py ... --still 12 --out still.png
--look film is the 30-minute video; render it in pieces with --start and --seconds.
Looks: film, parts, melt, pair, close, echo, dusk (see LOOKS at the bottom).
"""
import argparse, json, subprocess, tempfile
import numpy as np
from fontTools.ttLib import TTFont
from PIL import Image, ImageDraw, ImageFont
from scipy import ndimage as nd

ap = argparse.ArgumentParser()
ap.add_argument('--notes', required=True); ap.add_argument('--audio')
ap.add_argument('--oracle-font', default='fonts/oracular.woff2')
ap.add_argument('--seal-font', required=True)
ap.add_argument('--out', required=True); ap.add_argument('--still', type=float)
ap.add_argument('--width', type=int, default=1280); ap.add_argument('--fps', type=int, default=24)
ap.add_argument('--seconds', type=float, default=22)
ap.add_argument('--offset', type=float, default=6, help='where in the track the clip starts')
ap.add_argument('--look', default='parts')
ap.add_argument('--start', type=float, default=0, help='first second to render')
ap.add_argument('--crf', type=int, default=17)
a = ap.parse_args()
W = a.width; H = W * 9 // 16; K = H / 720
rng = np.random.default_rng(7)
smooth = lambda x: np.clip(x, 0, 1) ** 2 * (3 - 2 * np.clip(x, 0, 1))

def noise(scale):
    n = nd.gaussian_filter(rng.standard_normal((H, W)), scale, mode='wrap')
    return (n / n.std()).astype(np.float32)

# Paper: fine tooth plus long soft fibres. The fibres also steer the ink's edge.
fib = Image.new('L', (W, H), 0); d = ImageDraw.Draw(fib)
for _ in range(1500):
    x, y, an = rng.random() * W, rng.random() * H, rng.random() * 6.28
    pts = []
    for _ in range(12):
        pts.append((x, y)); an += rng.normal(0, .22); x += np.cos(an) * 7 * K; y += np.sin(an) * 7 * K
    d.line(pts, fill=int(rng.integers(60, 200)))
fibre = nd.gaussian_filter(np.asarray(fib, np.float32) / 255, .7 * K)
paper = 247 + .7 * noise(.7) + 1.0 * noise(26 * K) - 7 * fibre
wob = .9 * noise(1.8 * K) + 1.6 * noise(6 * K) + 8 * (fibre - fibre.mean())
flow = 26 * noise(16 * K) + 9 * noise(4 * K)
pool = noise(22 * K)

def font(path, size):
    t = TTFont(path); t.flavor = None
    f = tempfile.NamedTemporaryFile(suffix='.ttf', delete=False); t.save(f.name)
    return ImageFont.truetype(f.name, size)

def glyph(path, ch, cx, cy, height):
    """Draw ch so its ink is `height` tall and centred on (cx, cy)."""
    f = font(path, 400); b = f.getbbox(ch); f = font(path, int(400 * height / (b[3] - b[1])))
    b = f.getbbox(ch); im = Image.new('L', (W, H), 0)
    ImageDraw.Draw(im).text((cx - (b[0] + b[2]) / 2, cy - (b[1] + b[3]) / 2), ch, font=f, fill=255)
    return np.asarray(im) > 127

class Word:
    """A glyph whose parts bloom in turn from drops of ink, then melt away."""
    def __init__(s, mask, start, end, parts=None, gap=2.6, thin=0, gain=1, phase=0, soft=0, pace=1):
        s.pace = pace
        lab, n = nd.label(mask, np.ones((3, 3)))
        order = parts(lab, n) if parts else [list(range(1, n + 1))]
        s.start, s.end, s.gain, s.phase, s.soft = start, end, gain, phase, soft
        s.arrive = np.full((H, W), 1e6, np.float32)
        for i, ids in enumerate(order):
            m = np.isin(lab, ids); ys, xs = np.nonzero(m)
            j = np.argmin((xs - xs.mean()) ** 2 + (ys - ys.min()) ** 2)
            yy, xx = np.ogrid[:H, :W]
            r = np.hypot(xx - xs[j], yy - ys[j]) / K
            near = nd.distance_transform_edt(~m)
            own = near < 26 * K
            t = start + i * gap + np.maximum(r + flow, 0) / 62 * pace
            s.arrive = np.where(own & (near <= getattr(s, 'near', 1e6)), t, s.arrive).astype(np.float32)
            s.near = np.minimum(getattr(s, 'near', 1e6), near)
        sd = (nd.distance_transform_edt(~mask) - nd.distance_transform_edt(mask)) / K + thin
        s.sd = nd.gaussian_filter(sd, 1.2 * K).astype(np.float32)
        s.halo = nd.gaussian_filter(mask.astype(np.float32), 9 * K)
        s.melt = nd.gaussian_filter(mask.astype(np.float32), 24 * K)
        # Only the area the ink can reach is computed each frame.
        ys, xs = np.nonzero(mask); g = int(100 * K)
        s.box = np.s_[max(ys.min() - g, 0):ys.max() + g, max(xs.min() - g, 0):xs.max() + g]
        for k in ('arrive', 'sd', 'halo', 'melt'): setattr(s, k, getattr(s, k)[s.box].copy())
        s.wob, s.pool = wob[s.box], pool[s.box]

    def ink(s, t, note):
        if t < s.start or t > s.end + 6 * s.pace: return None
        wet = smooth((t - s.arrive) / (2.2 * s.pace))
        age = np.clip((t - s.arrive) / 9, 0, 1)
        breath = .5 - .5 * np.cos(2 * np.pi * t / 10 + s.phase)  # one breath is 10 s, like the music
        spread = 1.0 * age + 1.3 * breath
        core = smooth((spread + 1.6 - s.sd - s.wob * (.35 + .25 * age)) / (3.4 + s.soft))
        tone = .70 + .05 * s.pool.clip(-1.5, 1.5) + .24 * note - .05 * breath
        ink = core * tone + (1 - core) * s.halo * (.16 + .10 * breath)
        out = smooth((t - s.end) / (6 * s.pace))
        gone = smooth(out * 1.6 - .3 - .10 * s.pool)
        return s.gain * (wet * (ink * (1 - gone)) + s.melt * .30 * np.sin(np.pi * out))

def roof_heart_bowl(lab, n):
    """寍 reads top to bottom: roof, heart, bowl."""
    c = nd.center_of_mass(lab > 0, lab, range(1, n + 1)); box = nd.find_objects(lab)
    by_top = sorted(range(n), key=lambda i: box[i][0].start)
    roof, bowl = by_top[0], max(range(n), key=lambda i: box[i][0].stop)
    return [[roof + 1], [i + 1 for i in range(n) if i not in (roof, bowl)], [bowl + 1]]

def sides(lab, n):
    """靜 gathers as its two halves: 青, then 爭."""
    c = nd.center_of_mass(lab > 0, lab, range(1, n + 1)); mid = np.nonzero(lab)[1].mean()
    return [p for p in ([i + 1 for i in range(n) if c[i][1] < mid], [i + 1 for i in range(n) if c[i][1] >= mid]) if p]

def oracle(cx, cy, h, *t, ch='寍', **k): return Word(glyph(a.oracle_font, ch, W * cx, H * cy, H * h), *t, roof_heart_bowl if ch == '寍' else None, **k)
def seal(ch, cx, cy, h, *t, **k): return Word(glyph(a.seal_font, ch, W * cx, H * cy, H * h), *t, sides if ch == '靜' else None, thin=1.6, **k)

NEVER = 1e4

def film():
    """30 minutes, cut to the music's sections: open, shadow, warmth, hush, light, rest."""
    p = dict(pace=1.8)
    plan = [  # start, end, how to make it
        (10, 210, lambda t: oracle(.5, .5, .58, *t, gap=10, **p)),           # Shang: roof, heart, bowl, one breath each
        (222, 390, lambda t: oracle(.5, .5, .56, *t, ch='寧', **p)),          # Shang
        (402, 600, lambda t: seal('寍', .5, .5, .56, *t, **p)),               # Han seal
        (612, 810, lambda t: seal('寧', .5, .5, .58, *t, **p)),               # Han seal
        (822, 1070, lambda t: seal('靜', .5, .5, .52, *t, gap=10, **p)),      # hush
        (1082, 1320, lambda t: seal('寧', .5, .285, .37, *t, **p)),           # light: the pair, breathing in turn
        (1092, 1322, lambda t: seal('靜', .5, .715, .36, *t, gap=5, phase=np.pi, **p)),
        (1335, 1562, lambda t: oracle(.5, .5, .92, *t, gap=5, gain=.27, soft=16, phase=np.pi, **p)),  # echo
        (1360, 1558, lambda t: seal('寧', .5, .5, .34, *t, **p)),
        (1575, 1770, lambda t: seal('靜', .71, .5, .34, *t, gap=10, **p)),    # rest
    ]
    return [f((s, e)) for s, e, f in plan if s <= a.start + a.seconds and e + 12 >= a.start]

LOOKS = {
    'film': (film, 1, .28),  # name: (words, light at the start, light at the end)
    'parts': (lambda: [oracle(.5, .5, .56, .5, NEVER, gap=4)], 1, 1),
    'melt': (lambda: [oracle(.5, .5, .58, -9, 5), seal('寧', .5, .5, .58, 8, NEVER)], 1, 1),
    'pair': (lambda: [seal('寧', .5, .285, .37, .5, NEVER), seal('靜', .5, .715, .36, 3.5, NEVER, phase=np.pi)], 1, 1),
    'close': (lambda: [oracle(.5, .62, 1.7, -2, NEVER, gap=3, soft=5)], 1, 1),
    'echo': (lambda: [oracle(.5, .5, .92, -6, NEVER, gain=.17, soft=16, phase=np.pi), seal('寧', .5, .5, .34, 3, NEVER)], 1, 1),
    'dusk': (lambda: [seal('靜', .71, .5, .34, .5, NEVER)], .62, .28),
}
make, light0, light1 = LOOKS[a.look]
words = make()
if a.look == 'film': a.offset = 0
notes = [(n['t'] - a.offset, n['vel']) for n in json.load(open(a.notes)) if n['kind'] in ('pan', 'bowl')]

dither = rng.random((H, W, 1)).astype(np.float32)  # hides banding on the dim page

def frame(t):
    # Fast enough to feel the strike, slow to let go; never flashes.
    e = sum(v * (1 - np.exp(-(t - s) / .25)) * np.exp(-(t - s) / 2.2) for s, v in notes if 0 < t - s < 14)
    ink = np.zeros((H, W), np.float32)
    for w in words:
        i = w.ink(t, np.tanh(e * .8))
        if i is not None: ink[w.box] += i
    ink = ink.clip(0, .97)
    dark = np.array([22, 21, 24], np.float32)
    tint = np.array([0, -1.5, -6], np.float32)
    img = (paper[..., None] + tint) * (1 - ink[..., None]) + dark * ink[..., None]
    # Dimming also warms the page, like a lamp being turned down.
    u = (t - 700) / 1000 if a.look == 'film' else t / a.seconds  # film: white until 11:40, dim by 28:20
    f = light0 + (light1 - light0) * smooth(u)
    img *= f ** np.array([1, 1.17, 1.45], np.float32)
    return np.clip(img + dither, 0, 255).astype(np.uint8)

if a.still is not None:
    Image.fromarray(frame(a.still)).save(a.out)
else:
    cmd = ['ffmpeg', '-y', '-v', 'error', '-f', 'rawvideo', '-pix_fmt', 'rgb24', '-s', f'{W}x{H}', '-r', str(a.fps), '-i', '-']
    if a.audio: cmd += ['-ss', str(a.offset + a.start), '-i', a.audio, '-af', f'afade=t=in:d=1,afade=t=out:st={a.seconds-3}:d=3', '-c:a', 'aac', '-b:a', '192k']
    cmd += ['-t', str(a.seconds), '-c:v', 'libx264', '-crf', str(a.crf), '-pix_fmt', 'yuv420p', '-movflags', '+faststart', a.out]
    p = subprocess.Popen(cmd, stdin=subprocess.PIPE)
    for i in range(int(a.seconds * a.fps)): p.stdin.write(frame(a.start + i / a.fps).tobytes())
    p.stdin.close(); raise SystemExit(p.wait())
