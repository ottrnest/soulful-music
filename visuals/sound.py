"""The sand as a slow-motion picture of the recording.

For each handpan note j and its first three partials we measure, from the audio file, how loud
the frequency f_j is at every moment: a_j(t). A point of sand x metres from the steel shows the
sound that left the steel x/V seconds ago, slowed SLOW times so an eye can follow it:

    height(x, t) = sum over j of  A * a_j(s) * (250/f_j)^0.7 * cos(2 pi f_j s / SLOW),   s = t - x/V

So the distance between two ripples is V*SLOW/f: double the pitch gives half the spacing.
Notes that ring together simply add, as sound waves do.
"""
import subprocess, numpy as np
V, SLOW, A, SR, HOP = .15, 120., .0042, 4000, 40       # m/s, times slower, metres, Hz, samples per step
ROOT = 999/8; SEMI = [0,7,8,10,12,14,15,17,19,22,24]; PURE = {7:3/2, 17:8/3, 19:3, 12:2, 24:4}
class Waves:
    def __init__(self, path):
        pcm = subprocess.run(['ffmpeg','-v','error','-i',path,'-ac','1','-ar',str(SR),'-f','f32le','-'], capture_output=True, check=True).stdout
        a = np.frombuffer(pcm, 'f4').astype(float); t = np.arange(len(a))/SR
        base = [ROOT*PURE.get(s, 2**(s/12)) for s in SEMI]
        self.f = np.array(sorted({round(f*m, 2) for f in base for m in (1,2,3) if f*m < 1900}))
        w = np.hanning(int(.2*SR)); w /= w.sum()
        self.a = np.array([np.abs(np.convolve(a*np.exp(-2j*np.pi*f*t), w, 'same'))[::HOP]*2 for f in self.f])
        self.a = (self.a/np.percentile(self.a.sum(0), 98))
        self.ts = np.arange(self.a.shape[1])*HOP/SR + .1   # the measuring window looks .1 s ahead; undo that
    def height(self, x, T):
        grid = np.linspace(0, 1.3, 1600); s = T - grid/V; h = np.zeros_like(grid)
        for f, a in zip(self.f, self.a):
            h += A*np.interp(s, self.ts, a, left=0)*(250/f)**.7*np.cos(2*np.pi*f*s/SLOW)
        return np.interp(x, grid, h)
