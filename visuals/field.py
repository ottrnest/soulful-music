"""The shape of the sand garden: raked lines, ripples that meet rocks and bowls, and wind. Metres, seconds.

Ripples: sound.Waves gives one profile p(s), the height after a path of s metres. Sand at distance r from the
steel sees p(r). Each rock or bowl k re-sends what reaches it, so sand at distance d from it also sees
ECHO * p(path to k + d) * sqrt(a/(a+d)), and the two add up. Behind an object the direct ripple is weaker.
Wind: air flowing past round objects follows the classic potential flow; PHI runs along the wind, PSI across it."""
import math, numpy as np, numba as nb
RIM, POOL, PITCH, DEEP = .262, -.335, .026, .0045            # steel edge, ground level, raked line spacing and height
X0, X1, Y0, Y1, D = -1.25, 1.25, -.66, 1.10, .002
xs, ys = np.arange(X0, X1, D), np.arange(Y0, Y1, D); GX, GY = np.meshgrid(xs, ys)
# name, x, y, radius where it meets the sand, number of raked rings around it, how strongly it echoes
THINGS = [('bowl0', -.40, .47, .066, 4, .55), ('bowl1', .50, .36, .050, 3, .55), ('rock', -.66, .13, .104, 5, .65), ('pebble', -.505, -.005, .036, 2, .5), ('cairn', -.635, .64, .062, 3, .6)]
SWAY = 2.5                                                    # how far the lines lean with a passing ripple
sig = lambda v: 1/(1+np.exp(-np.clip(v, -40, 40)))
R = np.hypot(GX, GY).astype('f4'); DIST = [np.hypot(GX-x, GY-y).astype('f4') for _, x, y, *_ in THINGS]
OUT = .92                                                     # the raked garden ends here and plain sand begins
_own = [sig((a+n*PITCH+.006-d)/.0025) for (_, x, y, a, n, e), d in zip(THINGS, DIST)]        # 1 where an object's own rings rule
_rest = np.ones_like(R)
OWN = []
for o in _own: OWN.append((o*_rest).astype('f4')); _rest = _rest*(1-o)
PANZONE = (_rest*sig((R-.287)/.004)*sig((OUT-R)/.012)).astype('f4')
LEE = np.zeros_like(R)                                        # small drifts the wind has left behind each object
for (_, x, y, a, n, e), d in zip(THINGS, DIST): LEE += .10*a*np.exp(-((GX-x-1.25*a)/(1.1*a))**2-((GY-y)/(.62*a))**2)
SHADE = np.ones_like(R)                                       # the direct ripple behind an object
for (_, x, y, a, n, e), d in zip(THINGS, DIST):
    ro = math.hypot(x, y); ux, uy = x/ro, y/ro; al = GX*ux+GY*uy-ro; cr = np.abs(-GX*uy+GY*ux)
    SHADE *= 1-.65*sig(al/.02)*np.exp(-(cr/(a*1.1+.25*np.clip(al, 0, None)))**2)*np.exp(-np.clip(al, 0, None)/.5)
REACH = (np.clip((R-RIM)/.03, 0, 1)*np.exp(-np.clip(R-RIM, 0, None)/.75)*sig((OUT+.05-R)/.03)*SHADE).astype('f4')
PATH = [math.hypot(x, y)-RIM-a for _, x, y, a, n, e in THINGS]
EDGE = [np.clip(d-t[3], 0, None).astype('f4') for t, d in zip(THINGS, DIST)]
FADE = np.stack([(1.7*t[5]*np.sqrt(t[3]/(t[3]+e))*np.exp(-e/.35)*np.clip(e/.012, 0, 1)*np.exp(-p/.75)*(R > RIM)).astype('f4') for t, e, p in zip(THINGS, EDGE, PATH)])
EDGE, OWN, DIST = np.stack(EDGE), np.stack(OWN), np.stack(DIST)
LEE = LEE.astype('f4')

def flow(x, y):
    """along-wind and across-wind coordinates of air passing the handpan, rocks and bowls (wind blows towards +x)"""
    phi, psi = x.copy(), y.copy()
    for cx, cy, a in [(0, 0, RIM*.9)]+[(t[1], t[2], t[3]) for t in THINGS]:
        dx, dy = x-cx, y-cy; q = a*a/np.maximum(dx*dx+dy*dy, a*a); phi += q*dx; psi -= q*dy
    return phi, psi
PHI, PSI = (v.astype('f4') for v in flow(GX, GY))

@nb.njit(parallel=True, fastmath=True, cache=True)
def _build(R, DIST, EDGE, FADE, OWN, PANZONE, REACH, LEE, PATH, prof, bell, ds, rim, pitch, deep, sway, echo, wake, soft, out, rip):
    H, W = R.shape; K = len(PATH); n = len(prof)-2; tp = 2*math.pi/pitch
    for y in nb.prange(H):
        for x in range(W):
            s = min(max(R[y, x]-rim, 0.)/ds, n+.999); i = int(s); w = (prof[i]*(1-s+i)+prof[i+1]*(s-i))*REACH[y, x]
            for k in range(K):
                f = FADE[k, y, x]
                if f < 1e-3: continue
                s = min((PATH[k]+EDGE[k, y, x])/ds, n+.999); i = int(s); w += echo*f*(prof[i]*(1-s+i)+prof[i+1]*(s-i))
                if k < 2: s = min(EDGE[k, y, x]/ds, n+.999); i = int(s); w += f*(bell[k, i]*(1-s+i)+bell[k, i+1]*(s-i))
            i = min(int(max(R[y, x]-rim, 0.)/ds), n); g = 0.
            if PANZONE[y, x] > 1e-3: g += PANZONE[y, x]*math.cos(tp*(R[y, x]-.30-sway*w))
            for k in range(K):
                if OWN[k, y, x] > 1e-3: g += OWN[k, y, x]*math.cos(tp*(DIST[k, y, x]-sway*w))
            out[y, x] = deep*g*wake[i]*soft[y, x]+w+LEE[y, x]; rip[y, x] = w

DS = .001
S = np.arange(0, 2.2, DS)
class Bed:
    def __init__(self): self.h = np.zeros(R.shape, 'f4'); self.w = np.zeros(R.shape, 'f4'); self.one = np.ones(R.shape, 'f4'); self.quiet = np.zeros((2, len(S)))
    def build(self, prof=None, bell=None, wake=None, soft=None, echo=1.):
        prof = np.zeros(len(S)) if prof is None else prof
        _build(R, DIST, EDGE, FADE, OWN, PANZONE, REACH, LEE, np.array(PATH), prof, self.quiet if bell is None else bell, DS, RIM, PITCH, DEEP, SWAY, echo, np.ones(len(S)) if wake is None else wake, self.one if soft is None else soft, self.h, self.w); return self.h
