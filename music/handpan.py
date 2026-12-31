"""Original handpan + singing bowl generator. usage: handpan.py SECONDS OUT.wav [seed]
Everything is synthesised (no samples). Tuned so B = 999 Hz (A4 ~ 445 Hz)."""
import sys, time, wave, numpy as np
from multiprocessing import Pool
from scipy.signal import fftconvolve, butter, sosfilt
SR=48000; ROOT=999/8                      # B2 = 124.875 Hz, three octaves below 999
BAR=10.0; BEAT=BAR/8                      # one bar = one slow breath, 6 per minute
SEMI=[0,7,8,10,12,14,15,17,19,22,24]      # B2 | F#3 G3 A3 B3 C#4 D4 E4 F#4 A4 B4
PURE={7:3/2,17:8/3,19:3,12:2,24:4}                 # fifths/fourths pure to B, so E's 3rd partial is also 999
F=[ROOT*PURE.get(s,2**(s/12)) for s in SEMI]
PAN=[0,-.35,.35,-.5,.5,-.55,.55,-.35,.35,-.15,.15]
rs=np.random.RandomState
def tone(f,t60,n,ph=0,att=.003):
    t=np.arange(n)/SR
    e=np.exp(-6.91*t/t60)*(1-np.exp(-t/att))
    return e*np.sin(2*np.pi*f*t+ph)
def hp_note(i,v,r):
    """steel note: 1:2:3 tuned modes, weak high shell modes, finger thud, sympathetic ring"""
    f=F[i]; n=int(SR*(11 if i==0 else 9)); x=np.zeros(n)
    base=(7.5 if i==0 else 6.2)*(250/max(f,180))**.35
    for k,(m,a,d) in enumerate([(1,1,1),(2,.50+.25*v,.72),(3,.13+.17*v,.5)]):
        det=1+r.uniform(-1,1)*.0003*(k>0); s=r.uniform(.12,.35)      # split pair: slow shimmer
        a*=r.uniform(.88,1.12)
        x+=a*(.8*tone(f*m*det-s*.2,base*d,n)+.2*tone(f*m*det+s*.8,base*d*1.15,n))
    for m,a in [(4.02,.17),(5.03,.10),(6.05,.085),(7.9,.05),(10.7,.03)]:
        k=int(1.2*SR); d=r.uniform(.5,1.2)*(4/m)**.6; x[:k]+=a*(.35+v)*r.uniform(.6,1.3)*tone(f*m*r.uniform(.997,1.003),d,k,r.uniform(0,6),.0015)*np.linspace(1,0,k)
    for j,g in enumerate(F):              # notes sharing a partial answer softly
        if j!=i:
            for a in (1,2,3):
                for b in (1,2,3):
                    if abs(f*a/(g*b)-1)<.004: x+=.035/(a*b)**.5*tone(g*b,4.5,n,0,.09)
    m=int(.06*SR); nz=r.randn(m)*np.exp(-np.arange(m)/(.007*SR))
    nz=sosfilt(butter(2,[180,900+1800*v],'band',fs=SR,output='sos'),nz)
    nz*=np.minimum(1,np.arange(m)/(.0015*SR)); x[:m]+=.75*v*nz
    x+=.10*v*tone(86,.28,n)               # air cavity
    x[-4800:]*=np.linspace(1,0,4800)
    return (x*(.9 if i==0 else 1)*(250/max(f,250))**.25).astype('f4')
def four(i,v,s):
    r=rs(s); return [hp_note(i,v,r) for _ in range(4)]
def bowl(f,r,soft=.02,n=int(SR*34)):
    """struck bowl, stereo, partials tuned 1:3:5.33:8 so the top one is 999 Hz on the B bowl"""
    out=np.zeros((n,2))
    for m,a,d,b in [(1,1,30,.13),(3,.42,20,.21),(16/3,.10,11,.35),(8,.085,16,.17)]:
        for c in (0,1):
            p=r.uniform(0,.8)
            out[:,c]+=a*(.62*tone(f*m-b/2,d,n,p,soft)+.38*tone(f*m+b/2,d,n,p+c*.9,soft))
    out[-SR:]*=np.linspace(1,0,SR)[:,None]
    return out.astype('f4')
def swell(f,r):
    """rubbed bowl: 40 s swell that crossfades with the next"""
    n=int(SR*40); t=np.arange(n)/SR; e=np.sin(np.pi*t/40)**2; o=np.zeros((n,2))
    for c in (0,1):
        for m,a in [(1,1),(2,.16),(3,.20),(8*ROOT/f,.030)]:
            o[:,c]+=a*np.sin(2*np.pi*f*m*t+r.uniform(0,6))*(1+.22*np.sin(2*np.pi*r.uniform(.05,.13)*t+r.uniform(0,6)))
    return (o*e[:,None]).astype('f4')
