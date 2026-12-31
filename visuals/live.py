"""Paint the living sand garden onto layers rendered once in Blender, so long videos never repeat.
usage: live.py LAYERS_DIR NOTES.json OUT.mp4 START END [FPS] [T1,T2,T3]     (audio: the .mp3 next to NOTES.json)
T1,T2,T3 are the middles of the three light changes in seconds (default 1500,3000,4500); each takes 600 s,
or a third of the gap between them when they are closer. The camera is fixed, so each pixel always sees
the same patch of ground; per frame we work out height, slope, self-shadow and line of sight from the sound."""
import sys, json, math, subprocess, time, numpy as np, numba as nb, sound, field as F
from scipy.ndimage import gaussian_filter, gaussian_filter1d, map_coordinates
BOUNCE, DIRECT, TINT = .32, .72, np.array([.22, 0., -.20])      # light in the shadows, direct light, warmth of light between grains; fitted to Blender
LV = 5
ss = lambda a, b, x: (lambda t: t*t*(3-2*t))(np.clip((np.asarray(x, float)-a)/(b-a), 0, 1))

@nb.njit(parallel=True, fastmath=True, cache=True)
def shade(h, lx, ly, lz, d, out):
    H, W = h.shape; lh = math.hypot(lx, ly); ux, uy = lx/lh, ly/lh; tl = lz/lh; n = 26 if tl > .35 else 40
    ox = np.array([int(round(ux*2*k)) for k in range(n)]); oy = np.array([int(round(uy*2*k)) for k in range(n)]); inv = np.array([0.]+[1/(2*k*d) for k in range(1, n)])
    for y in nb.prange(1, H-1):
        for x in range(1, W-1):
            m = 0.; h0 = h[y, x]
            for k in range(1, n):
                j, i = y+oy[k], x+ox[k]
                if j < 0 or i < 0 or j >= H or i >= W: break
                m = max(m, (h[j, i]-h0)*inv[k])
            gx, gy = (h[y, x+1]-h[y, x-1])/(2*d), (h[y+1, x]-h[y-1, x])/(2*d)
            out[y, x] = BOUNCE+DIRECT*max(0., lz-gx*lx-gy*ly)/math.sqrt(1+gx*gx+gy*gy)/lz*max(0., 1-max(0., m-tl)/.03)

@nb.njit(parallel=True, fastmath=True, cache=True)
def halve(a, b):
    for y in nb.prange(b.shape[0]):
        for x in range(b.shape[1]): b[y, x] = .25*(a[2*y, 2*x]+a[2*y+1, 2*x]+a[2*y, 2*x+1]+a[2*y+1, 2*x+1])

@nb.njit(fastmath=True, inline='always')
def tap(a, y, x):
    H, W = a.shape; y = min(max(y, 0.), H-1.001); x = min(max(x, 0.), W-1.001); j, i = int(y), int(x); v, u = y-j, x-i
    return (a[j, i]*(1-u)+a[j, i+1]*u)*(1-v)+(a[j+1, i]*(1-u)+a[j+1, i+1]*u)*v

@nb.njit(parallel=True, fastmath=True, cache=True)
def look(h, pyr, py, px, gy, gx, vy, vx, my, mx, ny, nx, lv, top, bot, res):
    """what each sand pixel sees: follow the line of sight down to the relief, then average over the pixel's footprint"""
    nc = len(pyr)//LV
    for q in nb.prange(len(py)):
        l = int(lv[q]); f = lv[q]-l
        for c in range(nc): res[c, q] = 0
        for t, r in ((-.36, .12), (-.12, -.36), (.12, .36), (.36, -.12)):               # four lines of sight per pixel, so crests stay smooth
            y0, x0 = gy[q]+my[q]*t+ny[q]*r, gx[q]+mx[q]*t+nx[q]*r; pz, pd, z = top, 1e-6, 0.
            for k in range(1, 9):
                z = top-(top-bot)*k/8; d = z-tap(h, y0+vy[q]*z, x0+vx[q]*z)
                if d <= 0: z = pz-(pz-z)*pd/(pd-d+1e-12); break
                pz, pd = z, d
            y, x = y0+vy[q]*z, x0+vx[q]*z
            for c in range(nc):
                for e, w in ((0, 1-f), (1, f)):
                    k = 1/(1 << (l+e)); res[c, q] += .25*w*tap(pyr[c*LV+l+e], (y+.5)*k-.5, (x+.5)*k-.5)

