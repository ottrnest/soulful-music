"""Stillness, 30 minutes: Dark to Light softened and stretched onto a grid of 10-second breaths.
Written melodies return in varied form, never as a loop. usage: stillness.py OUT.wav [seed] [30|90]"""
import sys, json, handpan as h
import dark_to_light                       # adds the major-pan notes and chords
from dark_to_light import B2,Fs3,G3,A3,B3,Cs,D,E,Fs,A4,B4,Gs3,Ds,Gs
BR=10.0
PLANS={30:[('open',0),('shadow',5),('warmth',40),('hush',82),('light',108),('rest',156),('end',180)],   # in breaths
 90:[('open',0),('shadow',5),('warmth',55),('drift',145),('shadow 2',172),('warmth 2',216),('hush',300),('light',344),('rest',452),('end',540)]}
MINOR=[Fs3,G3,A3,B3,Cs,D,E,Fs,A4,B4]; MAJOR=[Fs3,Gs3,B3,Cs,Ds,E,Fs,Gs,B4]
# eight-bar melodies: (beat, note) per bar
WARM=[([[(0,B3),(1.5,D),(2,Fs)],[(0,E),(2,D)],[(0,Fs),(1.5,A4),(2,B4)],[(0,A4),(1.5,Fs)],[(0,Fs),(1.5,E),(2,D)],[(0,E),(1,Cs)],[(0,D),(1.5,Cs),(2,B3)],[(0,B3)]],'G+ A G D Em A G+ G'),
 ([[(0,Fs),(2,E)],[(0,D),(1,E)],[(0,Cs),(2,D)],[(0,B3)],[(0,D),(1.5,E),(2,Fs)],[(0,A4),(2,Fs)],[(0,E),(1.5,D),(2,Cs)],[(0,D)]],'D G F#m Em G D A D'),
 ([[(1,A4),(2,Fs)],[(0,D),(2,E)],[(0,Fs)],[(1,B4),(2,A4)],[(0,Fs),(1,D)],[(0,E),(2,Cs)],[(0,B3),(1.5,Cs),(2,D)],[(0,B3)]],'D G+ Bm G D A Em G')]
LIGHT=[([[(0,Fs),(1,Gs),(2,B4)],[(0,Gs),(2.5,Fs)],[(0,Fs),(1.5,Ds),(2,E),(3,Fs)],[(0,Cs)],[(0,Ds),(1,Fs),(2,Gs)],[(0,B4),(2,Gs)],[(0,Fs),(1.5,E),(2,Ds),(3,Cs)],[(0,B3)]],'BM EM BM F#s G#m EM F#s BM'),
 ([[(0,Ds),(2,Cs)],[(0,B3),(2,E)],[(0,Gs),(2,Fs)],[(0,Ds)],[(0,E),(1,Fs),(2,Gs)],[(0,Fs),(2,Ds)],[(0,Cs),(2,E)],[(0,Ds)]],'BM EM EM BM EM G#m F#s BM'),
 ([[(1,B4),(3,Gs)],[(0,Fs)],[(1,Gs),(3,E)],[(0,Ds)],[(0,Cs),(1,Ds),(2,Fs)],[(0,E),(2,Gs)],[(0,Fs),(2,Cs)],[(0,B3)]],'G#m BM EM BM F#s EM F#s BM')]
# used only by the 90-minute plan
WARM2=[([[(0,D)],[(0,E),(1,Fs)],[(0,D),(2,B3)],[(0,Cs)],[(0,B3),(2,D)],[(0,Fs),(2,E)],[(0,D),(1,Cs)],[(0,B3)]],'G Em Bm A G+ D A Bm'),
 ([[(0,A4),(1.5,B4)],[(0,Fs)],[(0,E),(1.5,Fs),(2,D)],[(0,E)],[(1,Fs),(2,A4)],[(0,Fs),(2,D)],[(0,Cs),(1,D),(2,E)],[(0,Fs)]],'D Bm Em A D G F#m D'),
 ([[(0,G3),(1,B3),(2,D)],[(0,Cs)],[(0,A3),(1,D),(2,E)],[(0,D)],[(0,B3),(1,E),(2,Fs)],[(0,E),(2,D)],[(0,Cs),(2,A3)],[(0,B3)]],'G F#m D G Em G+ A G')]
LIGHT2=[([[(0,B3),(2,Ds)],[(0,Fs)],[(0,Gs),(1,Fs),(2,E)],[(0,Ds)],[(0,Cs),(2,E)],[(0,Ds),(2,B3)],[(0,Cs)],[(0,B3)]],'BM BM EM BM F#s G#m F#s BM'),
 ([[(0,Gs)],[(0,Fs),(2,Ds)],[(0,E)],[(0,Ds),(2,Cs)],[(1,Ds),(2,Fs)],[(0,B4)],[(0,Gs),(2,Fs)],[(0,Fs)]],'EM BM EM F#s G#m EM F#s BM')]
