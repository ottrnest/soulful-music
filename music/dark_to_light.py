"""New tune for handpan + bowls. Shape and mood guided by Beethoven's Fifth (minor struggle, warm
slow movement, hushed bridge, major arrival) and its short-short-short-long pulse. No melody is quoted.
usage: dark_to_light.py OUT.wav [seed]"""
import sys, json, handpan as h
B2,Fs3,G3,A3,B3,Cs,D,E,Fs,A4,B4,Gs3,Ds,Gs=range(14)
h.SEMI+=[9,16,21]; h.F+=[h.ROOT*5/3,h.ROOT*5/2,h.ROOT*10/3]; h.PAN+=[.5,.55,-.35]   # second pan, in major
h.CH.update({'BM':(B2,[Fs3,B3,Ds,Fs],0),'EM':(Gs3,[B3,E,Gs],0),'G#m':(Gs3,[B3,Ds,Gs],0),'F#s':(Fs3,[B3,Cs,Fs],0),'ped':(B2,[Fs3,B3],0)})
def tune(dur,r):
    ev=[]
    def hit(t,n,v): ev.append((max(0,t+r.normal(0,.010)),'pan',n,min(1,v*r.uniform(.9,1.1))))
    def add(t,k,i,v): ev.append((max(0,t),k,i,v))
    def pads(t,L,ch,v):                      # keep a chord sounding for L seconds
        x=t-4
        while x<t+L-6: add(x,'pad',ch,v); x+=7
    def cell(t,ns,v,s=.38,bass=None):        # three short, one long: each short leans into the long
        for k,n in enumerate(ns[:3]): hit(t+k*s,n,v*(.62+.1*k))
        hit(t+3*s,ns[3],v)
        if bass is not None: hit(t+3*s+.012,bass,v*.95)
    for k in range(int(dur//20)+1): add(k*20-10 if k else 0,'swell',0 if k%3 else 1,.8)
    for k in range(int(dur//10)): add(k*10+.5,'air',0,r.uniform(.6,1))
    # I. Shadow, B minor
    add(.3,'bowl',0,1); t=8.0
    cell(t,[B3,Cs,D,Fs3],.85,.42,B2); pads(t,5,'Bm',.7)
    cell(t+5.4,[A3,B3,Cs,G3],.8,.42); pads(t+5,6,'G',.7)
    t=19.6
    for q,(ns,b,ch,v) in enumerate([([D,E,Fs,B3],B2,'Bm',.6),([E,Fs,A4,Cs],A3,'A',.66),([Fs,A4,B4,Fs],G3,'G',.75),([A4,Fs,E,Cs],Fs3,'F#m',.7)]):
        cell(t,ns,v,.36,b); pads(t,3,ch,.7)
        for k,n in enumerate(h.CH[ch][1][:3]): hit(t+1.08+.55*(k+1),n,.3)
        t+=3.2
    hit(t,Fs3,.55); add(t,'bowl',1,.8); t+=3.4
    for ns,b,ch in [([B3,Cs,D,Fs3],B2,'Bm'),([Cs,D,E,A3],G3,'G'),([D,E,Fs,G3],G3,'Em'),([Fs,E,D,Cs],Fs3,'F#m')]:
        pads(t,4,ch,.8); cell(t,ns,.8,.36,b); c=h.CH[ch][1]
        for k in range(6): hit(t+1.08+.36*(k+1),c[[0,1,2,1,0,1][k]%len(c)],.34+.05*(k%3==0))
        if ch!='F#m': cell(t+2.2,[c[1],c[-1],c[1],c[-1]],.36,.36)
        t+=4.2
    hit(t,B2,.5); add(t,'bowl',0,.7); t+=4
    # II. Warmth, G major, slow three-time
    mel=[[(0,B3),(1.5,D),(2,Fs)],[(0,E),(2,D)],[(0,Fs),(1.5,A4),(2,B4)],[(0,A4),(1.5,Fs)],[(0,Fs),(1.5,E),(2,D)],[(0,E),(1,Cs)],[(0,D),(1.5,Cs),(2,B3)],[(0,B3)]]
    ch=['G+','A','G','D','Em','A','G+','G']
    for rep in (0,1):
        for m,c in zip(mel,ch):
            b,ct,_=h.CH[c]; hit(t,b,.55); pads(t,3,c,.85); on={x for x,_ in m}
            for k in range(6 if rep else 3):
                x=k*.5 if rep else k*1.0
                if x>0 and x not in on: hit(t+x,ct[[0,1,2,1,2,1][k]%len(ct)],.27+.06*rep)
            for x,n in m:
                hit(t+x,n,.62+.08*rep)
                if x==0 and rep:
                    lo=[z for z in ct if 2<=n-z<=4]
                    if lo: hit(t-.05,lo[-1],.33)
            if r.rand()<.4: add(t+2.5,'tak',0,.3)
            t+=3.0
        add(t-3,'bowl',2 if rep else 0,.8)
    # III. Hush, B minor, low pulse, then the bridge
    t+=2.5; line=[(B3,D),(Cs,Fs),(D,E),(A3,Cs),(B3,None)]
    for i,(a,b) in enumerate(line):
        cell(t,[B2]*4,.26,.40); hit(t+2.4,a,.42); add(t+2.0,'tak',0,.35)
        if b is not None: hit(t+3.2,b,.40)
        if i==0: pads(t,22,'ped',.45)
        t+=4.6
    for i in range(6):                       # pedal grows, notes climb one by one
        v=.24+.075*i; cell(t,[B2]*4,v,.38); add(t+1.5,'tak',0,.3+.1*i)
        hit(t+1.7,[Fs3,B3,Cs,E,Fs,B4][i],v+.08); hit(t+2.1,[B3,Cs,E,Fs,B4,Fs][i],v+.05)
        if i%2==0: pads(t,5,'ped' if i<2 else 'F#s',.5+.09*i)
        t+=2.8
    # IV. Light, B major
    mel=[[(0,Fs),(1,Gs),(2,B4)],[(0,Gs),(2.5,Fs)],[(0,Fs),(1.5,Ds),(2,E),(3,Fs)],[(0,Cs)],
         [(0,Ds),(1,Fs),(2,Gs)],[(0,B4),(2,Gs)],[(0,Fs),(1.5,E),(2,Ds),(3,Cs)],[(0,B3)]]
    ch=['BM','EM','BM','F#s','G#m','EM','F#s','BM']
    for rep in (0,1):
        for q,(m,c) in enumerate(zip(mel,ch)):
            b,ct,_=h.CH[c]; lift=[1,.82][rep]; hit(t,b,.75*lift); pads(t,4,c,1*lift); on={x for x,_ in m}
            if q%2==0: add(t,'bowl',0 if c=='BM' else 1,.95*lift)
            for k in range(1,8):
                x=k*.5
                if x not in on and not(rep and k%2): hit(t+x,ct[[0,1,2,1,0,2,1,2][k]%len(ct)],.34*lift)
            for x,n in m:
                hit(t+x,n,.80*lift)
                if x==0: hit(t-.055,[z for z in ct if z!=n][-1],.42*lift)
            if q in(3,7) and not rep: cell(t+2.0,[Cs,Ds,E,Fs],.62,.5)     # the pulse now rises
            t+=4.0+.25*rep
    # Rest: the cell at breathing speed
    for ns,b,c,v in [([B3,Cs,Ds,Fs],B2,'BM',.5),([Ds,E,Fs,Gs],Gs3,'EM',.42),([Fs,Ds,Cs,B3],B2,'BM',.36)]:
        pads(t,8,c,.75); cell(t,ns,v,1.15,b); add(t+3.4,'bowl',0,.7); t+=9
    tune.end=t+10
    return sorted(e for e in ev if e[0]<dur-1)
if __name__=='__main__':
    seed=int(sys.argv[2]) if len(sys.argv)>2 else 5
    tune(999,h.rs(seed)); dur=round(tune.end); h.compose=tune; h.GAIN=.72; ev=h.render(dur,sys.argv[1],seed)
    json.dump([dict(t=round(float(t),3),kind=k,note=i,hz=round(h.F[i],2) if k=='pan' else None,vel=round(float(v),3)) for t,k,i,v in ev],open(sys.argv[1][:-4]+'-notes.json','w'))
    print(dur,'s',len(ev),'events')
