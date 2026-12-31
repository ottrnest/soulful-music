"""Paint the vibrating sand straight onto layers rendered once in Blender, so hours of video never repeat.
usage: live.py LAYERS_DIR NOTES.json OUT.mp4 START END [FPS]     (audio: the .mp3 next to NOTES.json)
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
def paint(s0, s1, fs, amb, glow, use, lv, ia, ir, L, LA, lut, noise, out):
    H, W, _ = s0.shape; N = lut.shape[0]-1; K = N/math.log2(1+16*64)
    for y in nb.prange(H):
        for x in range(W):
            m = 1.; ma = 1.; u = use[y, x]
            if u > 0:
                m += u*(pick(L, lv[y, x], ia[y, x], ir[y, x])-1); i = int(ir[y, x])
                ma += u*(LA[i]-1)
            c = [0., 0., 0.]
            for k in range(3): c[k] = min(N-.001, math.log2(1+64*max(0., (s0[y, x, k]*(1-fs)+s1[y, x, k]*fs)*m*(1+TINT[k]*max(0., 1-m))+amb[y, x, k]*ma+glow[y, x, k]))*K)
            a, b, d = int(c[0]), int(c[1]), int(c[2]); fa, fb, fd = c[0]-a, c[1]-b, c[2]-d
            for k in range(3):
                v = 0.
                for p in range(2):
                    for q in range(2):
                        w = (fa if p else 1-fa)*(fb if q else 1-fb); v += w*(lut[a+p, b+q, d, k]*(1-fd)+lut[a+p, b+q, d+1, k]*fd)
                out[y, x, k] = int(min(255., max(0., v*255+noise[y, x])))

class Garden:
    def __init__(self, d):
        g = lambda n: np.load(f'{d}/{n}.npy').astype('f4'); self.sun = [g(f'flat_sun{i}') for i in range(5)]; self.amb = g('flat_amb'); self.glows = [g(f'glow{i}') for i in range(11)]
        mask = np.clip(g('mask')[..., 0], 0, 1); H, W = mask.shape; self.H, self.W = H, W; cam = json.load(open(d+'/camera.json'))
        rs, ra = g('rake_sun'), g('rake_amb'); self.rake = rs, ra, mask
        fix = lambda a, b: 1+(1-mask[..., None])*(np.clip((a+.004)/(b+.004), .5, 2)-1)      # reflections of the raked rings in the steel
        q = fix(rs, self.sun[2]); self.sun = [s*q for s in self.sun]; self.amb = self.amb*fix(ra, self.amb)
        raw = subprocess.run(['ffmpeg', '-v', 'error', '-i', d+'/lut.tif', '-f', 'rawvideo', '-pix_fmt', 'rgb48le', '-'], capture_output=True, check=True).stdout
        self.lut = (np.frombuffer(raw, '<u2').reshape(48, 48, 48, 3)/65535).astype('f4')
        p, t = np.array(cam['cam']), np.array(cam['target']); fw = (t-p)/np.linalg.norm(t-p); rt = np.cross(fw, [0, 0, 1]); rt /= np.linalg.norm(rt); up = np.cross(rt, fw)
        xx, yy = np.meshgrid((np.arange(W)+.5-W/2)/W*36/cam['lens'], (H/2-np.arange(H)-.5)/W*36/cam['lens'])
        D = fw+xx[..., None]*rt+yy[..., None]*up; k = (POOL+.004-p[2])/np.minimum(D[..., 2], -1e-4); X_, Y_ = p[0]+k*D[..., 0], p[1]+k*D[..., 1]; rr = np.hypot(X_, Y_)
        l = np.array(cam['light']); self.lz, self.lh = l[2], np.hypot(l[0], l[1]); az = np.arctan2(Y_, X_); A = np.linspace(-np.pi, np.pi, NA)
        self.cosb = (np.cos(A)*l[0]+np.sin(A)*l[1])/self.lh; self.kap = (np.cos(A)*p[0]+np.sin(A)*p[1])[:, None]/(p[2]-POOL-.004)-r[None]/(p[2]-POOL-.004); self.ia = np.clip((az+np.pi)/(2*np.pi)*(NA-1), 0, NA-1.001).astype('f4'); self.ir = np.clip((rr-R0)/DR, 0, NR-1.001).astype('f4')
        self.use = np.where((rr > R0+.002) & (rr < R0+DR*(NR-2)), mask, 0).astype('f4')
        dist, s, f = k*cam['scale'], cam['focus'], cam['lens']/1000; coc = f/cam['fstop']*f/(s-f)*np.abs(dist-s)/np.abs(dist)*1000/36*W      # lens blur, pixels
        gy, gx = np.gradient(rr); sg = np.hypot(gx, gy)*np.hypot(.3, coc/4); self.lv = np.clip(np.interp(sg, SIG, range(len(SIG))), 0, len(SIG)-1.001).astype('f4')
        self.noise = (np.random.default_rng(1).random((H, W))).astype('f4'); self.T = np.ones((NA, NR)); self.L = np.ones((len(SIG), NA, NR)); self.out = np.zeros((H, W, 3), 'u1'); self.LA = np.ones(NR)
    def relief(self, w): return .0045*np.cos(2*np.pi*(r-.30-2.5*w)/.026)*EDGE+w
    def frame(self, w, sway=0., glow=None):
        h = self.relief(w); table(h, self.cosb, self.kap, self.lz, self.lh, DR, self.T); soften(self.T, self.L, DR, SIG)
        self.LA = 1-.05*EDGE+.07*(h-w)/.0045
        G = np.zeros_like(self.amb) if glow is None else glow
        q = min(max((sway+1)*2, 0), 3.999); i = int(q)
        paint(self.sun[i], self.sun[i+1], q-i, self.amb, G, self.use, self.lv, self.ia, self.ir, self.L, self.LA, self.lut, self.noise, self.out); return self.out

def main():
    d, notes, out, t0, t1 = sys.argv[1], sys.argv[2], sys.argv[3], float(sys.argv[4]), float(sys.argv[5]); fps = int(sys.argv[6]) if len(sys.argv) > 6 else 24
    mp3 = notes.replace('-notes.json', '.mp3'); G = Garden(d); W = sound.Waves(mp3); ev = [e for e in json.load(open(notes)) if e['kind'] == 'pan']
    ff = subprocess.Popen(['ffmpeg', '-v', 'error', '-y', '-f', 'rawvideo', '-pix_fmt', 'rgb24', '-s', f'{G.W}x{G.H}', '-r', str(fps), '-i', '-', '-ss', str(t0), '-t', str(t1-t0), '-i', mp3,
        '-c:v', 'libx264', '-preset', 'veryfast', '-crf', '17', '-pix_fmt', 'yuv420p', '-colorspace', 'bt709', '-color_primaries', 'bt709', '-color_trc', 'bt709', '-vf', 'scale=out_color_matrix=bt709', '-c:a', 'aac', '-b:a', '256k', '-movflags', '+faststart', out], stdin=subprocess.PIPE)
    n = int(round((t1-t0)*fps)); q = time.time(); E = [np.argwhere(g.max(-1) > 1e-4) for g in G.glows]; box = [(e.min(0), e.max(0)+1) for e in E]
    for f in range(n):
        T = t0+f/fps; glow = np.zeros_like(G.amb); amt = np.zeros(11)
        for e in ev:
            a = T-e['t']
            if 0 <= a < 9: amt[e['note']] += e['vel']*1.1*(1-math.exp(-a/.35))*math.exp(-a/1.8)       # a slow ember
        for i in np.nonzero(amt > .003)[0]: (y0, x0), (y1, x1) = box[i]; glow[y0:y1, x0:x1] += G.glows[i][y0:y1, x0:x1]*amt[i]
        ff.stdin.write(G.frame(W.height(X, T)*WIN, .7*math.sin(T*.21)+.3*math.sin(T*.13+1), glow).tobytes())
    ff.stdin.close(); ff.wait(); print(n, 'frames', round((time.time()-q)/n, 4), 's each')
if __name__ == '__main__': main()
