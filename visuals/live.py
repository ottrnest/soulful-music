"""Paint the vibrating sand straight onto layers rendered once in Blender, so hours of video never repeat.
usage: live.py LAYERS_DIR NOTES.json OUT.mp4 START END [FPS] [DUSK0 DUSK1]     (audio: the .mp3 next to NOTES.json)
DUSK0 and DUSK1 are when the sunset starts and ends, in seconds (default 30 and 60 minutes).
The camera is fixed, so each pixel always sees the same spot of ground. Per frame we work out the slope and
self-shadow of the rings from the sound, and scale the sunlight and sky light in the layers to match."""
import sys, json, math, subprocess, time, numpy as np, numba as nb, sound
RIM, POOL, SR0, SR1, R0, DR, NR, NA = .262, -.335, .285, .80, .255, .0005, 1130, 512
SIG = np.array([0., .0015, .003, .006, .012, .024])
TINT = (.22, 0., -.20)          # light bounced between grains is warmer
BOUNCE, DIRECT = .32, .72      # sunlight reaching the shadows from neighbouring sand, and the direct part; fitted to the Blender render
r = R0+DR*np.arange(NR); X = np.clip(r-RIM, 0, None)
EDGE = 1/(1+np.exp((SR0+.008-r)/.004))/(1+np.exp((r-SR1)/.004)); WIN = np.clip(X/.03, 0, 1)*np.exp(-X/.6)/(1+np.exp((r-SR1)/.004))

@nb.njit(parallel=True, fastmath=True, cache=True)
def table(h, cosb, kap, lz, lh, dr, out):
    """brightness of the sunlit sand for every direction a around the steel and distance i, as the camera sees it"""
    n = len(h); tl = lz/lh; top = h.max(); bot = h.min(); NZ = 18
    for a in nb.prange(len(cosb)):
        c = cosb[a]; ac = max(abs(c), .04); st = 2 if c > 0 else -2; S = np.ones(n)
        for i in range(1, n-1):
            s = (h[i+1]-h[i-1])/(2*dr); m = 0.
            for k in range(1, 28):
                j = i+st*k
                if j < 0 or j >= n: break
                m = max(m, (h[j]-h[i])/(2*k*dr)*ac-tl)
            S[i] = BOUNCE+DIRECT*max(0., lz-s*c*lh)/math.sqrt(1+s*s)/lz*max(0., 1-m/.03)     # soft edge: the sun is a small disc
        for i in range(n):                           # crests hide the hollows behind them: follow the line of sight down
            kp = kap[a, i]/dr; pz = top+1e-5; pd = 1e-5; hit = float(i)
            for q in range(NZ+1):
                z = top-(top-bot)*q/NZ; x = min(max(i+kp*z, 0.), n-1.001); u = int(x); d = z-(h[u]*(1-x+u)+h[u+1]*(x-u))
                if d <= 0: z = pz-(pz-z)*pd/(pd-d+1e-12); hit = min(max(i+kp*z, 0.), n-1.001); break
                pz, pd = z, d
            u = int(hit); out[a, i] = S[u]*(1-hit+u)+S[u+1]*(hit-u)

