"""Make a long video in parts, several at a time, and join them. Safe to stop and start again.
usage: film.py LAYERS NOTES.json AUDIO OUT.mp4 LENGTH [PART_SECONDS] [WORKERS]"""
import sys, os, subprocess, glob
from concurrent.futures import ThreadPoolExecutor
layers, notes, audio, out, length = sys.argv[1:5]+[int(sys.argv[5])]; step = int(sys.argv[6]) if len(sys.argv) > 6 else 120; workers = int(sys.argv[7]) if len(sys.argv) > 7 else 3
parts = out[:-4]+'-parts'; os.makedirs(parts, exist_ok=True); here = os.path.dirname(os.path.abspath(__file__))
def make(a):
    p = f'{parts}/{a:05d}.mp4'; tmp = f'{parts}/tmp-{a:05d}.mp4'
    if os.path.exists(p): return
    r = subprocess.run([sys.executable, here+'/live.py', layers, notes, tmp, str(a), str(min(a+step, length)), '24'], env=dict(os.environ, NUMBA_NUM_THREADS='2'), capture_output=True, text=True)
    if r.returncode: print('FAILED', a, r.stderr[-600:], flush=True)
    else: os.rename(tmp, p); print('part', a, r.stdout.strip(), flush=True)
with ThreadPoolExecutor(workers) as ex: list(ex.map(make, range(0, length, step)))
have = sorted(p for p in glob.glob(parts+'/?????.mp4'))
if len(have) < -(-length//step): sys.exit('some parts are missing; run again')
open(parts+'/list.txt', 'w').write(''.join(f"file '{os.path.abspath(p)}'\n" for p in have))
subprocess.run(['ffmpeg', '-v', 'error', '-y', '-f', 'concat', '-safe', '0', '-i', parts+'/list.txt', '-i', audio, '-map', '0:v', '-map', '1:a', '-c:v', 'copy', '-c:a', 'aac', '-b:a', '320k', '-t', str(length), '-movflags', '+faststart', out], check=True); print('DONE', flush=True)
