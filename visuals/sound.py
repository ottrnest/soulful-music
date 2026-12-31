"""The sand as a slow-motion picture of the recording.

For each handpan note and its first two overtones j, we measure from the audio file how loud the
frequency f_j is at every moment: a_j(t). Sand x metres from the steel then has the height

    h(x, t) = sum over j of  A * a_j(t - x/VG) * (250/f_j)^0.7 * cos(2 pi f_j (t/SLOW - x/C))

- Ring spacing is C/f: double the pitch gives half the spacing (250 Hz: 7.2 cm, 999 Hz: 1.8 cm).
- Every ring rises and falls at the note's own frequency, slowed SLOW times.
- Loudness spreads outward at VG, so each note reaches the outer sand in about five seconds.
- Notes that ring together simply add, as sound waves do.
"""
import subprocess, numpy as np
from scipy.signal import lfilter
C, SLOW, VG, A, SOFT = 18., 1000., .10, .0038, .6    # m/s, times slower, m/s, metres, seconds of soft attack
SR, HOP = 4000, 40                                    # Hz, samples per step
ROOT = 999/8; SEMI = [0,7,8,10,12,14,15,17,19,22,24]; PURE = {7:3/2, 17:8/3, 19:3, 12:2, 24:4}
class Waves:
    def __init__(self, path, start=0., dur=None, norm=None):   # start and dur read one stretch of a long file; pass norm so stretches match
        pcm = subprocess.run(['ffmpeg','-v','error']+(['-ss',str(start)] if start else [])+(['-t',str(dur)] if dur else [])+['-i',path,'-ac','1','-ar',str(SR),'-f','f32le','-'], capture_output=True, check=True).stdout
        a = np.frombuffer(pcm, 'f4').astype(float); t = np.arange(len(a))/SR
        self.start = start
        base = [ROOT*PURE.get(s, 2**(s/12)) for s in SEMI]
        self.f = np.array(sorted({round(f*m, 2) for f in base for m in (1,2,3) if f*m < 1900}))
        w = np.hanning(int(.2*SR)); w /= w.sum()
        self.a = np.array([np.abs(np.convolve(a*np.exp(-2j*np.pi*f*t), w, 'same'))[::HOP]*2 for f in self.f])
        self.norm = norm or np.percentile(self.a.sum(0), 98); self.a = self.a/self.norm
        if SOFT: k = np.exp(-HOP/SR/SOFT); self.a = lfilter([1-k], [1, -k], self.a, axis=1)
        self.ts = np.arange(self.a.shape[1])*HOP/SR + start + .1   # the measuring window looks .1 s ahead; undo that
    def height(self, x, T):
        grid = np.linspace(0, 1.3, 1600); s = T - grid/VG; h = np.zeros_like(grid)
        for f, a in zip(self.f, self.a):
            h += A*np.interp(s, self.ts, a, left=0)*(250/f)**.7*np.cos(2*np.pi*f*(T/SLOW - grid/C))
        return np.interp(x, grid, h)