@nb.njit(parallel=True, fastmath=True, cache=True)
def soften(T, L, dr, sig):
    na, n = T.shape
    for a in nb.prange(na):
        L[0, a] = T[a]
        for q in range(1, len(sig)):
            w = max(1, int(round(sig[q]*1.7/dr))); src = T[a].copy()
            for _ in range(2):
                acc = np.empty(n+1); acc[0] = 0
                for i in range(n): acc[i+1] = acc[i]+src[i]
                for i in range(n):
                    lo, hi = max(0, i-w//2), min(n, i+w//2+1); src[i] = (acc[hi]-acc[lo])/(hi-lo)
            L[q, a] = src

@nb.njit(fastmath=True, inline='always')
def pick(L, l, a, i):
    l0, a0, i0 = int(l), int(a), int(i); fl, fa, fi = l-l0, a-a0, i-i0; v = 0.
    for p in range(2):
        for q in range(2):
            w = (fl if p else 1-fl)*(fa if q else 1-fa); v += w*(L[l0+p, a0+q, i0]*(1-fi)+L[l0+p, a0+q, i0+1]*fi)
    return v

@nb.njit(parallel=True, fastmath=True, cache=True)
def paint(sun, gs, Ls, moon, gm, Lm, amb, ga, glow, use, lv, ia, ir, LA, lut, noise, out):
    H, W, _ = sun.shape; N = lut.shape[0]-1; K = N/math.log2(1+16*64); on, mn = gs[0] > 0, gm[2] > 0
    for y in nb.prange(H):
        for x in range(W):
            ms = mm = ma = 1.; u = use[y, x]
            if u > 0:
                if on: ms += u*(pick(Ls, lv[y, x], ia[y, x], ir[y, x])-1)
                if mn: mm += u*(pick(Lm, lv[y, x], ia[y, x], ir[y, x])-1)
                ma += u*(LA[int(ir[y, x])]-1)
            ws, wm = max(0., 1-ms), max(0., 1-mm); c = [0., 0., 0.]
            for k in range(3):
                v = amb[y, x, k]*ga[k]*ma+glow[y, x, k]
                if on: v += sun[y, x, k]*gs[k]*ms*(1+TINT[k]*ws)
                if mn: v += moon[y, x, k]*gm[k]*mm*(1+TINT[k]*wm)
                c[k] = min(N-.001, math.log2(1+64*max(0., v))*K)
            a, b, d = int(c[0]), int(c[1]), int(c[2]); fa, fb, fd = c[0]-a, c[1]-b, c[2]-d
            for k in range(3):
                v = 0.
                for p in range(2):
                    for q in range(2):
                        w = (fa if p else 1-fa)*(fb if q else 1-fb); v += w*(lut[a+p, b+q, d, k]*(1-fd)+lut[a+p, b+q, d+1, k]*fd)
                out[y, x, k] = int(min(255., max(0., v*255+noise[y, x])))

@nb.njit(fastmath=True, cache=True)
def motes(px, py, rad, amp, col, img):
    H, W, _ = img.shape
    for m in range(len(px)):
        R = rad[m]*2.5
        if amp[m] < 1e-4: continue
        for y in range(max(0, int(py[m]-R)), min(H, int(py[m]+R)+2)):
            for x in range(max(0, int(px[m]-R)), min(W, int(px[m]+R)+2)):
                g = amp[m]*math.exp(-((x-px[m])**2+(y-py[m])**2)/(rad[m]*rad[m]))
                for k in range(3): img[y, x, k] += g*col[k]

ss = lambda a, b, x: (lambda t: t*t*(3-2*t))(min(1., max(0., (x-a)/(b-a))))
def light(u):
    """u runs from 0 (golden hour) through sunset to 1 (moonlight). Gains for sun, moon and sky per colour."""
    d = 1-ss(0, .72, u); red = ss(0, .6, u); m = ss(.35, 1, u); n = ss(.1, .9, u)
    return np.array([d, d*(1-.30*red), d*(1-.52*red)]), np.array([.085, .125, .20])*m*1.3, np.array([1-.93*n, 1-.89*n, 1-.80*n]), 1-.72*n

class Garden:
    def __init__(self, d):
        g = lambda n: np.load(f'{d}/{n}.npy').astype('f4'); self.sun = g('flat_sun'); self.moon = g('flat_moon'); self.amb = g('flat_amb'); self.glows = [g(f'glow{i}') for i in range(11)]
        mask = np.clip(g('mask')[..., 0], 0, 1); H, W = mask.shape; self.H, self.W = H, W; cam = json.load(open(d+'/camera.json'))
        rs, ra = g('rake_sun'), g('rake_amb'); self.rake = rs, ra, mask
        fix = lambda a, b: 1+(1-mask[..., None])*(np.clip((a+.004)/(b+.004), .5, 2)-1)      # reflections of the raked rings in the steel
        self.sun = self.sun*fix(rs, self.sun); self.moon = self.moon*fix(g('rake_moon'), self.moon); self.amb = self.amb*fix(ra, self.amb)
        raw = subprocess.run(['ffmpeg', '-v', 'error', '-i', d+'/lut.tif', '-f', 'rawvideo', '-pix_fmt', 'rgb48le', '-'], capture_output=True, check=True).stdout
        self.lut = (np.frombuffer(raw, '<u2').reshape(48, 48, 48, 3)/65535).astype('f4')
        p, t = np.array(cam['cam']), np.array(cam['target']); fw = (t-p)/np.linalg.norm(t-p); rt = np.cross(fw, [0, 0, 1]); rt /= np.linalg.norm(rt); up = np.cross(rt, fw)
        xx, yy = np.meshgrid((np.arange(W)+.5-W/2)/W*36/cam['lens'], (H/2-np.arange(H)-.5)/W*36/cam['lens'])
        D = fw+xx[..., None]*rt+yy[..., None]*up; k = (POOL+.004-p[2])/np.minimum(D[..., 2], -1e-4); X_, Y_ = p[0]+k*D[..., 0], p[1]+k*D[..., 1]; rr = np.hypot(X_, Y_)
        az = np.arctan2(Y_, X_); A = np.linspace(-np.pi, np.pi, NA)
        self.lamp = {n: ((np.cos(A)*l[0]+np.sin(A)*l[1])/math.hypot(l[0], l[1]), l[2], math.hypot(l[0], l[1])) for n, l in (('sun', cam['light']), ('moon', json.load(open(d+'/moon.json'))['light']))}; self.kap = (np.cos(A)*p[0]+np.sin(A)*p[1])[:, None]/(p[2]-POOL-.004)-r[None]/(p[2]-POOL-.004); self.ia = np.clip((az+np.pi)/(2*np.pi)*(NA-1), 0, NA-1.001).astype('f4'); self.ir = np.clip((rr-R0)/DR, 0, NR-1.001).astype('f4')
        self.use = np.where((rr > R0+.002) & (rr < R0+DR*(NR-2)), mask, 0).astype('f4')
        dist, s, f = k*cam['scale'], cam['focus'], cam['lens']/1000; coc = f/cam['fstop']*f/(s-f)*np.abs(dist-s)/np.abs(dist)*1000/36*W      # lens blur, pixels
        gy, gx = np.gradient(rr); sg = np.hypot(gx, gy)*np.hypot(.3, coc/4); self.lv = np.clip(np.interp(sg, SIG, range(len(SIG))), 0, len(SIG)-1.001).astype('f4')
        self.noise = (np.random.default_rng(1).random((H, W))).astype('f4'); self.T = np.ones((NA, NR)); self.L = {n: np.ones((len(SIG), NA, NR)) for n in ('sun', 'moon')}; self.view = p, fw, rt, up, W*cam['lens']/36; self.out = np.zeros((H, W, 3), 'u1'); self.LA = np.ones(NR)
        q = np.random.default_rng(8); n = self.nd = 130; self.d0 = q.uniform([-.75, -1.0, -.32], [.75, -.30, .16], (n, 3)); self.dv = q.uniform([-.006, -.002, -.0035], [.010, .002, .0015], (n, 3)); self.dp = q.uniform(0, 6.28, (n, 6)); self.ds = q.uniform(.0007, .0016, n)
    def relief(self, w, wake=1.): return .0045*np.cos(2*np.pi*(r-.30-2.5*w)/.026)*EDGE*wake+w
    def dust(self, T, img, col, side):
        lo, hi = np.array([-.75, -1.0, -.32]), np.array([.75, -.30, .16]); a = self.dp
        P = self.d0+self.dv*T; P = lo+np.mod(P-lo, hi-lo); fade = np.prod(np.clip(np.minimum(P-lo, hi-P)/(.1*(hi-lo)), 0, 1), 1)
        P = P+.018*np.stack([np.sin(T*.11+a[:, 0])+.5*np.sin(T*.23+a[:, 1]), np.sin(T*.09+a[:, 2]), .6*np.sin(T*.13+a[:, 3])], 1)
        p, fw, rt, up, F = self.view; D = P-p; z = D@fw; x = self.W/2+F*(D@rt)/z; y = self.H/2-F*(D@up)/z
        s = P[:, 0]*.8-side*P[:, 2]*.9; beam = np.clip(.5+.7*np.sin(s*9+1)+.35*np.sin(s*21), 0, 1)       # shafts between the leaves
        glint = .35+.65*np.clip(np.sin(T*.5+a[:, 4])*np.sin(T*.31+a[:, 5])*1.6, 0, 1); rad = np.maximum(.8*self.W/1920, np.hypot(self.ds*F/z, np.abs(z-1.28)/z*F*.0035))
        motes(x, y, rad, 2.4*fade*beam*glint*(self.W/1920*1.3/rad)**1.2, col, img)
    def frame(self, w, u=0., glow=None, wake=1., breath=1., T=None):
        h = self.relief(w, wake); gs, gm, ga, dim = light(u); gs, gm, ga = gs*breath, gm*breath, ga*(1+(breath-1)*.6)
        for n, gain in (('sun', gs[0]), ('moon', gm[2])):
            if gain > 0: c, lz, lh = self.lamp[n]; table(h, c, self.kap, lz, lh, DR, self.T); soften(self.T, self.L[n], DR, SIG)
        LA = 1-.05*EDGE+.07*(h-w)/.0045; G = np.zeros_like(self.amb) if glow is None else (glow*(.35+.65*dim)).astype('f4')
        if T is not None: self.dust(T, G, gs*np.array([.62, .42, .24])+gm*np.array([.30, .36, .46]), 1 if gs[0] > .2 else -1)
        paint(self.sun, gs, self.L['sun'], self.moon, gm, self.L['moon'], self.amb, ga, G, self.use, self.lv, self.ia, self.ir, LA, self.lut, self.noise, self.out); return self.out

def main():
    d, notes, out, t0, t1 = sys.argv[1], sys.argv[2], sys.argv[3], float(sys.argv[4]), float(sys.argv[5]); fps = int(sys.argv[6]) if len(sys.argv) > 6 else 24; dk0, dk1 = map(float, sys.argv[7:9]) if len(sys.argv) > 8 else (1800., 3600.)
    mp3 = notes.replace('-notes.json', '.mp3'); G = Garden(d); W = sound.Waves(mp3); ev = [e for e in json.load(open(notes)) if e['kind'] == 'pan']
    ff = subprocess.Popen(['ffmpeg', '-v', 'error', '-y', '-f', 'rawvideo', '-pix_fmt', 'rgb24', '-s', f'{G.W}x{G.H}', '-r', str(fps), '-i', '-', '-ss', str(t0), '-t', str(t1-t0), '-i', mp3,
        '-c:v', 'libx264', '-preset', 'veryfast', '-crf', '17', '-pix_fmt', 'yuv420p', '-colorspace', 'bt709', '-color_primaries', 'bt709', '-color_trc', 'bt709', '-vf', 'scale=out_color_matrix=bt709', '-c:a', 'aac', '-b:a', '256k', '-movflags', '+faststart', out], stdin=subprocess.PIPE)
    n = int(round((t1-t0)*fps)); q = time.time(); E = [np.argwhere(g.max(-1) > 1e-4) for g in G.glows]; box = [(e.min(0), e.max(0)+1) for e in E]; first = [e['t'] for e in ev[:22]]
    for f in range(n):
        T = t0+f/fps; glow = np.zeros_like(G.amb); amt = np.zeros(11)
        for e in ev:
            a = T-e['t']
            if 0 <= a < 9: amt[e['note']] += e['vel']*1.1*(1-math.exp(-a/.35))*math.exp(-a/1.8)       # a slow ember
        for i in np.nonzero(amt > .003)[0]: (y0, x0), (y1, x1) = box[i]; glow[y0:y1, x0:x1] += G.glows[i][y0:y1, x0:x1]*amt[i]
        front = SR0-.03+(SR1-SR0+.12)*sum(ss(0, 3, T-t) for t in first)/len(first)      # the first notes draw the rings outward
        wake = 1/(1+np.exp(np.clip((r-front)/.012, -50, 50))); breath = 1-.05*math.cos(2*math.pi*T/10)           # one breath per bar
        img = G.frame(W.height(X, T)*WIN, min(1, max(0, (T-dk0)/(dk1-dk0))), glow, wake, breath*ss(-.5, 2.5, T), T)
        ff.stdin.write(img.tobytes())
    ff.stdin.close(); ff.wait(); print(n, 'frames', round((time.time()-q)/n, 4), 's each')
if __name__ == '__main__': main()
