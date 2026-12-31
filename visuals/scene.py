import bpy, sys, json, math, random
import numpy as np, sound
from mathutils import Vector, noise, Matrix
# Photorealistic handpan + singing bowls that answer the music. Blender Cycles through the bpy package.
# usage: scene.py LOOK NOTES.json OUT.png W H SAMPLES SECONDS     LOOK = water | sand | candle
#        scene.py water NOTES.json FRAMES_DIR W H SAMPLES START END FPS [PART PARTS]   (moving clip)
# NOTES.json is the event file saved next to each music sample: t, kind, note, vel.
look, notes, out, W, H, SPP = sys.argv[1], sys.argv[2], sys.argv[3], int(sys.argv[4]), int(sys.argv[5]), int(sys.argv[6])
S=10.0  # 1 m = 10 units
bpy.ops.wm.read_factory_settings(use_empty=True)
sc=bpy.context.scene; D=bpy.data; random.seed(4)
RIM,HH,TOP=.265,.11,-.17; RC=(RIM**2+HH**2)/(2*HH); POOL=-.335
def link(o): sc.collection.objects.link(o); return o
def mat(name, base=(.5,.5,.5), rough=.4, metal=0, **k):
    m=D.materials.new(name); m.use_nodes=True; b=m.node_tree.nodes['Principled BSDF']
    b.inputs['Base Color'].default_value=(*base,1); b.inputs['Roughness'].default_value=rough; b.inputs['Metallic'].default_value=metal
    for a,v in k.items(): b.inputs[a.replace('_',' ')].default_value=v
    return m
def nd(m,t,**k):
    n=m.node_tree.nodes.new(t)
    for a,v in k.items():
        if a in n.inputs: n.inputs[a].default_value=v
        else: setattr(n,a,v)
    return n
def ln(m,a,b): m.node_tree.links.new(a,b)
def P(m): return m.node_tree.nodes['Principled BSDF']
def coord(m,scale=(1,1,1)):
    t=nd(m,'ShaderNodeTexCoord'); mp=nd(m,'ShaderNodeMapping'); mp.inputs['Scale'].default_value=scale; ln(m,t.outputs['Object'],mp.inputs['Vector']); return mp.outputs['Vector']
def ramp(m,fac,stops):
    r=nd(m,'ShaderNodeValToRGB'); e=r.color_ramp.elements
    e[0].position,e[0].color=stops[0][0],(*stops[0][1],1); e[1].position,e[1].color=stops[-1][0],(*stops[-1][1],1)
    for p,c in stops[1:-1]: x=e.new(p); x.color=(*c,1)
    ln(m,fac,r.inputs['Fac']); return r.outputs['Color']
def bump(m,h,strength,dist):
    b=nd(m,'ShaderNodeBump',Strength=strength,Distance=dist); ln(m,h,b.inputs['Height']); ln(m,b.outputs['Normal'],P(m).inputs['Normal'])
def scuff(m,scale,lo,hi):
    n=nd(m,'ShaderNodeTexNoise',Scale=scale,Detail=8.0,Roughness=.65); ln(m,coord(m),n.inputs['Vector'])
    r=nd(m,'ShaderNodeMapRange'); r.inputs['From Min'].default_value=.3; r.inputs['From Max'].default_value=.7; r.inputs['To Min'].default_value=lo; r.inputs['To Max'].default_value=hi
    ln(m,n.outputs['Fac'],r.inputs['Value']); ln(m,r.outputs['Result'],P(m).inputs['Roughness']); return n
def wood(name,axis,dark=(.075,.030,.014),light=(.40,.20,.095),sc_=3.0,rough=.32):
    m=mat(name,rough=rough,Coat_Weight=.25,Coat_Roughness=.18)
    s=[7*sc_]*3; s[axis]=.55*sc_
    v=coord(m,s); n=nd(m,'ShaderNodeTexNoise',Scale=1.0,Detail=9.0,Roughness=.62,Distortion=1.2); ln(m,v,n.inputs['Vector'])
    s2=[60*sc_]*3; s2[axis]=2.2*sc_
    v2=coord(m,s2); p=nd(m,'ShaderNodeTexNoise',Scale=1.0,Detail=3.0); ln(m,v2,p.inputs['Vector'])
    c=ramp(m,n.outputs['Fac'],[(.28,dark),(.5,tuple((a+b)/2.3 for a,b in zip(dark,light))),(.72,light)])
    mx=nd(m,'ShaderNodeMix',data_type='RGBA',blend_type='MULTIPLY'); mx.inputs[0].default_value=.55
    ln(m,c,mx.inputs[6]); ln(m,ramp(m,p.outputs['Fac'],[(.35,(.35,.3,.28)),(.55,(1,1,1))]),mx.inputs[7]); ln(m,mx.outputs[2],P(m).inputs['Base Color'])
    bump(m,p.outputs['Fac'],.12,.01); return m