@nb.njit(parallel=True, fastmath=True, cache=True)
def hollow(h, gy, gx, out):
    for q in nb.prange(len(gy)):         # sky light: crests see more of the sky than the grooves between them
        y, x = gy[q], gx[q]; c = tap(h, y, x); out[q] = min(1.12, max(.80, .955+24*(c-.25*(tap(h, y-6, x)+tap(h, y+6, x)+tap(h, y, x-6)+tap(h, y, x+6)))))

@nb.njit(parallel=True, fastmath=True, cache=True)
def veil_at(tex, phi, psi, gust, shift, out):
    H, W = tex.shape
    for q in nb.prange(len(phi)):
        if gust[q] < 1e-3: out[q] = 0; continue
        x = (phi[q]*190-shift*190) % W; y = (psi[q]*300) % H; j, i = int(y) % H, int(x) % W; v, u = y-int(y), x-int(x)
        a = (tex[j, i]*(1-u)+tex[j, (i+1) % W]*u)*(1-v)+(tex[(j+1) % H, i]*(1-u)+tex[(j+1) % H, (i+1) % W]*u)*v; out[q] = gust[q]*a

@nb.njit(parallel=True, fastmath=True, cache=True)
def compose(plates, gains, mods, use, amb, ga, ma, veil, vcol, glow, back, haze, lut, noise, out):
    H, W, _ = amb.shape; N = lut.shape[0]-1; K = N/math.log2(1+16*64); nl = len(plates)
    for y in nb.prange(H):
        for x in range(W):
            c = [0., 0., 0.]; hz = haze[y, x]; q = use[y, x]
            for k in range(3):
                v = amb[y, x, k]*ga[k]*(ma[q] if q >= 0 else 1.)
                for l in range(nl):
                    m = mods[l, q] if q >= 0 else 1.; v += plates[l][y, x, k]*gains[l, k]*m*(1+TINT[k]*max(0., 1-m))
                if q >= 0 and veil[q] > 0: v += (vcol[k]-v)*veil[q]
                v = v*(1-hz)+back[y, x, k]*hz+glow[y, x, k]; c[k] = min(N-.001, math.log2(1+64*max(0., v))*K)
            a, b, d = int(c[0]), int(c[1]), int(c[2]); fa, fb, fd = c[0]-a, c[1]-b, c[2]-d
            for k in range(3):
                v = 0.
                for p in range(2):
                    for r in range(2):
                        w = (fa if p else 1-fa)*(fb if r else 1-fb); v += w*(lut[a+p, b+r, d, k]*(1-fd)+lut[a+p, b+r, d+1, k]*fd)
                out[y, x, k] = int(min(255., max(0., v*255+noise[y, x])))

@nb.njit(fastmath=True, cache=True)
def motes(px, py, rad, amp, col, img):
    H, W, _ = img.shape
    for m in range(len(px)):
        if amp[m] < 1e-4: continue
        r = rad[m]*2.5
        for y in range(max(0, int(py[m]-r)), min(H, int(py[m]+r)+2)):
            for x in range(max(0, int(px[m]-r)), min(W, int(px[m]+r)+2)):
                g = amp[m]*math.exp(-((x-px[m])**2+(y-py[m])**2)/(rad[m]*rad[m]))
                for k in range(3): img[y, x, k] += g*col[k]

A = np.array
#        lamp    its colour gain          sky light on the sand    upper sky            sky near the hills    hills up close
LIGHTS = [('dawn',   A([.72, .70, .74]),      A([.62, .66, .80]),      A([.20, .30, .50]),    A([1.00, .62, .50]),   A([.17, .16, .23])),      # cool shadows, pale pink sky
          ('noon',   A([1.0, 1.0, 1.0]),      A([1.0, 1.0, 1.02]),     A([.17, .34, .66]),    A([.80, .86, .92]),    A([.20, .24, .29])),      # clear and bright
          ('sunset', A([1.0, .84, .78]),      A([.62, .48, .56]),      A([.20, .19, .37]),    A([1.05, .44, .26]),   A([.15, .085, .13])),     # gold and rose
          ('moon',   A([.090, .130, .205]),   A([.050, .078, .135]),   A([.004, .010, .027]), A([.024, .043, .086]), A([.0035, .0075, .017]))] # dim and blue