def room(r,T=4.6):
    n=int(SR*T*1.1); t=np.arange(n)/SR; ir=np.zeros((n,2))
    for lo,hi,rt,g in [(90,350,T,.8),(350,1400,T*.85,1),(1400,4500,T*.5,.7),(4500,9000,T*.25,.35)]:
        s=butter(2,[lo,hi],'band',fs=SR,output='sos')
        ir+=g*sosfilt(s,r.randn(n,2),axis=0)*np.exp(-6.91*t/rt)[:,None]
    ir*=(1-np.exp(-t/.035))[:,None]
    ir=np.vstack([np.zeros((int(.022*SR),2)),ir])
    return (ir/np.sqrt((ir**2).sum(0))).astype('f4')
# ---- composition: written material, varied by a player-like process ----
CH={'Bm':(0,[1,4,6,8],0),'G':(2,[4,6,8],3),'D':(3,[6,8,9],3),'A':(3,[5,7,9],3),
    'Em':(2,[4,7,10],0),'F#m':(1,[3,5,7],1)}
FORMS=['Bm G D A','Bm Bm G Em','Bm F#m G D','G D Bm A','Em G Bm Bm','Bm Em G A','D A Bm G']
PATS=[ # (beat, chord-tone index, strength), sparse to flowing
 [(0,'b',.8),(2,0,.4),(3,1,.45),(5,2,.4)],
 [(0,'b',.8),(1.5,0,.4),(3,1,.45),(4,2,.5),(5.5,1,.35)],
 [(0,'b',.8),(1,0,.38),(2,1,.42),(3,2,.5),(5,1,.36),(6,0,.33)],
 [(0,'b',.85),(1,0,.36),(1.5,1,.3),(2.5,2,.5),(4,'b',.45),(5,1,.36),(5.5,0,.28),(6.5,1,.36)]]
# four-bar melodies in pan-note numbers; last bar always breathes
MEL=[[[(3,8,.6),(4,7,.5),(5,6,.55)],[(3,6,.5),(5,4,.5)],[(3,8,.6),(4,9,.55),(5,8,.5)],[(3,7,.45)]],
 [[(2,6,.55),(4,8,.6)],[(2,8,.55),(4,6,.5),(5,4,.45)],[(2,6,.5),(4,9,.6)],[(2,7,.5),(4,5,.4)]],
 [[(4,10,.5),(5,9,.45),(6,8,.45)],[(4,8,.5),(6,6,.45)],[(4,9,.5),(5,8,.45),(6,6,.45)],[]],
 [[(2.5,4,.5),(3.5,6,.5),(4.5,8,.6)],[(4.5,6,.5)],[(2.5,6,.5),(3.5,8,.5),(4.5,9,.55)],[(4.5,8,.4)]],
 [[(3,6,.5)],[(3,8,.55),(6,7,.4)],[(3,6,.5)],[(3,4,.45)]]]
def nearest(n,ch):                         # keep strong melody notes inside the chord
    tones=[x for x in range(3,11) if (SEMI[x]%12) in {SEMI[y]%12 for y in CH[ch][1]+[CH[ch][0]]}]
    return min(tones,key=lambda x:(abs(x-n),x))