WAL_Z=wood('walZ',2); WAL_X=wood('walX',0); 
BRASS=mat('brass',(.80,.52,.20),.2,1); scuff(BRASS,14,.13,.30)
BRASSD=mat('brassdull',(.62,.38,.15),.32,1); scuff(BRASSD,9,.22,.42)
STEEL=mat('steel',(.72,.73,.75),.07,1); scuff(STEEL,20,.03,.12)
GLASS=mat('glass',(.93,1,.97),.0,0,IOR=1.5,Transmission_Weight=1.0)
LEATH=mat('leather',(.09,.035,.02),.55); vo=nd(LEATH,'ShaderNodeTexVoronoi',Scale=60.0); ln(LEATH,coord(LEATH),vo.inputs['Vector']); bump(LEATH,vo.outputs['Distance'],.3,.01)
# ---------- meshes
def mesh(name,v,f,m,smooth=True):
    me=D.meshes.new(name); me.from_pydata(v,[],f); me.update()
    if smooth: me.polygons.foreach_set('use_smooth',[True]*len(me.polygons))
    if m: me.materials.append(m)
    return link(D.objects.new(name,me))
def lathe(name,prof,m,n=96):
    v=[];f=[];k=len(prof)
    for i in range(n):
        a=2*math.pi*i/n
        for r,z in prof: v.append((r*S*math.cos(a),r*S*math.sin(a),z*S))
    for i in range(n):
        for j in range(k-1): a=i*k+j; b=((i+1)%n)*k+j; f.append((a,b,b+1,a+1))
    return mesh(name,v,f,m)
def smooth(pts,n=10):
    # Catmull-Rom through profile points
    o=[]; p=[pts[0]]+pts+[pts[-1]]
    for i in range(1,len(p)-2):
        for t in np.linspace(0,1,n,endpoint=False):
            a,b,c,d=[np.array(q) for q in p[i-1:i+3]]
            o.append(tuple(.5*((2*b)+(-a+c)*t+(2*a-5*b+4*c-d)*t*t+(-a+3*b-3*c+d)*t**3)))
    o.append(pts[-1]); return [(max(r,0.00001),z) for r,z in o]
def rodo(name,a,b,r,m,n=32,parent=None):
    a,b=Vector(a)*S,Vector(b)*S; d=b-a
    bpy.ops.mesh.primitive_cylinder_add(vertices=n,radius=r*S,depth=d.length,location=(a+b)/2); o=bpy.context.object
    o.rotation_mode='QUATERNION'; o.rotation_quaternion=d.to_track_quat('Z','Y'); o.data.materials.append(m)
    o.data.polygons.foreach_set('use_smooth',[len(p.vertices)==4 for p in o.data.polygons]); 
    if parent: o.parent=parent
    return o
