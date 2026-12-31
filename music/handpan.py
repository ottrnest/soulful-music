"""Original handpan + singing bowl generator. usage: handpan.py SECONDS OUT.wav [seed]
Everything is synthesised (no samples). Tuned so B = 999 Hz (A4 ~ 445 Hz)."""
import sys, time, wave, numpy as np
from multiprocessing import Pool
from scipy.signal import fftconvolve, butter, sosfilt
SR=48000; ROOT=999/8                      # B2 = 124.875 Hz, three octaves below 999
GAIN=1.12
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
def shell(r,n,lo,hi,k,dmin,dmax):
    """dense cluster of short, inharmonic steel-skin modes, different in each ear"""
    o=np.zeros((n,2))
    for f in np.exp(r.uniform(np.log(lo),np.log(hi),k)):
        d=r.uniform(dmin,dmax)*(lo/f)**.35; g=(lo/f)**.6
        for c in (0,1): o[:,c]+=g*r.uniform(.2,1)*tone(f,d,n,r.uniform(0,6),.0012)
    return o/np.sqrt(k)
def hp_note(i,v,r):
    """steel note, stereo: tuned 1:2:3 modes that beat separately in each ear, upper modes that
    bloom after the hit, shell cluster, fingertip, air cavity, and neighbours ringing in sympathy"""
    f=F[i]; n=int(SR*(10.5 if i==0 else 9)); x=np.zeros((n,2)); t=np.arange(n)/SR
    base=(8.5 if i==0 else 7)*(250/max(f,180))**.35
    glide=1+.0016*v*np.exp(-t/.07); ph=2*np.pi*np.cumsum(glide)/SR    # pitch settles after the hit
    def md(g,d,p,att): return np.exp(-6.91*t/d)*(1-np.exp(-t/att))*np.sin(ph*g+p)
    for k,(m,a,d) in enumerate([(1,1,1),(2,.55+.3*v,.8),(3,.16+.24*v,.6)]):
        det=1+r.uniform(-1,1)*.0003*(k>0); s=r.uniform(.18,.55)
        for c in (0,1):
            g=a*r.uniform(.8,1.2); p=r.uniform(-.25,.25)*(k+1); w=r.uniform(.22,.36)
            x[:,c]+=g*((1-w)*md(f*m*det-s*w,base*d,p,.0025)+w*md(f*m*det+s*(1-w),base*d*1.2,p+r.uniform(0,2),.004))
    q=int(2.6*SR); fade=np.linspace(1,0,q)**.5
    for m,a in [(4.01,.20),(5.02,.15),(6.03,.12),(7.1,.075),(8.05,.07),(9.4,.045),(11.2,.035),(13.1,.022)]:
        if f*m>9000: continue
        for c in (0,1):
            x[:q,c]+=a*(.2+1.1*v**1.4)*r.uniform(.5,1.4)*tone(f*m*r.uniform(.998,1.002),r.uniform(.8,2.2)*(4/m)**.5,q,r.uniform(0,6),r.uniform(.004,.022))*fade
    for j,g in enumerate(F):
        if j!=i:
            for a in (1,2,3):
                for b in (1,2,3):
                    if abs(f*a/(g*b)-1)<.004:
                        for c in (0,1): x[:,c]+=r.uniform(.03,.07)/(a*b)**.5*tone(g*b,5.5,n,r.uniform(0,1),.12)
    m=int(.45*SR); x[:m]+=.20*(.3+v)*shell(r,m,650,4200,22,.10,.42)
    m=int(.05*SR)
    for lo,hi,tau,g in [(160,900,.008,.8),(1200,3000+3500*v,.0035,.42*v)]:
        z=sosfilt(butter(2,[lo,hi],'band',fs=SR,output='sos'),r.randn(m)[:,None]*.75+r.randn(m,2)*.5,axis=0)
        x[:m]+=g*v**.6*z*(np.exp(-np.arange(m)/(tau*SR))*np.minimum(1,np.arange(m)/(.0012*SR)))[:,None]
    x+=(.12*v*tone(84,.32,n))[:,None]
    x[-4800:]*=np.linspace(1,0,4800)[:,None]
    return (x*(.9 if i==0 else 1)*(250/max(f,250))**.25).astype('f4')
def tak(r):
    """fingertip on the steel between the notes: almost no pitch"""
    n=int(.5*SR); x=shell(r,n,420,5200,30,.06,.28)
    e=np.exp(-np.arange(n)/(.005*SR))*np.minimum(1,np.arange(n)/(.001*SR))
    z=sosfilt(butter(2,[300,3800],'band',fs=SR,output='sos'),r.randn(n,2),axis=0)
    return ((x+.5*z*e[:,None])*np.linspace(1,0,n)[:,None]).astype('f4')