def compose(dur,r):
    ev=[]; nb=int(dur//BAR); end=nb-2; bar=1; energy=.35; sec=0
    ev+=[(.3,'bowl',0,1.0)]
    for k in range(int(dur//20)+1):        # drone bed, changes over minutes
        ev.append((k*20-10 if k else 0,'swell',[0,1,0,2][(k//2)%4] if k%2 else 0,1))
    last=(-1,-1)
    while bar<end:
        reps=r.choice([3,4,5]); form=FORMS[r.randint(len(FORMS))] if sec else FORMS[0]
        mi=r.randint(len(MEL)) if sec else 0
        if (form,mi)==last: mi=(mi+1)%len(MEL)
        last=(form,mi); mel=MEL[mi]
        long=np.sin(2*np.pi*bar*BAR/1500)*.18+(-.22*min(1,bar*BAR/36000))   # 25 min tide; calmer over hours
        for rep in range(reps):
            energy=np.clip(.5+long+.35*np.sin(np.pi*(rep+.5)/reps)-.2+r.uniform(-.08,.08),.05,1)
            for q,ch in enumerate(form.split()):
                if bar>=end: break
                t0=bar*BAR; bass,ct,_=CH[ch]; T=lambda b:t0+b*BEAT+.05*np.sin(t0/37+b)+r.normal(0,.011)
                p=PATS[int(np.clip(energy*4+r.uniform(-.6,.4),0,3))]
                if q==3 and r.rand()<.55: p=PATS[0][:3]                      # leave air
                ms=[] if (rep==0 and sec) or r.rand()<.12 else mel[q]
                mb={b for b,_,_ in ms}
                for b,w,v in p:
                    if b in mb or r.rand()<.06: continue
                    ev.append((T(b),'pan',bass if w=='b' else ct[w%len(ct)],v*r.uniform(.85,1.12)*(.8+.3*energy)))
                if p[0][1]=='b' and bass!=0 and r.rand()<.3: ev.append((t0+.02,'pan',0,.35))
                for j,(b,nn,v) in enumerate(ms):
                    if rep>1 and r.rand()<.2: nn=np.clip(nn+r.choice([-1,1]),3,10)
                    nn=nearest(nn,ch) if j in(0,len(ms)-1) else nn
                    ev.append((T(b),'pan',int(nn),v*r.uniform(.92,1.1)))
                    if r.rand()<.07 and nn>4: ev.append((T(b)-.17,'pan',int(nn)-1,v*.4))   # grace
                if bar%6==0: ev.append((t0+r.uniform(-.1,.1),'bowl',[0,1,0,2][(bar//6)%4] if ch in('Bm','G','Em') else 0,r.uniform(.6,.85)))
                bar+=1
        sec+=1
    ev+=[(end*BAR,'pan',0,.7),(end*BAR+1.9,'pan',4,.4),(end*BAR+3.8,'pan',8,.38),(end*BAR+.1,'bowl',0,.9)]
    return sorted(e for e in ev if e[0]<dur-1)
def render(dur,out,seed=999):
    r=rs(seed); vel=[.25,.45,.65,.9]
    jobs=[(i,k) for i in range(11) for k in range(4)]
    with Pool() as P: bank=dict(zip(jobs,P.starmap(four,[(i,vel[k],seed*1000+i*10+k) for i,k in jobs])))
    BF=[ROOT,ROOT*1.5,ROOT*4/3]           # B, F#, E bowls
    bowls=[bowl(f,r) for f in BF]; sw=[swell(f,r) for f in BF]
    ir=room(rs(7)); ev=compose(dur,r); N=int(dur*SR); C=300*SR; tail=45*SR
    w=wave.open(out,'wb'); w.setnchannels(2); w.setsampwidth(2); w.setframerate(SR)
    carry=np.zeros((tail,2),'f4'); ei=0; lastv={}
    GAIN=.74
    for s in range(0,N,C):
        n=min(C,N-s); D=np.zeros((n+tail,2),'f4'); S=np.zeros((n+tail,2),'f4')
        while ei<len(ev) and ev[ei][0]*SR<s+n:
            t,k,i,v=ev[ei]; ei+=1; a=max(0,int(t*SR)-s)
            if k=='pan':
                q=int(np.argmin([abs(v-x) for x in vel])); c=r.randint(4)
                if lastv.get((i,q))==c: c=(c+1)%4
                lastv[(i,q)]=c; x=bank[(i,q)][c]*(.34*v**.9); p=(PAN[i]*.6+1)*np.pi/4
                st=np.stack([x*np.cos(p),x*np.sin(p)],1)*1.41; dg,sg=1,.42
            elif k=='bowl': st=bowls[i]*(.115*v); dg,sg=.8,.6
            else: st=sw[i]*.042; dg,sg=.8,.4
            m=min(len(st),len(D)-a); D[a:a+m]+=st[:m]*dg; S[a:a+m]+=st[:m]*sg
        wet=np.stack([fftconvolve(S[:,c],ir[:,c])[:n+tail] for c in(0,1)],1)
        y=(D+wet).astype('f4'); y[:tail]+=carry[:min(tail,len(y))]; carry=y[n:n+tail].copy(); y=y[:n]
        y*=GAIN; h=np.abs(y); y=np.where(h>.6,np.sign(y)*(.6+.3*np.tanh((h-.6)/.3)),y)
        if s==0: y[:SR//10]*=np.linspace(0,1,SR//10)[:,None]
        if s+n==N: k=min(n,12*SR); y[-k:]*=(np.cos(np.linspace(0,np.pi,k))*.5+.5)[:,None]
        y+=(r.rand(n,2)-r.rand(n,2))/32768
        w.writeframes((np.clip(y,-1,1)*32767).astype('<i2').tobytes())
    w.close(); return ev
if __name__=='__main__':
    t=time.time(); ev=render(float(sys.argv[1]),sys.argv[2],int(sys.argv[3]) if len(sys.argv)>3 else 999)
    print(len(ev),'events',round(time.time()-t,1),'s')