def sph(name,p,r,m,parent=None,seg=64):
    bpy.ops.mesh.primitive_uv_sphere_add(segments=seg,ring_count=seg//2,radius=r*S,location=Vector(p)*S); o=bpy.context.object; o.name=name
    bpy.ops.object.shade_smooth(); o.data.materials.append(m)
    if parent: o.parent=parent
    return o
# ---------- handpan, real 53 cm size. Tone fields are pressed flats with a raised-or-dimpled centre.
PAN=mat('pan',(.23,.22,.24),.3,1)
pn=scuff(PAN,2.2,.2,.42); 
ln(PAN,ramp(PAN,pn.outputs['Fac'],[(.3,(.20,.115,.06)),(.45,(.27,.185,.115)),(.58,(.19,.2,.235)),(.74,(.30,.26,.22))]),P(PAN).inputs['Base Color'])
hn=nd(PAN,'ShaderNodeTexVoronoi',Scale=2.6,feature='SMOOTH_F1'); ln(PAN,coord(PAN),hn.inputs['Vector']); bump(PAN,hn.outputs['Distance'],.05,.05)
fields=[]
for i in range(10):   # notes 1..10 zigzag round the ring from low (far side) to high (near side), as on a real handpan
    k=(i+1)//2*(1 if i%2 else -1); a=math.radians(90+18+36*k); sz=.050-.0015*i; fields.append((.176*math.cos(a),.176*math.sin(a),a,sz*.98,sz*.86))
nr,na=230,900
r=np.linspace(0,RIM,nr); A=np.linspace(0,2*np.pi,na,endpoint=False); R,AA=np.meshgrid(r,A,indexing='ij'); X=R*np.cos(AA); Y=R*np.sin(AA)
Z=TOP-(RC-np.sqrt(RC**2-R**2))
Z=Z+np.where(R<.062,0.0,0)  # shell
Z-= .004*np.exp(-((R-.062)/.007)**2); d=np.clip(R/.03,0,1); Z+=.013*(1-d**2)**2
for x,y,a,p,q in fields:
    u=(X-x)*np.cos(a)+(Y-y)*np.sin(a); v=-(X-x)*np.sin(a)+(Y-y)*np.cos(a); e=np.sqrt((v/p)**2+(u/q)**2)
    Z-=.0042*np.clip(1-e**6,0,1)*(e<1)*np.clip((1-e)*6,0,1); 
    e2=np.sqrt((v/(p*.42))**2+(u/(q*.42))**2); Z-=.0045*np.clip(1-e2**2,0,1)**1.5
verts=np.stack([X,Y,Z],-1).reshape(-1,3)*S
idx=np.arange(nr*na).reshape(nr,na); nx=np.roll(idx,-1,1)
fc=np.stack([idx[:-1],idx[1:],nx[1:],nx[:-1]],-1).reshape(-1,4)
pan=mesh('pan',verts.tolist(),fc.tolist(),PAN)
MASK=[np.exp(-(R/.050)**4).ravel()]+[np.exp(-(((-(X-x)*np.sin(a)+(Y-y)*np.cos(a))/(p*.95))**2+(((X-x)*np.cos(a)+(Y-y)*np.sin(a))/(q*.95))**2)**1.2*1.6).ravel() for x,y,a,p,q in fields]
GL=pan.data.attributes.new('glow','FLOAT','POINT')
ga=nd(PAN,'ShaderNodeAttribute',attribute_name='glow'); P(PAN).inputs['Emission Color'].default_value=(1,.40,.10,1); ln(PAN,ga.outputs['Fac'],P(PAN).inputs['Emission Strength'])
EV=[(e['t'],e['kind'],e['note'],e['vel']) for e in json.load(open(notes))]
def glow(T):
    g=np.zeros(nr*na)
    for t,k,i,v in EV:
        d=T-t
        if k=='pan' and 0<=d<6: g+=MASK[i]*v*(1.8 if look=='sand' else 3.2)*(1-math.exp(-d/.04))*math.exp(-d/1.1)
    GL.data.foreach_set('value',g.astype('f')); pan.data.update()
zr=TOP-HH
lathe('rim',[(RIM-.004,zr+.0035),(RIM+.006,zr+.0025),(RIM+.0085,zr),(RIM+.006,zr-.0035),(RIM-.004,zr-.0045)],BRASSD,256)
lathe('under',[(math.sqrt(max(RC**2-(RC-HH+t)**2,0))if t>0 else RIM,zr-.002-(t)) for t in np.linspace(0,HH*.98,40)],PAN,200)
# ---------- helpers for surroundings
def bowl(x,y,z,r,m,tilt=0):
    h=r*.62; p=[(.0001,0),(r*.45,.0),(r*.72,h*.12),(r*.93,h*.45),(r*1.0,h*.8),(r*.985,h*.98),(r*.965,h),(r*.945,h*.98),(r*.955,h*.8),(r*.885,h*.47),(r*.68,h*.17),(r*.42,h*.06),(.0001,h*.055)]
    o=lathe('bowl',smooth(p,8),m,160); o.location=(x*S,y*S,z*S); o.rotation_euler=(tilt,0,0); return o
BOWL=mat('bowl',(.70,.42,.16),.28,1); bn=scuff(BOWL,3,.2,.45); ln(BOWL,ramp(BOWL,bn.outputs['Fac'],[(.3,(.28,.13,.05)),(.5,(.62,.36,.13)),(.7,(.82,.54,.22))]),P(BOWL).inputs['Base Color'])
hv=nd(BOWL,'ShaderNodeTexVoronoi',Scale=5.5,feature='SMOOTH_F1'); ln(BOWL,coord(BOWL),hv.inputs['Vector']); bump(BOWL,hv.outputs['Distance'],.35,.06)
def area(p,t,size,e,col,shape='DISK'):
    l=D.lights.new('a','AREA'); l.energy=e; l.color=col; l.size=size*S; l.shape=shape; o=link(D.objects.new('a',l)); o.location=Vector(p)*S; o.rotation_euler=(Vector(t)-Vector(p)).to_track_quat('-Z','Y').to_euler(); return o
def emit(name,col,st):
    m=D.materials.new(name); m.use_nodes=True; nt=m.node_tree; nt.nodes.clear(); e=nt.nodes.new('ShaderNodeEmission'); e.inputs[0].default_value=(*col,1); e.inputs[1].default_value=st; o=nt.nodes.new('ShaderNodeOutputMaterial'); nt.links.new(e.outputs[0],o.inputs[0]); return m
def world(stops,strength=1):
    w=D.worlds.new('w'); sc.world=w; w.use_nodes=True; nt=w.node_tree; g=nt.nodes.new('ShaderNodeTexCoord'); x=nt.nodes.new('ShaderNodeSeparateXYZ'); r=nt.nodes.new('ShaderNodeValToRGB'); b=nt.nodes['Background']
    e=r.color_ramp.elements; e[0].position,e[0].color=stops[0][0],(*stops[0][1],1); e[1].position,e[1].color=stops[-1][0],(*stops[-1][1],1)
    for p,c in stops[1:-1]: q=e.new(p); q.color=(*c,1)
    nt.links.new(g.outputs['Generated'],x.inputs[0]); nt.links.new(x.outputs['Z'],r.inputs[0]); nt.links.new(r.outputs[0],b.inputs[0]); b.inputs[1].default_value=strength
def grid(name,x0,x1,y0,y1,n,m,fn):
    xs=np.linspace(x0,x1,n); k=int(n*(y1-y0)/(x1-x0)); ys=np.linspace(y0,y1,k); XX,YY=np.meshgrid(xs,ys); ZZ=fn(XX,YY)
    me=D.meshes.new(name); co=np.stack([XX,YY,ZZ],-1).reshape(-1,3)*S; i=np.arange(k*n).reshape(k,n); q=np.stack([i[:-1,:-1],i[:-1,1:],i[1:,1:],i[1:,:-1]],-1).reshape(-1,4)
    me.vertices.add(len(co)); me.vertices.foreach_set('co',co.astype('f').ravel()); me.loops.add(q.size); me.loops.foreach_set('vertex_index',q.astype('i').ravel()); me.polygons.add(len(q)); me.polygons.foreach_set('loop_start',np.arange(0,q.size,4,dtype='i')); me.update(calc_edges=True); me.polygons.foreach_set('use_smooth',np.ones(len(q),bool)); me.materials.append(m); return link(D.objects.new(name,me))
cam_p,cam_t,lens=(.22,-1.35,.16),(0,0,-.205),44
MOON=len(sys.argv)>7 and sys.argv[7]=='moon'; PLATES=MOON or len(sys.argv)>7 and sys.argv[7]=='plates'   # save the layers that live.py paints on
MT=float(sys.argv[7]) if len(sys.argv)>7 and not PLATES else 14.0  # moment in the music, seconds
expo=0
if look=='water':
    WAT=mat('water',(.002,.006,.009),.015,0,IOR=1.333); wn=nd(WAT,'ShaderNodeTexNoise',Scale=1.1,Detail=3.0); ln(WAT,coord(WAT,(1,.5,1)),wn.inputs['Vector']); bump(WAT,wn.outputs['Fac'],.05,.05)
    def hum(X,Y,T):   # every note sends one ring out from the steel (or from the struck bowl); higher notes make finer ripples
        Z=np.zeros_like(X)+POOL
        for t,k,i,v in EV:
            d=T-t
            if k not in('pan','bowl') or not .02<d<7: continue
            if k=='pan': dr=np.hypot(X,Y)-.262; lam=.046-.0026*i; amp=.0024*v; dec=2.2
            else: dr=np.hypot(X+.47,Y-.16)-.085; lam=.030; amp=.0024*v; dec=3.2
            c=.21; w=.035+.022*d; ph=dr-c*d
            Z+=amp*math.exp(-d/dec)*np.exp(-(ph/w)**2)*np.cos(2*np.pi*ph/lam)*(dr>-.02)/np.sqrt(1+np.clip(dr,0,None)/.25)
        return Z
    WG=grid('water',-1.1,1.1,-1.0,1.2,750,WAT,lambda X,Y:hum(X,Y,MT))
    bpy.ops.mesh.primitive_plane_add(size=800,location=(0,0,(POOL-.0015)*S)); bpy.context.object.data.materials.append(WAT)
    world([(0,(.12,.23,.28)),(.07,(.075,.16,.215)),(.3,(.024,.06,.10)),(1,(.006,.016,.034))],1.0)
    cam_p,cam_t,lens=(.16,-1.25,.05),(0,0,-.16),42
    sph('moon',(-20,70,3.9),1.0,emit('moon',(1,.74,.46),1.7),seg=48)
    # misty ridges
    for k,(dy,h,c) in enumerate([(26,1.15,(.088,.180,.225)),(17,.60,(.050,.110,.140)),(11,.26,(.018,.045,.060))]):
        v=[];f=[];n=300
        for i in range(n):
            x=(i/(n-1)-.5)*50; z=h*(.45+.9*abs(noise.fractal(Vector((x*.12+k*7.3,k*3.1,0)),1.0,2.0,6))); v+= [(x*S,dy*S,-5),(x*S,dy*S,z*S)]
        for i in range(n-1): f.append((2*i,2*i+2,2*i+3,2*i+1))
        mesh('ridge',v,f,emit('r',c,1.0),False)
    L=emit('lan',(1,.33,.07),3.2)
    for x,y in[(-1.5,3.2),(-.62,4.6),(1.9,4.0),(1.05,6.2),(-2.6,6.6),(3.3,7.5),(.2,8.4)]: sph('lan',(x,y,POOL+.045),.032,L,seg=24)
    for x,y,r in[(-.47,.16,.085),(.50,.24,.10)]: bowl(x,y,POOL-.02,r,BOWL)   # half-floating singing bowls
    area((-.9,.75,.75),(0,0,-.1),.5,1050,(1,.62,.32)); area((.9,-.35,1.0),(0,0,-.1),.9,200,(.45,.68,1)); area((0,1.4,.9),(0,0,0),.8,260,(.4,.65,1))
elif look=='sand':
    SAND=mat('sand',(.62,.47,.33),.9); a=nd(SAND,'ShaderNodeTexNoise',Scale=90.0,Detail=2.0); ln(SAND,coord(SAND),a.inputs['Vector']); ln(SAND,ramp(SAND,a.outputs['Fac'],[(.3,(.40,.28,.18)),(.5,(.66,.50,.35)),(.72,(.86,.72,.54))]),P(SAND).inputs['Base Color']); bump(SAND,a.outputs['Fac'],.5,.02)
    SR0,SR1=.285,.80      # the vibrating ring of sand around the pan
    WV=sound.Waves(notes.replace('-notes.json','.mp3'))
    def sand(X,Y,T,rake=1):
        r=np.hypot(X,Y); edge=1/(1+np.exp((SR0+.008-r)/.004)); k=1/(1+np.exp((r-SR1)/.004)); x=np.clip(r-.262,0,None)
        w=0 if T is None else WV.height(x,T)*np.clip(x/.03,0,1)*np.exp(-x/.6)*k                 # the sound itself, rolling outward
        # sound is a push and pull: the raked lines crowd and spread as it passes, and the bed rises and falls with it
        Z=POOL+.004+rake*edge*k*.0045*np.cos(2*np.pi*(r-.30-2.5*w)/.026)+(1-k)*.0045*np.cos(2*np.pi*Y/.026)+(w if T is not None else 0)
        return Z
    SG=grid('sand',-1.05,1.05,-.95,1.05,950,SAND,lambda X,Y:sand(X,Y,MT))
    # loose grains that hop while the steel rings
    NG=5200; rg=np.random.RandomState(5); gr=np.sqrt(rg.uniform(.275**2,.78**2,NG)); gt=rg.uniform(0,2*np.pi,NG); GX0,GY0=gr*np.cos(gt),gr*np.sin(gt); gs=rg.uniform(.0006,.0013,NG); gj=rg.uniform(.35,1,NG); gp=rg.uniform(0,1,NG)
    OV=np.array([(1,0,0),(0,1,0),(-1,0,0),(0,-1,0),(0,0,1),(0,0,-1)],float); OF=[(0,1,4),(1,2,4),(2,3,4),(3,0,4),(1,0,5),(2,1,5),(3,2,5),(0,3,5)]
    def grains(T):
        z=sand(GX0,GY0,T)+gs*.6; up=np.zeros(NG)
        for t,k,i,v in EV:
            d=T-t-(gr-.262)/1.6
            if k!='pan': continue
            vz=.22*v*np.exp(-np.clip(d,0,None)/.75)*gj; per=2*vz/9.81; hop=(d>0)&(d<4)&(vz>.07)
            f=np.mod(d/np.maximum(per,1e-4)+gp,1); up=np.maximum(up,np.where(hop,vz*f*per-.5*9.81*(f*per)**2,0))
        c=np.stack([GX0,GY0,z+up],-1)[:,None,:]+OV[None]*gs[:,None,None]
        return (c*S).reshape(-1,3)
    GRM=mat('grain',(.80,.62,.42),.6)
    GRAIN=mesh('grains',grains(MT).tolist(),[tuple(a+6*j for a in f) for j in range(NG) for f in OF],GRM)
    WALL=mat('wall',(.74,.60,.47),.95); w=nd(WALL,'ShaderNodeTexNoise',Scale=.5,Detail=10.0,Roughness=.65); ln(WALL,coord(WALL),w.inputs['Vector']); bump(WALL,w.outputs['Fac'],.4,.15); ln(WALL,ramp(WALL,w.outputs['Fac'],[(.3,(.60,.45,.34)),(.7,(.80,.66,.52))]),P(WALL).inputs['Base Color'])
    bpy.ops.mesh.primitive_plane_add(size=80,location=(0,10.4,0),rotation=(math.pi/2,0,0)); bpy.context.object.data.materials.append(WALL)
    world([(0,(.30,.25,.22)),(.5,(.42,.38,.36)),(1,(.30,.36,.46))],.42)
    l=D.lights.new('sun','SUN'); l.energy=5.2; l.color=(1,.76,.50); l.angle=.018; o=link(D.objects.new('sun',l)); sd=Vector((-.74,.50,-.52) if MOON else (.80,.62,-.43)).normalized(); l.color=(.60,.76,1) if MOON else (1,.76,.50); o.rotation_euler=sd.to_track_quat('-Z','Y').to_euler()
    LEAF=mat('leaf',(.05,.1,.03),.6)
    cam_p,cam_t,lens=(.20,-1.28,.27),(0,.02,-.245),44
    LV=link(D.objects.new('sway',None))
    # palm frond out of frame throws the shadows
    for (tx,tz,ang,ln_) in[(-.05,.02,.45,.62),(.62,-.12,2.4,.5)]:
        c=Vector((tx,1.04,tz))-sd*1.75
        for i in range(17):
            t=i/16; b=c+Vector((math.cos(ang),0,math.sin(ang)))*(t-.5)*ln_
            for q in(-1,1):
                dv=Vector((math.cos(ang+q*(1.15-.5*t)),0,math.sin(ang+q*(1.15-.5*t)))); n=Vector((-dv.z,0,dv.x)); Lh=.24*math.sin(math.pi*(.15+.8*t))
                mesh('lf',[(b)*S,(b+dv*Lh*.4+n*.011)*S,(b+dv*Lh)*S,(b+dv*Lh*.4-n*.011)*S],[(0,1,2,3)],LEAF,False).parent=LV
    bowl(-.52,.36,POOL,.10,BOWL); bowl(.58,.50,POOL,.075,BOWL)
    STONE=mat('stone',(.10,.095,.09),.55); sn=nd(STONE,'ShaderNodeTexNoise',Scale=3.0,Detail=8.0); ln(STONE,coord(STONE),sn.inputs['Vector']); bump(STONE,sn.outputs['Fac'],.2,.05)
    for x,z,a,b in[(.60,.018,.075,.030),(.605,.066,.052,.022),(.598,.100,.034,.016)]:
        o=sph('st',(x,.08,POOL+z),1/S,STONE); o.scale=(a*S,a*.82*S,b*S)
else:
    TAB=wood('table',0,(.022,.009,.005),(.105,.045,.02),.9,.24)
    bpy.ops.mesh.primitive_plane_add(size=70,location=(0,0,POOL*S)); bpy.context.object.data.materials.append(TAB)
    # felt ring under the pan
    lathe('ring',smooth([(.10,POOL+.001),(.125,POOL+.012),(.15,POOL+.001)],6),mat('felt',(.12,.02,.03),1,0,Sheen_Weight=.6))
    world([(0,(.006,.003,.003)),(.5,(.05,.022,.014)),(1,(.012,.006,.006))],1)
    WAX=mat('wax',(.95,.74,.55),.45,0,Subsurface_Weight=.8,Subsurface_Scale=.25); WAX.node_tree.nodes['Principled BSDF'].inputs['Subsurface Radius'].default_value=(1,.55,.35)
    FL=emit('flame',(1,.42,.10),16); WICK=mat('wick',(.01,.01,.01),.9)
    for x,y,h,r_ in[(-.50,.20,.17,.034),(-.60,.10,.10,.036),(-.42,.34,.09,.03),(.53,.30,.13,.034),(.63,.18,.075,.036),(-.9,1.1,.2,.035),(-.35,1.5,.12,.035),(.35,1.4,.2,.035),(.95,1.2,.13,.035),(.05,2.1,.16,.035),(1.4,2.2,.22,.035),(-1.5,2.0,.15,.035)]:
        z=POOL+h; o=lathe('candle',smooth([(.0001,POOL+h*.94),(r_*.6,z-.006),(r_*.92,z+.001),(r_,z-.004),(r_*1.0,POOL+h*.5),(r_*1.02,POOL)],6),WAX,64); o.location=(x*S,y*S,0)
        rodo('wick',(x,y,z-.008),(x,y,z+.007),.0009,WICK,8); f=lathe('flame',smooth([(.0001,.0),(.0042,.006),(.0055,.013),(.0032,.026),(.0001,.040)],8),FL,24); f.location=(x*S,y*S,(z+.002)*S)
        l=D.lights.new('p','POINT'); l.energy=75 if y<.5 else 50; l.color=(1,.50,.20); l.shadow_soft_size=.09; q=link(D.objects.new('p',l)); q.location=(x*S,y*S,(z+.022)*S)
    bowl(.42,.10,POOL,.085,BOWL); bowl(.60,.44,POOL,.12,BOWL); bowl(-.72,.36,POOL,.10,BOWL)
    area((-.5,-.9,1.2),(0,0,-.1),.6,750,(1,.70,.46)); area((.7,.9,.8),(0,0,0),.4,560,(1,.58,.30))
# ---------- camera
c=D.cameras.new('c'); co=link(D.objects.new('c',c)); co.location=Vector(cam_p)*S; co.rotation_euler=(Vector(cam_t)-Vector(cam_p)).to_track_quat('-Z','Y').to_euler(); c.lens=lens; c.clip_end=2000
c.dof.use_dof=True; c.dof.focus_distance=(Vector(cam_p)).length*S; c.dof.aperture_fstop=.35
sc.camera=co; sc.frame_set(1)
sc.render.engine='CYCLES'; y=sc.cycles; y.device='CPU'; y.samples=SPP; y.use_adaptive_sampling=True; y.adaptive_threshold=.02; y.use_denoising=True; y.denoiser='OPENIMAGEDENOISE'; y.max_bounces=10; y.transmission_bounces=10; y.sample_clamp_indirect=6; y.caustics_refractive=False; y.caustics_reflective=False
sc.view_settings.view_transform='AgX'; sc.view_settings.look='AgX - Medium High Contrast'; sc.view_settings.exposure=expo
sc.render.resolution_x,sc.render.resolution_y=W,H; sc.render.filepath=out; sc.render.image_settings.file_format='PNG'
if PLATES:
    # usage: scene.py sand NOTES.json LAYERS_DIR W H SAMPLES plates
    import os, time
    os.makedirs(out,exist_ok=True); sc.render.use_persistent_data=True; sc.render.image_settings.file_format='OPEN_EXR'; sc.render.image_settings.color_depth='32'
    y.sample_clamp_indirect=0; GRAIN.hide_render=True; bg=sc.world.node_tree.nodes['Background'].inputs[1]; AMB=bg.default_value; SUN=l.energy
    zero=np.zeros(nr*na,'f'); me=SG.data; co=np.empty(len(me.vertices)*3,'f'); me.vertices.foreach_get('co',co); co=co.reshape(-1,3); GX,GY=(co[:,0]/S).astype('d'),(co[:,1]/S).astype('d')
    def bed(T,rake): co[:,2]=sand(GX,GY,T,rake)*S; me.vertices.foreach_set('co',co.ravel()); me.update()
    def shot(name,spp,sun,amb,g=None):
        q=time.time(); p=out+'/_tmp%d.exr'%os.getpid()
        if os.path.exists(out+'/'+name+'.npy'): return
        l.energy=sun; bg.default_value=amb; GL.data.foreach_set('value',(zero if g is None else g).astype('f')); pan.data.update(); y.samples=spp; sc.render.filepath=p; bpy.ops.render.render(write_still=True)
        im=D.images.load(p); a=np.empty(W*H*4,'f'); im.pixels.foreach_get(a); D.images.remove(im); np.save(out+'/'+name+'.npy',a.reshape(H,W,4)[::-1,:,:3].copy()); print('LAYER',name,round(time.time()-q,1),flush=True)
    if MOON:      # the same garden under a cool light from the other side; run after the plates
        bed(None,1); shot('rake_moon',SPP,SUN,0); bed(None,0); shot('flat_moon',SPP,SUN,0)
        json.dump(dict(light=[-v for v in sd]),open(out+'/moon.json','w')); sys.exit()
    bed(None,1); shot('rake_sun',SPP,SUN,0); shot('rake_amb',SPP,0,AMB)
    bed(None,0); shot('flat_amb',SPP,0,AMB)
    shot('flat_sun',SPP,SUN,0)
    rd=sc.render; rd.use_border=True; rd.border_min_x,rd.border_max_x,rd.border_min_y,rd.border_max_y=.2,.8,.15,.7
    for n in range(11): shot('glow%d'%n,max(8,SPP//3),0,0,MASK[n])
    rd.use_border=False
    if W<1000: bed(52.6,1); shot('truth',SPP,SUN,AMB)      # full render at one moment, to compare with
    # colour table: scene light to screen colour, sampled on a log scale
    N=48; ax=(np.power(2.0,np.linspace(0,1,N)*np.log2(1+16*64))-1)/64; g=np.stack(np.meshgrid(ax,ax,ax,indexing='ij'),-1).reshape(N*N,N,3)
    im=D.images.new('lut',N,N*N,float_buffer=True); im.colorspace_settings.name='Linear Rec.709'; im.pixels.foreach_set(np.concatenate([g,np.ones((N*N,N,1))],-1)[::-1].astype('f').ravel())
    sc.render.image_settings.file_format='TIFF'; sc.render.image_settings.color_depth='16'; sc.render.image_settings.color_mode='RGB'; im.save_render(out+'/lut.tif',scene=sc)
    # which pixels are sand
    W1,B0=emit('W1',(1,1,1),1),emit('B0',(0,0,0),0)
    for o in D.objects:
        if o.type=='MESH': o.data.materials.clear(); o.data.materials.append(W1 if o is SG else B0)
    sc.render.image_settings.file_format='OPEN_EXR'; sc.render.image_settings.color_mode='RGB'; shot('mask',SPP,0,0)
    json.dump(dict(cam=cam_p,target=cam_t,lens=lens,focus=c.dof.focus_distance,fstop=c.dof.aperture_fstop,scale=S,light=[-v for v in sd]),open(out+'/camera.json','w')); os.remove(out+'/_tmp%d.exr'%os.getpid()); sys.exit()
if len(sys.argv)<=8:
    glow(MT); bpy.ops.render.render(write_still=True); sys.exit()
# ---------- moving clip (water or sand)
import os, time
t0,t1,fps=float(sys.argv[7]),float(sys.argv[8]),int(sys.argv[9]); part,parts=(int(sys.argv[10]),int(sys.argv[11])) if len(sys.argv)>11 else (0,1)
os.makedirs(out,exist_ok=True); sc.render.use_persistent_data=True
G=WG if look=='water' else SG; surf=hum if look=='water' else sand
me=G.data; co=np.empty(len(me.vertices)*3,'f'); me.vertices.foreach_get('co',co); co=co.reshape(-1,3); GX,GY=(co[:,0]/S).astype('d'),(co[:,1]/S).astype('d')
lans=[(o,o.location.copy()) for o in D.objects if o.name.startswith('lan')]
cam0=Vector(cam_p); n=int(round((t1-t0)*fps))
for f in range(part,n,parts):
    p='%s/%05d.png'%(out,f)
    if os.path.exists(p): continue
    T=t0+f/fps; q=time.time(); glow(T); co[:,2]=surf(GX,GY,T)*S; me.vertices.foreach_set('co',co.ravel()); me.update()
    for k,(o,l) in enumerate(lans): o.location=l+Vector((.12*S*math.sin(T*.05+k),0,.004*S*math.sin(T*.9+k*2)))
    if look=='sand':
        GRAIN.data.vertices.foreach_set('co',grains(T).astype('f').ravel()); GRAIN.data.update()
        LV.location=(.10*math.sin(T*.63),0,.07*math.sin(T*.47+1))
    cp=cam0+Vector((.05*math.sin(2*math.pi*T/120),0,.006*math.sin(2*math.pi*T/10)))   # the camera breathes once per bar
    co_=sc.camera; co_.location=cp*S; co_.rotation_euler=(Vector(cam_t)-cp).to_track_quat('-Z','Y').to_euler()
    sc.render.filepath=p; bpy.ops.render.render(write_still=True); print('FRAME',f,round(time.time()-q,1),flush=True)