class Garden:
    def __init__(self, d):
        g = lambda n: np.ascontiguousarray(np.load(f'{d}/{n}.npy').astype('f4')); cam = json.load(open(d+'/camera.json')); self.names = [l[0] for l in LIGHTS]
        self.plate = {n: g('flat_'+n) for n in self.names}; self.amb = g('flat_amb'); self.glows = [g(f'glow{i}') for i in range(11)]; mask = np.clip(g('mask')[..., 0], 0, 1); H, W = mask.shape; self.H, self.W = H, W
        raw = subprocess.run(['ffmpeg', '-v', 'error', '-i', d+'/lut.tif', '-f', 'rawvideo', '-pix_fmt', 'rgb48le', '-'], capture_output=True, check=True).stdout; self.lut = (np.frombuffer(raw, '<u2').reshape(48, 48, 48, 3)/65535).astype('f4')
        self.lights = cam['lights']; p, t = A(cam['cam']), A(cam['target']); fw = (t-p)/np.linalg.norm(t-p); rt = np.cross(fw, [0, 0, 1]); rt /= np.linalg.norm(rt); up = np.cross(rt, fw); self.view = p, fw, rt, up, W*cam['lens']/36
        xx, yy = np.meshgrid((np.arange(W)+.5-W/2)/W*36/cam['lens'], (H/2-np.arange(H)-.5)/W*36/cam['lens']); V = fw+xx[..., None]*rt+yy[..., None]*up
        lev = F.POOL+.004; k = (lev-p[2])/np.minimum(V[..., 2], -1e-5); X, Y = p[0]+k*V[..., 0], p[1]+k*V[..., 1]; self.elev = np.degrees(np.arctan2(V[..., 2], np.hypot(V[..., 0], V[..., 1]))); self.az = np.degrees(np.arctan2(V[..., 0], V[..., 1]))
        far = np.where(V[..., 2] < -1e-5, k, 1e6); obj = (mask < .5) & (self.elev < -2.); self.haze = np.where(self.elev < -1e-3, 1-np.exp(-(far/11)**1.25), 1.); self.haze = (self.haze*np.where(self.elev < -2., mask, 1)).astype('f4')
        ok = (mask > .02) & (X > F.X0+.01) & (X < F.X1-.012) & (Y > F.Y0+.01) & (Y < F.Y1-.012) & (V[..., 2] < -.02); self.py, self.px = np.nonzero(ok); self.use = np.full((H, W), -1, 'i4'); self.use[ok] = np.arange(ok.sum()); self.cover = mask[ok].astype('f4')
        f4 = lambda v: v.astype('f4'); self.gy, self.gx = f4((Y[ok]-F.Y0)/F.D), f4((X[ok]-F.X0)/F.D); self.vy, self.vx = f4((p[1]-Y[ok])/(p[2]-lev)/F.D), f4((p[0]-X[ok])/(p[2]-lev)/F.D)
        ay, ax = np.gradient(Y, axis=0)[ok], np.gradient(X, axis=0)[ok]; by, bx = np.gradient(Y, axis=1)[ok], np.gradient(X, axis=1)[ok]
        dist, s, f = k[ok]*cam['scale'], cam['focus'], cam['lens']/1000; coc = f/cam['fstop']*f/(s-f)*np.abs(dist-s)/dist*1000/36*W; blur = np.sqrt(1+(coc*.7)**2)
        self.my, self.mx = f4(ay/F.D*blur), f4(ax/F.D*blur); self.ny, self.nx = f4(by/F.D*blur), f4(bx/F.D*blur); minor = np.hypot(by, bx)/F.D*blur; major = np.hypot(ay, ax)/F.D*blur/4; self.lv = f4(np.clip(np.log2(np.maximum(np.maximum(minor, major), 1)), 0, LV-1.001))
        self.bed = F.Bed(); self.pyr = [np.zeros((F.R.shape[0] >> l, F.R.shape[1] >> l), 'f4') for _ in range(3) for l in range(LV)]; self.res = np.ones((3, len(self.py)), 'f4'); self.out = np.zeros((H, W, 3), 'u1'); self.noise = np.random.default_rng(1).random((H, W)).astype('f4')
        q = np.random.default_rng(5); n = gaussian_filter(q.normal(size=(384, 1024)), (2.2, 34), mode='wrap'); n = n/n.std()+.8*(lambda m: m/m.std())(gaussian_filter(q.normal(size=(384, 1024)), (14, 90), mode='wrap')); self.tex = ss(.6, 2.8, n).astype('f4')
        self.phi, self.psi = F.flow(X[ok], Y[ok]); self.phi, self.psi = f4(self.phi), f4(self.psi); self.rim = f4(ss(0, .1, X[ok]-F.X0)*ss(0, .1, F.X1-X[ok])*ss(0, .12, F.Y1-Y[ok])); self.patch = gaussian_filter(q.normal(size=F.R.shape), 45); self.patch = f4(np.clip(.75+.35*self.patch/self.patch.std(), .2, 1.2))
        self.backs = [self.hills(*l[3:]) for l in LIGHTS]; self.sandcol = np.median(self.plate['noon'][self.py, self.px], 0)
        n = self.nd = 130; self.d0 = q.uniform([-.8, -1.12, -.32], [.8, -.30, .25], (n, 3)); self.dv = q.uniform([.002, -.002, -.0035], [.014, .002, .0015], (n, 3)); self.dp = q.uniform(0, 6.28, (n, 6)); self.ds = q.uniform(.0006, .0014, n)
    def hills(self, high, low, dark):
        """open sky over layers of hills that fade into haze"""
        e, az = self.elev, self.az; q = np.random.default_rng(12); t = np.clip(e/9, 0, 1)[..., None]**.62; img = low*(1-t)+high*t; img = img*(1+.35*np.exp(-((az+38)/24)**2)*np.exp(-np.clip(e, 0, None)/5))[..., None]; mist = low*.62+high*.30
        a = np.linspace(-45, 45, 4096); px = self.W/54
        for i, (top, far) in enumerate([(5.0, .15), (3.8, .30), (2.6, .50), (1.45, .75)]):
            n = sum(g*(lambda v: -np.abs(v/v.std()))(gaussian_filter1d(q.normal(size=4096), w)) for w, g in ((300, 1.), (130, .55), (52, .26), (20, .12), (8, .05))); n = (n-n.min())/(n.max()-n.min()); ridge = np.interp(az, a, top*(.42+.58*n)); cover = np.clip((ridge-e)*px*.55+.5, 0, 1)[..., None]
            body = mist*(1-far)+dark*far; foot = np.exp(-np.clip(e, 0, None)/(.42*top))[..., None]; img = img*(1-cover)+(body*(1-.72*foot)+mist*1.12*.72*foot)*cover
        base = (low*.55+high*.25)*1.0; f = ss(.55, -.1, e)[..., None]; img = img*(1-f)+mist*1.12*f
        return np.stack([gaussian_filter(img[..., k], self.W/1920*2.2) for k in range(3)], -1).astype('f4')
    def gusts(self, T, times, phi):
        g = np.zeros_like(phi); s = np.zeros_like(phi)
        for t, v in times:
            if not -1 < T-t < 45: continue
            a = T-t-(phi+1.3)/.30; g = np.maximum(g, v*ss(0, 3, a)*(1-ss(4, 9, a))); s = np.maximum(s, v*ss(.5, 5, a)*(1-ss(8, 26, a)))
        return g.astype('f4'), s.astype('f4')
    def dust(self, T, img, col):
        lo, hi, a = A([-.8, -1.12, -.32]), A([.8, -.30, .25]), self.dp; P = lo+np.mod(self.d0+self.dv*T-lo, hi-lo); fade = np.prod(np.clip(np.minimum(P-lo, hi-P)/(.1*(hi-lo)), 0, 1), 1)
        P = P+.018*np.stack([np.sin(T*.11+a[:, 0])+.5*np.sin(T*.23+a[:, 1]), np.sin(T*.09+a[:, 2]), .6*np.sin(T*.13+a[:, 3])], 1); p, fw, rt, up, f = self.view; D = P-p; z = np.maximum(D@fw, .05); x = self.W/2+f*(D@rt)/z; y = self.H/2-f*(D@up)/z
        glint = .3+.7*np.clip(np.sin(T*.5+a[:, 4])*np.sin(T*.31+a[:, 5])*1.6, 0, 1); rad = np.maximum(.8*self.W/1920, np.hypot(self.ds*f/z, np.abs(z-1.3)/z*f*.0035)); motes(x, y, rad, 1.7*fade*glint*(self.W/1920*1.3/rad)**1.2, col, img)
    def ground(self, T, names, prof, bell=None, wake=None, gust=(), echo=1.):
        """how bright every sand pixel is under each light, and how much sky it sees"""
        soft = None
        if gust:
            s = self.gusts(T, gust, F.PHI[::8, ::8])[1]
            if s.max() > 0: s = np.repeat(np.repeat(s, 8, 0), 8, 1)[:F.R.shape[0], :F.R.shape[1]]; soft = (1-.45*gaussian_filter(s, 5)*self.patch).astype('f4')
        h = self.bed.build(prof, bell, wake, soft, echo); res = np.empty((len(names)+1, len(self.py)), 'f4')
        for c, n in enumerate(names):
            l = self.lights[n]; shade(h, l[0], l[1], l[2], F.D, self.pyr[c*LV])
            self.pyr[c*LV] = gaussian_filter(self.pyr[c*LV], .9, truncate=2.5)          # shadow edges softer than one grid cell
            for e in range(1, LV): halve(self.pyr[c*LV+e-1], self.pyr[c*LV+e])
        look(h, self.pyr[:len(names)*LV], self.py, self.px, self.gy, self.gx, self.vy, self.vx, self.my, self.mx, self.ny, self.nx, self.lv, float(h.max())+1e-5, float(h.min()), res)
        hollow(h, self.gy, self.gx, res[-1]); res[:-1] = 1+(res[:-1]-1)*self.cover; res[-1] = 1+(res[-1]-1)*self.cover*np.clip(1.6-self.lv, 0, 1); return res
    def mix(self, u, breath=1.):
        """u runs through the lights: 0 dawn, 1 noon, 2 sunset, 3 moonlight"""
        i = min(int(u), 2); f = float(u-i); a, b = LIGHTS[i], LIGHTS[i+1]; gain = {n: c*w*breath for (n, c, *_), w in ((a, 1-f), (b, f)) if w > 1e-6}
        return gain, (a[2]*(1-f)+b[2]*f)*(1+(breath-1)*.6), self.backs[i] if f == 0 else (self.backs[i]*np.float32(1-f)+self.backs[i+1]*np.float32(f))
    def frame(self, T, prof=None, bell=None, wake=None, u=0., gust=(), glow=None, breath=1., dust=True, echo=1., ground=None):
        gain, sky, back = self.mix(u, breath); names = list(gain); res = self.ground(T, names, prof, bell, wake, gust, echo) if ground is None else ground; veil = np.zeros(len(self.py), 'f4')
        if gust:
            g, _ = self.gusts(T, gust, self.phi)
            if g.max() > 0: veil_at(self.tex, self.phi, self.psi, g*self.rim*.22, .17*T, veil)
        gn = np.stack([gain[n] for n in names]); lit = gn.sum(0); night = min(1, max(0, u-2))
        G = np.zeros_like(self.amb) if glow is None else (glow*np.float32(1-.55*night)).astype('f4')
        if dust: self.dust(T, G, lit*A([.62, .42, .24])*(1+.6*night))
        vcol = self.sandcol*lit*1.15+np.median(self.amb[self.py[::97], self.px[::97]], 0)*sky*1.1
        compose([self.plate[n] for n in names], gn, res[:-1], self.use, self.amb, sky, res[-1], veil*self.cover, vcol, G, back, self.haze, self.lut, self.noise, self.out); return self.out

