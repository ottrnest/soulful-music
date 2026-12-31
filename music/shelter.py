"""Shelter, a 4-minute sketch: an original hushed lullaby for two voices of one handpan over a resting
heartbeat that slowly settles. usage: shelter.py OUT.wav [seed]"""
import sys, json, handpan as h
import dark_to_light
from dark_to_light import B2,Fs3,G3,A3,B3,Cs,D,E,Fs,A4,B4
A=([[(0,B3),(1.5,D),(2,E)],[(0,Fs),(2,D)],[(0,E),(1,D),(2,B3)],[(0,D),(2,A3)],[(0,B3),(1.5,E),(2,Fs)],[(0,Fs),(1.5,E),(2,D)],[(0,Cs),(2,E)],[(0,B3)]],'Em Bm G+ D Em G+ A Bm')
Bb=([[(0,Fs),(1,A4),(2,B4)],[(0,A4),(2,Fs)],[(0,E),(1,Fs),(2,B4)],[(0,A4),(2,E)],[(0,Fs),(2,D)],[(0,E),(1.5,D),(2,A3)],[(0,B3),(1,D),(2,E)],[(0,Cs)]],'G+ D Em A G+ D Em F#m')
C=([[(0,B3),(2,D)],[(0,Fs)],[(0,E),(2,D)],[(0,A3)],[(0,B3),(1.5,E),(2,Fs)],[(0,D)],[(0,Cs),(2,A3)],[(0,B3)]],'Em Bm G+ D Em G+ A G+')
BARS=3+8+8+8+3+8+6
def shelter(dur,r):
    ev=[]; bar=0; t=.8
    def add(t,k,i,v): ev.append((float(max(0,t)),k,i,float(v)))
    def hit(t,n,v): add(t+r.normal(0,.012),'pan',int(n),min(.8,v*r.uniform(.9,1.1)))
    def pulse(): return 1.12+.38*bar/BARS                 # 54 beats a minute easing to 40
    def heart(t,p,v):
        for k in range(4):
            for off,a in ((0,1),(.34,.62)):               # lub, dub
                q=t+k*p+off+r.normal(0,.006); add(q,'heart',0,v*a); add(q,'pan',B2,.30*v*a)
    def bar_(ch,line,lv,second,pick,hv):
        nonlocal t,bar
        p=pulse(); bass,ct,_=h.CH[ch]; heart(t,p,hv); add(t-4,'pad',ch,.5+.3*lv)
        if bass!=B2: hit(t+.02,bass,.55*lv)
        on={b for b,_ in line}
        for k in range(1,8):
            if pick and k*.5 not in on and r.rand()<pick: hit(t+k*.5*p,ct[[0,1,2,1,0,2,1,2][k]%len(ct)],.36*lv)
        for b,n in line:
            hit(t+b*p,n,lv)
            low=[z for z in ct+[G3,A3,Fs3] if 3<=h.SEMI[n]-h.SEMI[z]<=9 and h.SEMI[z]%12 in {h.SEMI[c]%12 for c in ct+[bass]}]
            if second and low and b!=1.5: hit(t+b*p+.045,max(low,key=lambda z:h.SEMI[z]),lv*second)   # the other voice, just behind
        t+=4*p; bar+=1
    for k in range(13): add(k*20-10 if k else 0,'swell',0,.7)
    for k in range(int(dur//10)): add(k*10,'air',0,r.uniform(.5,.9))
    sect=[]
    def mark(n): sect.append((n,t))
    mark('heartbeat'); add(1,'bowl',0,.7)
    for c in ('Em','G+','Em'): bar_(c,[],.3,0,0,.8)
    for name,(mel,ch),lv,second,pick in [('one voice',A,.50,0,.18),('two voices',A,.52,.72,.55),('open',Bb,.60,.70,.8)]:
        mark(name); add(t,'bowl',2 if name=='open' else 0,.75)
        for line,c in zip(mel,ch.split()): bar_(c,line,lv,second,pick,.85)
    mark('listening')
    for c in ('Em','Bm','G+'): bar_(c,[],.3,0,0,1)
    mark('return'); add(t,'bowl',0,.75)
    for line,c in zip(C[0],C[1].split()): bar_(c,line,.46,.68,.35,.8)
    mark('asleep')
    for j,(c,line) in enumerate([('G+',[(0,D),(2,Fs)]),('Em',[(0,E)]),('G+',[(0,B3),(2,D)]),('Em',[(0,B3)]),('G+',[(1,D)]),('G+',[])]):
        bar_(c,line,.38-.03*j,.6 if j<3 else 0,0,.75-.11*j)
        if j in(0,3): add(t,'bowl',0,.6)
    shelter.end=t+9; shelter.sect=sect
    return sorted(e for e in ev if e[0]<dur-1)
if __name__=='__main__':
    seed=int(sys.argv[2]) if len(sys.argv)>2 else 4; shelter(999,h.rs(seed)); dur=round(shelter.end)
    h.compose=shelter; h.GAIN=1.15; ev=h.render(dur,sys.argv[1],seed); st=sys.argv[1][:-4]
    json.dump([dict(t=round(t,3),kind=k,note=i,hz=round(h.F[i],2) if k=='pan' else None,vel=round(v,3)) for t,k,i,v in ev],open(st+'-notes.json','w'))
    json.dump([dict(name=n,start=round(a,2),end=round(b,2)) for (n,a),(_,b) in zip(shelter.sect,shelter.sect[1:]+[('',dur)])],open(st+'-sections.json','w'))
    print(dur,'s',len(ev),'events',[(n,round(a)) for n,a in shelter.sect])