def thump():
    """soft chest thump, felt more than heard"""
    n=int(.7*SR); t=np.arange(n)/SR; f=52+16*np.exp(-t/.05)
    x=np.sin(2*np.pi*np.cumsum(f)/SR)*np.exp(-t/.12)*(1-np.exp(-t/.012))*np.linspace(1,0,n)
    return np.stack([x,x],1).astype('f4')
def halo(i,r):
    """octave-up glow that rises out of a note, feeds the room only"""
    n=int(9*SR); t=np.arange(n)/SR; e=(1-np.exp(-t/.9))*np.exp(-t/2.4)*np.linspace(1,0,n); o=np.zeros((n,2))
    for m,a in [(2,1),(4,.35),(6,.12)]:
        for c in (0,1):
            for _ in range(2): o[:,c]+=a*np.sin(2*np.pi*F[i]*m*(1+r.uniform(-.0012,.0012))*t+r.uniform(0,6))
    return (o*e[:,None]*.25).astype('f4')
def pad(notes,r):
    """bowed-steel chord: 16 s swell, detuned pairs whose brightness breathes"""
    n=int(16*SR); t=np.arange(n)/SR; e=np.sin(np.pi*t/16)**1.4; o=np.zeros((n,2))
    for f in notes:
        for c in (0,1):
            for d in (-1,1):
                l=r.uniform(.06,.16); p=r.uniform(0,6)
                br=.55+.45*np.sin(2*np.pi*l*t+p)
                for k in range(1,8):
                    if f*k<4500: o[:,c]+=(k**-1.5)*(br**(.35*(k-1)))*np.sin(2*np.pi*f*k*(1+d*r.uniform(.0006,.0016))*t+r.uniform(0,6))
    return (o*e[:,None]/len(notes)).astype('f4')
def air(r):
    """one slow breath of soft wind, 4 s in, 7 s out"""
    n=int(11*SR); t=np.arange(n)/SR; w=r.randn(n,2); o=np.zeros((n,2))
    e=np.where(t<4,np.sin(np.pi*t/8)**2,np.cos(np.pi*(t-4)/14)**2)
    for lo,hi,p in [(250,700,1),(700,1800,1.8),(1800,5000,3)]:        # brighter at the top of the breath
        o+=sosfilt(butter(2,[lo,hi],'band',fs=SR,output='sos'),w,axis=0)*(e**p)[:,None]*(500/lo)**.5
    return o.astype('f4')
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
def room(r,T=6.2):
    n=int(SR*T*1.1); t=np.arange(n)/SR; ir=np.zeros((n,2))
    for lo,hi,rt,g in [(110,350,T*.8,.55),(350,1400,T,1),(1400,4500,T*.65,1.05),(4500,10000,T*.3,.6)]:
        s=butter(2,[lo,hi],'band',fs=SR,output='sos')
        ir+=g*sosfilt(s,r.randn(n,2),axis=0)*np.exp(-6.91*t/rt)[:,None]
    ir*=(1-np.exp(-t/.035))[:,None]
    ir=np.vstack([np.zeros((int(.03*SR),2)),ir])
    for _ in range(14): ir[int(r.uniform(.008,.09)*SR),r.randint(2)]+=r.uniform(3,9)*r.choice([-1,1])   # nearby walls
    return (ir/np.sqrt((ir**2).sum(0))).astype('f4')
# ---- composition: written material, varied by a player-like process ----
CH={'Bm':(0,[1,4,6,8],0),'G':(2,[4,6,8],3),'D':(3,[6,8,9],3),'A':(3,[5,7,9],3),
    'Em':(2,[4,7,10],0),'F#m':(1,[3,5,7],1),'G+':(2,[4,5,8],3),'Gd':(2,[5,6,8],3),'B9':(0,[4,5,6,8],0)}