def stillness(dur,r,mins=30):
    ev=[]; plan=PLANS[mins]; long=mins>30
    def add(t,k,i,v): ev.append((max(0,t),k,i,v))
    def hit(t,n,v): add(t+r.normal(0,.014),'pan',n,min(.85,v*r.uniform(.88,1.12)))
    def pads(t,L,ch,v):
        x=t-4
        while x<t+L-7: add(x,'pad',ch,v); x+=7
    def cell(t,ns,v,s,bass=None):
        for k,n in enumerate(ns[:-1]): hit(t+k*s,n,v*(.62+.08*k))
        hit(t+(len(ns)-1)*s,ns[-1],v)
        if bass is not None: hit(t+(len(ns)-1)*s+.02,bass,v*.85)
    def vary(m,scale,amt):                 # neighbour notes, late entries, left-out notes
        o=[]
        for j,(b,n) in enumerate(m):
            u=r.rand()
            if j and u<.22*amt: continue
            if j and u<.45*amt: n=scale[max(0,min(len(scale)-1,scale.index(n)+r.choice([-1,1])))]
            if u>1-.15*amt: b+=.5
            o.append((b,n))
        return o
    def song(b0,b1,mels,scale,beat,nb,lo,hi,order):
        """8-bar melodies, two bars per breath, with a breath of air between them"""
        b=b0; q=0
        while b+4<=b1:
            mel,ch=mels[order[q%len(order)]]; ch=ch.split(); x=(b-b0)/(b1-b0)
            lv=lo+(hi-lo)*(1-abs(2*x-1))**.7; flow=[0,1,2,1,0,2][q%6]; prev=None
            for m,(line,c) in enumerate(zip(mel,ch)):
                t=(b+m/2)*BR; bass,ct,_=h.CH[c]; line=vary(line,scale,min(1,.35+.12*q)); on={y for y,_ in line}
                if c!=prev or m%2==0: hit(t,bass,.72*lv)
                pads(t,BR/2,c,.62+.35*lv); prev=c; step={0:2,1:1,2:.5}[flow]; k=1
                while k*step<nb:
                    y=k*step
                    if y not in on and r.rand()<.82: hit(t+y*beat,ct[[0,1,2,1,2,0,1,2][(k+m*flow)%8]%len(ct)],lv*(.44 if y==int(y) else .36))
                    k+=1
                for y,n in line:
                    hit(t+y*beat,n,lv)
                    low=[z for z in ct if h.F[z]<h.F[n]*.9]
                    if y==0 and low and r.rand()<.35: hit(t-.07,low[-1],lv*.5)
                if r.rand()<.15: add(t+r.uniform(2,4),'tak',0,.2)
            add(b*BR,'bowl',[0,2,1][q%3] if scale is MINOR else [0,1][q%2],.75)
            b+=4; q+=1
            if q%2==0 and b+5<=b1: hit(b*BR,ct[0],.3*lv+.1); pads(b*BR,BR,c,.6); b+=1
        while b<b1: hit(b*BR,B2 if scale is MAJOR else G3,.28); pads(b*BR,BR,'BM' if scale is MAJOR else 'G+',.55); b+=1
    for k in range(int(dur//20)): add(k*20-10 if k else 0,'swell',0 if k%3 else 1,.8)
    for k in range(int(dur//BR)): add(k*BR+.2,'air',0,r.uniform(.6,1))
    # open: bowls, then single notes
    add(.3,'bowl',0,.9); pads(8,45,'ped',.45); add(24,'bowl',1,.6)
    for t,n,v in [(20,B2,.4),(23,Fs3,.3),(30,B3,.35),(33.5,D,.3),(40,B2,.42),(43,Cs,.34),(45,Fs,.32)]: hit(t,n,v)
    # shadow: the short-short-short-long figure, one per breath, answered then left to ring
    def shadow(b0,b1):
     prog='Bm G Em Bm|Bm A G F#m|Em G D Bm|G Bm A Em|Bm D G F#m'.split('|'); b=b0; q=int(b0>60)*3
     base=[[B3,Cs,D,Fs3],[A3,B3,Cs,G3],[D,E,Fs,B3],[E,Fs,A4,Cs],[Cs,D,E,A3],[Fs,E,D,Cs]]
     while b<b1:
         x=(b-b0)/(b1-b0); lv=.40+.20*(1-abs(2*x-1)); s=r.uniform(.62,.80)
         for j,c in enumerate(prog[q%5].split()):
             if b>=b1: break
             t=b*BR; bass,ct,_=h.CH[c]; pads(t,BR,c,.6)
             ns=list(base[(q+j*2)%6]); 
             if q>1 and r.rand()<.5: ns=[MINOR[max(0,min(9,MINOR.index(n)+int(r.choice([-1,1]))))] for n in ns[:3]]+ns[3:]
             tones={h.SEMI[z]%12 for z in ct+[bass]}
             ns[-1]=min([z for z in MINOR if h.SEMI[z]%12 in tones],key=lambda z:abs(h.SEMI[z]-h.SEMI[ns[-1]]))
             if j<3 or r.rand()<.4: cell(t,ns,lv,s,bass)
             else: hit(t,bass,lv*.8)
             for k in range(r.randint(1,5)): hit(t+4.4+k*1.25,ct[[0,1,2,1][k%4]%len(ct)],lv*.52)
             if j==2: cell(t+6.2,[ct[1],ct[-1],ct[1],ct[0]],lv*.5,s)      # far-off answer
             if j==0: add(t,'bowl',[0,1,0,2][q%4] if c!='G' else 0,.7)
             b+=1
         q+=1
    # hush: a pulse at the edge of hearing; the major light seeps in over the last 80 seconds
    def hush(b0,b1):
     L=b1-b0; line=[B3,D,Cs,Fs,E,Cs,A3,B3,Fs,D,E,Cs,Fs3,B3]
     for j in range(L):
         b=b0+j; t=b*BR; dawn=max(0,(j-L+8)/8)
         pads(t,BR,'BM' if dawn>.4 else 'ped',.38+.35*dawn)
         if j%2==0 or dawn: cell(t,[B2]*4,.20+.10*dawn,.72)
         if dawn: ns=[[Fs3,B3],[B3,Cs],[Cs,Fs],[B3,Ds],[Ds,Fs],[Cs,E],[Ds,Gs],[Fs,B4]][j-L+8]
         else: ns=[line[j%14]]+([line[(j*5+3)%14]] if j%3 else [])
         for k,n in enumerate(ns): hit(t+4.2+k*2.3,n,.32+.08*dawn)
         if j%5==0: add(t,'bowl',0,.6)
         if j%4==2: add(t+8,'tak',0,.22)
    # rest: the figure at breathing speed, thinner each time, then bowls alone
    def rest(b0,b1):
     L=b1-b0
     for j in range(L-2):
         b=b0+j; t=b*BR; f=1-j/L; c=['BM','EM','BM','G#m','EM','F#s','BM','BM'][j%8]; bass,ct,_=h.CH[c]
         pads(t,BR,c,.35+.35*f)
         if j<L-4 and j%2==0: cell(t,[[B3,Cs,Ds,Fs],[Ds,E,Fs,Gs],[Fs,Ds,Cs,B3],[Gs,Fs,E,Ds],[Cs,Ds,E,Fs3]][(j//2)%5][:4 if j<L/2 else 3],.24+.2*f,1.25,bass)
         elif j<L-4: hit(t+1,ct[j%len(ct)],.18+.18*f)
         if j%3==0: add(t,'bowl',0 if c!='EM' else 2,.45+.25*f)
     hit(dur-18,B2,.24)
    def drift(b0,b1):
     """bowls, chords and single far-apart notes"""
     for j in range(b1-b0):
         t=(b0+j)*BR; c=['G+','Em','Bm','D','G+','A','Bm'][j%7]; bass,ct,_=h.CH[c]; pads(t,BR,c,.62)
         if j%2==0: add(t,'bowl',[0,2,1][(j//2)%3] if c!='D' else 0,.65)
         for k in range(r.randint(1,4)): hit(t+1.5+k*2.7+r.uniform(-.4,.4),ct[r.randint(len(ct))],r.uniform(.22,.36))
         if j%4==1: hit(t,bass,.34)
    W,Lt=(WARM+WARM2,LIGHT+LIGHT2) if long else (WARM,LIGHT)
    for (name,b0),(_,b1) in zip(plan,plan[1:]):
        n=name.split()[0]
        if n=='warmth': song(b0,b1,W,MINOR,BR/6,3,.42,.56,([5,3,1,4,0,3,2,5,1] if name[-1]=='2' else [0,1,3,2,4,0,5,1,3]) if long else [0,1,0,2,1,0,2,0,1])
        elif n=='light': song(b0,b1,Lt,MAJOR,BR/8,4,.42,.62,[1,3,0,2,4,0,3,1,2,4,0] if long else [1,0,2,0,1,2,0,1,0])
        elif n!='open': dict(shadow=shadow,hush=hush,rest=rest,drift=drift)[n](b0,b1)
    return sorted((float(t),k,i,float(v)) for t,k,i,v in ev if t<dur-1)
if __name__=='__main__':
    seed=int(sys.argv[2]) if len(sys.argv)>2 else 7; mins=int(sys.argv[3]) if len(sys.argv)>3 else 30
    h.compose=lambda d,r: stillness(d,r,mins); h.GAIN=1.05
    ev=h.render(mins*60,sys.argv[1],seed); stem=sys.argv[1][:-4]; SECT=PLANS[mins]
    json.dump([dict(t=round(t,3),kind=k,note=i if isinstance(i,str) else int(i),hz=round(h.F[i],2) if k=='pan' else None,vel=round(v,3)) for t,k,i,v in ev],open(stem+'-notes.json','w'))
    json.dump([dict(name=a,start=b*BR,end=SECT[n+1][1]*BR) for n,(a,b) in enumerate(SECT[:-1])],open(stem+'-sections.json','w'))
    g={}
    for t,k,i,v in ev:
        if k=='pan': g.setdefault(int(t//40),[]).append(int(i))
    print(len(ev),'events;',len({tuple(x) for x in g.values()}),'distinct of',len(g),'40-second stretches; most strikes in one:',max(map(len,g.values())),'least',min(map(len,g.values())))