def main():
    d, notes, out, t0, t1 = sys.argv[1], sys.argv[2], sys.argv[3], float(sys.argv[4]), float(sys.argv[5]); fps = int(sys.argv[6]) if len(sys.argv) > 6 else 24; turns = [float(v) for v in sys.argv[7].split(',')] if len(sys.argv) > 7 else [1500., 3000., 4500.]
    half = min(300., (turns[1]-turns[0])*.4); mp3 = notes.replace('-notes.json', '.mp3'); G = Garden(d); lead = max(0., t0-30); every = json.load(open(notes)); lv = sound.Waves(mp3, every, 0, 900).norm; W = sound.Waves(mp3, every, lead, t1-lead+2, lv); ev = [e for e in every if e['kind'] == 'pan']; low = {e['note']: e['hz'] for e in ev if e['note'] < 11}
    field = {e['note']: e['note'] if e['note'] < 11 else min(low, key=lambda n: abs((math.log2(e['hz']/low[n])+.5) % 1-.5)-n/1e3) for e in ev}      # notes beyond the pan's own fields light the one an octave away
    ev = [e for e in ev if t0-60 < e['t'] < t1+10] if t0 > 120 else ev
    gust, last = [], -99
    for e in every:
        if e['kind'] == 'air' and e['t']-last > 38 and e['t'] > 45: gust.append((e['t'], min(1., .55+.5*e['vel']))); last = e['t']
    ff = subprocess.Popen(['ffmpeg', '-v', 'error', '-y', '-f', 'rawvideo', '-pix_fmt', 'rgb24', '-s', f'{G.W}x{G.H}', '-r', str(fps), '-i', '-', '-ss', str(t0), '-t', str(t1-t0), '-i', mp3,
        '-c:v', 'libx264', '-preset', 'veryfast', '-crf', '16', '-pix_fmt', 'yuv420p', '-colorspace', 'bt709', '-color_primaries', 'bt709', '-color_trc', 'bt709', '-vf', 'scale=out_color_matrix=bt709', '-c:a', 'aac', '-b:a', '256k', '-movflags', '+faststart', out], stdin=subprocess.PIPE)
    n = int(round((t1-t0)*fps)); q = time.time(); box = [(e.min(0), e.max(0)+1) for e in (np.argwhere(g.max(-1) > 1e-4) for g in G.glows)]; first = [e['t'] for e in every if e['kind'] == 'pan'][:22]
    U = lambda T: sum(float(ss(c-half, c+half, T)) for c in turns); names = lambda T: list(G.mix(U(T))[0])
    def ground(T, nm):
        wake = None
        if T < first[-1]+8: front = .02+.80*sum(float(ss(0, 3, T-t)) for t in first)/len(first); wake = F.sig((front-F.S)/.012)       # the first notes draw the rings outward
        return G.ground(T, nm, W.height(F.S, T), None, wake, gust)
    old = new = None
    for f in range(n):
        T = t0+f/fps; glow = np.zeros_like(G.amb); amt = np.zeros(11); nm = names(T)
        if f % 2 == 0 or nm != last:                    # the sand moves so slowly that every second frame can be the average of its neighbours
            old = new if f % 2 == 0 and new is not None and nm == last else ground(T, nm); new = ground(T+(2-f % 2)/fps, nm); last = nm
        for e in ev:
            a = T-e['t']
            if 0 <= a < 9: amt[field[e['note']]] += e['vel']*1.1*(1-math.exp(-a/.35))*math.exp(-a/1.8)       # a slow ember
        for i in np.nonzero(amt > .003)[0]: (y0, x0), (y1, x1) = box[i]; glow[y0:y1, x0:x1] += G.glows[i][y0:y1, x0:x1]*amt[i]
        now = old if f % 2 == 0 else (old+new)*np.float32(.5); breath = (1-.05*math.cos(2*math.pi*T/10))*float(ss(-.5, 2.5, T))
        ff.stdin.write(G.frame(T, u=U(T), gust=gust, glow=glow, breath=breath, ground=now).tobytes())
    ff.stdin.close(); ff.wait(); print(n, 'frames', round((time.time()-q)/n, 4), 's each')
if __name__ == '__main__': main()