FORMS=['G+ B9 Gd D','Bm G D A','G+ G+ Em Bm','B9 F#m Gd D','Gd D B9 A','Em G+ Bm B9','D A B9 G+']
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
                ev.append((t0-3,'pad',ch,.75+.35*energy)); ev.append((t0-.5,'air',0,r.uniform(.6,1)))
                p=PATS[int(np.clip(energy*4+r.uniform(-.6,.4),0,3))]
                if q==3 and r.rand()<.55: p=PATS[0][:3]                      # leave air
                ms=[] if (rep==0 and sec) or r.rand()<.12 else mel[q]
                mb={b for b,_,_ in ms}
                for b,w,v in p:
                    if b in mb or r.rand()<.06: continue
                    ev.append((T(b),'pan',bass if w=='b' else ct[w%len(ct)],v*r.uniform(.72,1.12)*(.72+.35*energy)))
                    if r.rand()<.28*energy+.04: ev.append((T(b+.5),'tak',0,r.uniform(.2,.6)))   # ghost touches
                    if w!='b' and r.rand()<.10: ev.append((T(b+.25),'pan',ct[w%len(ct)],v*.42))      # soft re-strike
                if p[0][1]=='b' and bass!=0 and r.rand()<.3: ev.append((t0+.02,'pan',0,.35))
                for j,(b,nn,v) in enumerate(ms):
                    if rep>1 and r.rand()<.2: nn=np.clip(nn+r.choice([-1,1]),3,10)
                    nn=nearest(nn,ch) if j in(0,len(ms)-1) else nn
                    tm=T(b); ev.append((tm,'pan',int(nn),min(1,v*1.18)*r.uniform(.88,1.14)))
                    if r.rand()<.32:                                              # rolled second voice
                        lo=[x for x in ct if 2<=nn-x<=5]
                        if lo: ev.append((tm-r.uniform(.03,.075),'pan',lo[-1],v*.55))
                    if r.rand()<.07 and nn>4: ev.append((T(b)-.17,'pan',int(nn)-1,v*.4))   # grace
                if bar%6==0: ev.append((t0+r.uniform(-.1,.1),'bowl',[0,1,0,2][(bar//6)%4] if ch in('Bm','G','Em') else 0,r.uniform(.6,.85)))
                bar+=1
        sec+=1
    ev+=[(end*BAR,'pan',0,.7),(end*BAR+1.9,'pan',4,.4),(end*BAR+3.8,'pan',8,.38),(end*BAR+.1,'bowl',0,.9)]
    return sorted(e for e in ev if e[0]<dur-1)
VEL=[.25,.45,.65,.9]
def _mk(j):
    fn,a,s=j; return globals()[fn](*a,rs(s))
def sounds(seed):
    BF=[ROOT,ROOT*1.5,ROOT*4/3]           # B, F#, E bowls
    J=[('hp_note',(i,v)) for i in range(len(F)) for v in VEL for _ in range(5)]+[('tak',())]*12+[('halo',(i,)) for i in range(len(F))]
    J+=[('air',())]*10+[('pad',([F[b]]+[F[x] for x in ct],)) for b,ct,_ in CH.values() for _ in range(3)]
    J+=[('bowl',(f,)) for f in BF]+[('swell',(f,)) for f in BF]
    with Pool() as P: o=P.map(_mk,[(f,a,seed*1000+n) for n,(f,a) in enumerate(J)],chunksize=2)
    it=iter(o); tk=lambda n:[next(it) for _ in range(n)]
    return {(i,k):tk(5) for i in range(len(F)) for k in range(4)},tk(12),tk(len(F)),tk(10),{c:tk(3) for c in CH},tk(3),tk(3)
def render(dur,out,seed=999,only=None):
    r=rs(seed); vel=VEL
    bank,taks,halos,airs,pads,bowls,sw=sounds(seed)
    ir=room(rs(7)); ev=[e for e in compose(dur,r) if only is None or e[1] in only]; N=int(dur*SR); C=300*SR; tail=45*SR
    w=wave.open(out,'wb'); w.setnchannels(2); w.setsampwidth(2); w.setframerate(SR)
    carry=np.zeros((tail,2),'f4'); ei=0; lastv={}
    for s in range(0,N,C):
        n=min(C,N-s); D=np.zeros((n+tail,2),'f4'); S=np.zeros((n+tail,2),'f4')
        while ei<len(ev) and ev[ei][0]*SR<s+n:
            t,k,i,v=ev[ei]; ei+=1; a=max(0,int(t*SR)-s)
            if k=='pan':
                q=int(np.argmin([abs(v-x) for x in vel])); c=r.randint(5)
                if lastv.get((i,q))==c: c=(c+1)%5
                lastv[(i,q)]=c; x=bank[(i,q)][c]; g=.30*v**1.1; p=(PAN[i]*.65+1)*np.pi/4
                L,Rr=np.cos(p)*1.41*g,np.sin(p)*1.41*g; m=min(len(x),len(D)-a)
                D[a:a+m,0]+=x[:m,0]*L; D[a:a+m,1]+=x[:m,1]*Rr; S[a:a+m,0]+=x[:m,0]*L*.36; S[a:a+m,1]+=x[:m,1]*Rr*.36
                h=halos[i]; m=min(len(h),len(D)-a); S[a:a+m]+=h[:m]*(.10*v)
                for dl,dg in ((1.5*BEAT,.17),(3*BEAT,.075)):                  # echoes cross sides, room only
                    b=a+int(dl*SR); m=min(len(x),len(D)-b)
                    if m>0: S[b:b+m,0]+=x[:m,1]*Rr*dg; S[b:b+m,1]+=x[:m,0]*L*dg
                continue
            if k=='tak': st=taks[r.randint(12)]*(.32*v); dg,sg=1,.6
            elif k=='heart': st=thump()*(.16*v); dg,sg=1,.12
            elif k=='pad': st=pads[i][r.randint(3)]*(.053*v); dg,sg=.8,.5
            elif k=='air': st=airs[r.randint(10)]*(.024*v); dg,sg=1,.35
            elif k=='bowl': st=bowls[i]*(.20*v); dg,sg=.8,.6
            else: st=sw[i]*.026; dg,sg=.8,.4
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
