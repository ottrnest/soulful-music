// The sand garden in real time. Metres and seconds; x right, y away from the viewer, z up. The handpan sits at 0,0.
// Same rules as the video (visuals/field.py, sound.py, live.py), worked out on the graphics chip.
import * as THREE from 'three';
export const RIM = .262, LEVEL = -.331, OUT = .92, SPAN = 1.1, MAXN = 9, NP = 1024, LEN = 2.2;
// size where it meets the sand, raked rings around it, how strongly it echoes
export const KINDS = {bowl: {name: 'Singing bowl', a: .062, rings: 4, echo: .55}, rock: {name: 'Rock', a: .100, rings: 5, echo: .65}, pebble: {name: 'Pebble', a: .036, rings: 2, echo: .5}, cairn: {name: 'Stacked stones', a: .062, rings: 3, echo: .6}};
const V3 = THREE.Vector3, mix = (a, b, t) => a.map((v, i) => v*(1-t)+b[i]*t), ss = (a, b, x) => { const t = Math.min(1, Math.max(0, (x-a)/(b-a))); return t*t*(3-2*t); };
//        where light travels, lamp, its strength, sky light on sand, upper sky, low sky, near hills
const LIGHTS = [
  {d: [-.93, .12, -.27], c: [1, .74, .56], g: [.72, .70, .74], s: [.62, .66, .80], hi: [.20, .30, .50], lo: [1.00, .62, .50], dk: [.17, .16, .23]},
  {d: [.55, .47, -.78], c: [1, .95, .86], g: [1, 1, 1], s: [1, 1, 1.02], hi: [.17, .34, .66], lo: [.80, .86, .92], dk: [.20, .24, .29]},
  {d: [.92, -.20, -.26], c: [1, .60, .38], g: [1, .84, .78], s: [.62, .48, .56], hi: [.20, .19, .37], lo: [1.05, .44, .26], dk: [.15, .085, .13]},
  {d: [-.62, -.45, -.52], c: [.60, .76, 1], g: [.090, .130, .205], s: [.050, .078, .135], hi: [.004, .010, .027], lo: [.024, .043, .086], dk: [.0035, .0075, .017]}];
const mul = (a, b) => a.map((v, i) => v*b[i]), unit = d => { const l = Math.hypot(...d); return d.map(v => v/l); };
export function light(u) {
  const i = Math.min(2, Math.floor(u)), f = u-i, a = LIGHTS[i], b = LIGHTS[i+1], o = {hi: mix(a.hi, b.hi, f), lo: mix(a.lo, b.lo, f), dk: mix(a.dk, b.dk, f), s: mix(a.s, b.s, f)};
  const A = mul(a.c, a.g), B = mul(b.c, b.g);
  if (i < 2) { o.d = unit(mix(unit(a.d), unit(b.d), f)); o.sun = mix(A, B, f); }
  else if (f < .5) { o.d = unit([a.d[0], a.d[1], a.d[2]*(1-1.2*f)]); o.sun = mix(A, B, f).map(v => v*(1-ss(.25, .5, f))+.0); }     // the sun sinks, then the moon takes over
  else { o.d = unit(b.d); o.sun = B.map(v => v*ss(.5, .85, f)); }
  return o;
}
const NOISE = `
float h1(vec3 p){p=fract(p*.1031);p+=dot(p,p.zyx+31.32);return fract((p.x+p.y)*p.z);}
float vn(vec3 p){vec3 i=floor(p),f=p-i;f=f*f*(3.-2.*f);return mix(mix(mix(h1(i),h1(i+vec3(1,0,0)),f.x),mix(h1(i+vec3(0,1,0)),h1(i+vec3(1,1,0)),f.x),f.y),mix(mix(h1(i+vec3(0,0,1)),h1(i+vec3(1,0,1)),f.x),mix(h1(i+vec3(0,1,1)),h1(i+vec3(1,1,1)),f.x),f.y),f.z);}
float fbm(vec3 p){float s=0.,a=.5;for(int i=0;i<5;i++){s+=a*vn(p);p=p*2.03+7.1;a*=.56;}return s*.98;}`;
const THINGSG = `uniform vec4 uT[${MAXN}];uniform vec2 uK[${MAXN}];uniform int uN;`;           // x, y, radius, -   and   rings, echo
const FLOW = `vec2 flow(vec2 p){vec2 q=p;float a=${(RIM*.9).toFixed(4)};float w=a*a/max(dot(p,p),a*a);q+=vec2(w*p.x,-w*p.y);
for(int k=0;k<uN;k++){vec2 d=p-uT[k].xy;a=uT[k].z;w=a*a/max(dot(d,d),a*a);q+=vec2(w*d.x,-w*d.y);}return q;}
float gustAt(float phi,float age,float a,float b,float c,float d){float t=age-(phi+1.3)/.30;return smoothstep(a,b,t)*(1.-smoothstep(c,d,t));}`;
// height of the sand in millimetres: raked lines, ripples, echoes, drifts
const HEIGHT = `precision highp float;precision highp sampler2D;in vec2 vUv;out vec4 o;uniform sampler2D uP;uniform float uDeep,uPitch,uSway,uEcho,uFront,uSoftAge,uSoft;${THINGSG}${NOISE}${FLOW}
float sig(float v){return 1./(1.+exp(-clamp(v,-40.,40.)));}
float P(float s){s=clamp(s/${LEN.toFixed(2)},0.,.9989)*${NP}.;int i=int(s);return mix(texelFetch(uP,ivec2(i,0),0).r,texelFetch(uP,ivec2(min(i+1,${NP-1}),0),0).r,fract(s));}
void main(){vec2 p=(vUv*2.-1.)*${SPAN.toFixed(2)};float R=length(p),rest=1.,shade=1.,lee=0.,g=0.,echo=0.;float own[${MAXN}];float ds[${MAXN}];
for(int k=0;k<uN;k++){vec4 t=uT[k];vec2 q=p-t.xy;float d=length(q),a=t.z,ro=length(t.xy);ds[k]=d;own[k]=sig((a+uK[k].x*uPitch+.006-d)/.0025)*rest;rest*=1.-sig((a+uK[k].x*uPitch+.006-d)/.0025);
vec2 u=t.xy/ro;float al=dot(p,u)-ro,cr=abs(dot(p,vec2(-u.y,u.x))),e=max(d-a,0.),pa=ro-${RIM}-a,m=max(al,0.);
shade*=1.-.65*sig(al/.02)*exp(-pow(cr/(a*1.1+.25*m),2.))*exp(-m/.5);
echo+=1.7*uK[k].y*sqrt(a/(a+e))*exp(-e/.35)*clamp(e/.012,0.,1.)*exp(-pa/.75)*P(pa+e);
lee+=.10*a*exp(-pow((q.x-1.25*a)/(1.1*a),2.)-pow(q.y/(.62*a),2.));}
float x=max(R-${RIM},0.),w=P(x)*clamp(x/.03,0.,1.)*exp(-x/.75)*sig((${(OUT+.05).toFixed(2)}-R)/.03)*shade+uEcho*echo*step(${RIM},R);
float tp=6.2831853/uPitch;g=rest*sig((R-.287)/.004)*sig((${OUT}-R)/.012)*cos(tp*(R-.30-uSway*w));
for(int k=0;k<uN;k++)g+=own[k]*cos(tp*(ds[k]-uSway*w));
float soft=1.;if(uSoft>0.)soft=1.-uSoft*gustAt(flow(p).x,uSoftAge,.5,5.,8.,26.)*(.35+.9*vn(vec3(p*7.,3.)));
o=vec4((uDeep*g*sig((uFront-x)/.012)*soft+w+lee)*1000.,0.,0.,1.);}`;
const SKYF = `uniform vec3 uHi,uLo,uDk;uniform float uMist;
float n1(float x,float s){float i=floor(x),f=x-i;f=f*f*(3.-2.*f);return mix(h1(vec3(i,s,1.7)),h1(vec3(i+1.,s,1.7)),f);}
float ridge(float a,float s){return n1(a*.11+s*9.,s)*.46+n1(a*.27,s+3.)*.27+n1(a*.7,s+5.)*.15+n1(a*1.9,s+7.)*.08+n1(a*5.,s+9.)*.04;}
vec3 mist(){return uLo*.62+uHi*.30;}
vec3 sky(vec3 v){float e=degrees(atan(v.z,length(v.xy))),a=degrees(atan(v.x,v.y));float t=pow(clamp(e/9.,0.,1.),.62);vec3 c=mix(uLo,uHi,t);float az=mod(a+38.+540.,360.)-180.;c*=1.+.35*exp(-pow(az/24.,2.))*exp(-max(e,0.)/5.);
for(int i=0;i<4;i++){float top=i==0?5.:i==1?3.8:i==2?2.6:1.45,far=i==0?.15:i==1?.30:i==2?.50:.75;far=mix(far,1.,clamp(1.-uMist,0.,1.)*.6)*min(1.,2.-uMist);float r=top*(.30+.85*ridge(a+180.,float(i)*4.+1.)),w=max(fwidth(e),.004)+.035,co=smoothstep(-w,w,r-e),f=exp(-max(e,0.)/(.42*top));
c=mix(c,mix(mix(mist(),uDk,far),mist()*1.12,.72*f*min(1.,uMist)),co);}
return mix(c,mist()*1.12,smoothstep(.55,-.1,e));}`;

export async function makeGarden(canvas, S, onProgress) {
  const shapes = await (await fetch('shapes.json')).json(); onProgress(.5);
  const img = await new Promise((ok, no) => { const i = new Image; i.onload = () => ok(i); i.onerror = no; i.src = 'lut.png'; });
  const R = new THREE.WebGLRenderer({canvas, antialias: false, powerPreference: 'high-performance'}); R.outputColorSpace = THREE.LinearSRGBColorSpace; R.toneMapping = THREE.NoToneMapping; R.shadowMap.enabled = true; R.shadowMap.type = THREE.PCFSoftShadowMap; R.shadowMap.autoUpdate = false; R.autoClear = true;
  THREE.ColorManagement.enabled = false;
  const scene = new THREE.Scene, cam = new THREE.PerspectiveCamera(35, 1, .05, 2000); cam.up.set(0, 0, 1);
  // colour table saved from Blender, so colours match the video
  const cv = document.createElement('canvas'); cv.width = 48; cv.height = 2304; const cx = cv.getContext('2d', {willReadFrequently: true}); cx.drawImage(img, 0, 0); const lut = new THREE.Data3DTexture(new Uint8Array(cx.getImageData(0, 0, 48, 2304).data.buffer), 48, 48, 48); lut.format = THREE.RGBAFormat; lut.minFilter = lut.magFilter = THREE.LinearFilter; lut.unpackAlignment = 1; lut.needsUpdate = true;
  const tri = new THREE.PlaneGeometry(2, 2), flat = new THREE.OrthographicCamera(-1, 1, 1, -1, 0, 1), VS = 'out vec2 vUv;void main(){vUv=uv;gl_Position=vec4(position.xy,0.,1.);}', pass = (fs, uniforms) => { const s = new THREE.Scene; s.add(new THREE.Mesh(tri, new THREE.ShaderMaterial({glslVersion: THREE.GLSL3, vertexShader: VS, fragmentShader: fs, uniforms, depthTest: false, depthWrite: false}))); return s; };
  // things on the sand
  const uT = {value: Array.from({length: MAXN}, () => new THREE.Vector4(9, 9, .01, 0))}, uK = {value: Array.from({length: MAXN}, () => new THREE.Vector2)}, uN = {value: 0};
  const prof = new Float32Array(NP), pt = new THREE.DataTexture(prof, NP, 1, THREE.RedFormat, THREE.FloatType); pt.needsUpdate = true;
  const hu = {uP: {value: pt}, uDeep: {value: .0045}, uPitch: {value: .026}, uSway: {value: 2.5}, uEcho: {value: 1}, uFront: {value: 2}, uSoftAge: {value: 999}, uSoft: {value: 0}, uT, uK, uN};
  const hrt = new THREE.WebGLRenderTarget(1024, 1024, {type: THREE.HalfFloatType, format: THREE.RGBAFormat, minFilter: THREE.LinearMipmapLinearFilter, magFilter: THREE.LinearFilter, generateMipmaps: true, depthBuffer: false, anisotropy: 4}), hs = pass(HEIGHT, hu);
  const sky = {uHi: {value: new V3}, uLo: {value: new V3}, uDk: {value: new V3}, uMist: {value: 1}};
  const dome = new THREE.Mesh(new THREE.SphereGeometry(900, 48, 32), new THREE.ShaderMaterial({side: THREE.BackSide, depthWrite: false, uniforms: sky, vertexShader: 'varying vec3 vD;void main(){vD=(modelMatrix*vec4(position,1.)).xyz-cameraPosition;gl_Position=projectionMatrix*viewMatrix*vec4(position+cameraPosition,1.);}', fragmentShader: `varying vec3 vD;${NOISE}${SKYF}void main(){gl_FragColor=vec4(sky(normalize(vD)),1.);}`})); dome.frustumCulled = false; dome.renderOrder = -1; scene.add(dome);
  const sun = new THREE.DirectionalLight(0xffffff, 5.2); sun.castShadow = true; sun.shadow.mapSize.set(2048, 2048); Object.assign(sun.shadow.camera, {left: -1.25, right: 1.25, top: 1.25, bottom: -1.25, near: .5, far: 8}); sun.shadow.bias = -.0006; sun.shadow.normalBias = .004; sun.shadow.radius = 2.5; scene.add(sun, sun.target);
  // the sand
  const su = {uH: {value: hrt.texture}, uL: {value: new V3}, uAmb: {value: new V3}, uSand: {value: new V3(.66, .50, .35)}, uHaze: {value: 1}, uVeil: {value: 0}, uAge: {value: 999}, uTime: {value: 0}, uSunC: {value: new V3}, uGrain: {value: 1}, uSel: {value: new THREE.Vector4(0, 0, 0, 0)}, uT, uK, uN, ...sky};
  const sand = new THREE.MeshLambertMaterial({color: 0xffffff});
  sand.onBeforeCompile = s => {
    Object.assign(s.uniforms, su); s.vertexShader = s.vertexShader.replace('#include <common>', '#include <common>\nvarying vec3 vW;').replace('#include <begin_vertex>', '#include <begin_vertex>\nvW=(modelMatrix*vec4(position,1.)).xyz;');
    s.fragmentShader = s.fragmentShader.replace('#include <common>', `#include <common>
varying vec3 vW;uniform sampler2D uH;uniform vec3 uL,uAmb,uSand,uSunC;uniform float uHaze,uVeil,uAge,uTime,uGrain;uniform vec4 uSel;${THINGSG}${NOISE}${SKYF}${FLOW}
vec2 U(vec2 p){return p/${(2*SPAN).toFixed(2)}+.5;}`).replace('#include <map_fragment>', `
vec2 p=vW.xy;vec3 vv=cameraPosition-vW;float dist=length(vv);vec2 du=dFdx(U(p)),dv=dFdy(U(p)),py=dFdy(p);float inside=step(max(abs(p.x),abs(p.y)),1.085),near=inside*(1.-smoothstep(2.8,3.8,dist)),md=1.04,ao=1.;
float px=length(vec2(length(dFdx(p)),length(dFdy(p))));
if(inside>.5){md=0.;ao=0.;vec2 s=vv.xy/max(vv.z,.02)*.001,st=normalize(uL.xy);float tl=uL.z/length(uL.xy),lod=log2(max(px/.00215,1.))*.6+.35,e=.0024/2.20,gn=(1.-smoothstep(.0005,.0018,px))*uGrain;
 for(int n=0;n<2;n++){vec2 p0=vW.xy+py*(float(n)-.5)*.5,q=p0;              // two lines of sight per pixel keep the crests smooth
  if(near>0.){float z=10.,pz=10.,pd=1e-3;for(int i=0;i<10;i++){z=10.-float(i+1)*2.;float d=z-textureGrad(uH,U(p0+s*z),du*.5,dv*.5).r;if(d<=0.){z=pz-(pz-z)*pd/(pd-d);break;}pz=z;pd=d;}q+=s*z*near;}
  vec2 w=U(q);float h=textureGrad(uH,w,du*.7,dv*.7).r;vec2 gr=vec2(textureGrad(uH,w+vec2(e,0),du*.7,dv*.7).r-textureGrad(uH,w-vec2(e,0),du*.7,dv*.7).r,textureGrad(uH,w+vec2(0,e),du*.7,dv*.7).r-textureGrad(uH,w-vec2(0,e),du*.7,dv*.7).r)/4.8;
  if(gn>0.)gr+=(vec2(vn(vec3(q*2600.,1.)),vn(vec3(q*2600.,5.)))-.5)*.22*gn;
  vec3 nn=normalize(vec3(-gr,1.));float m=0.;for(int i=1;i<=15;i++){float d=.0018*float(i)*(1.+.16*float(i));m=max(m,(textureLod(uH,U(q+st*d),lod).r-h)*.001/d);}
  md+=.5*(.32+.72*max(0.,dot(nn,uL))/max(uL.z,.05)*(1.-smoothstep(-.045,.06,m-tl)));
  ao+=.5*clamp(.97+.045*(h-textureLod(uH,w,3.2).r),.78,1.12);p=q;}}
float oc=1.-.62*(1.-smoothstep(.10,.36,length(p)))-.18*(1.-smoothstep(.2,.62,length(p)));for(int k=0;k<uN;k++){float d=length(p-uT[k].xy)/uT[k].z;oc*=1.-.50*(1.-smoothstep(.75,1.7,d));}ao*=oc;
float sp=fbm(vec3(p*330.,2.));vec3 alb=uSand*mix(1.,.62+.78*sp,(1.-smoothstep(.0012,.006,px)));alb*=1.+(.12*vn(vec3(p*3.,8.))-.06)*(1.-smoothstep(1.5,4.,dist));
diffuseColor.rgb=alb;`).replace('#include <lights_fragment_begin>', 'normal=normalize((viewMatrix*vec4(0,0,1,0)).xyz);\n#include <lights_fragment_begin>').replace('vec3 outgoingLight =', `
vec3 tint=1.+vec3(.22,0.,-.20)*max(0.,1.-md);
reflectedLight.directDiffuse*=md*tint;reflectedLight.indirectDiffuse=alb*uAmb*ao;
vec3 outgoingLight =`).replace('#include <opaque_fragment>', `
if(uVeil>0.&&inside>.5){vec2 f=flow(vW.xy);float g=gustAt(f.x,uAge,0.,3.,4.,9.);if(g>.002){float n=fbm(vec3((f.x-.17*uTime*1.)*7.,f.y*70.,uTime*.05)),n2=vn(vec3((f.x-.17*uTime)*2.4,f.y*9.,1.));g*=smoothstep(.42,.86,n*.62+n2*.5)*(1.-smoothstep(.95,1.09,max(abs(vW.x),abs(vW.y))));outgoingLight=mix(outgoingLight,uSand*(uSunC*.62+uAmb*1.1),g*uVeil);}}
if(uSel.w>0.){float d=abs(length(vW.xy-uSel.xy)-uSel.z);outgoingLight=mix(outgoingLight,vec3(1.,.72,.5),uSel.w*(1.-smoothstep(.0015,.004,d))*.85);}
float hz=1.-exp(-pow(dist*uHaze/11.,1.25));hz=max(hz,smoothstep(300.,700.,dist));outgoingLight=mix(outgoingLight,mist()*1.12,hz);
#include <opaque_fragment>`);
  };
  const ground = new THREE.Mesh(new THREE.PlaneGeometry(1600, 1600), sand); ground.position.z = LEVEL; ground.receiveShadow = true; ground.frustumCulled = false; scene.add(ground);
  // metal and stone. Patterns follow the Blender materials.
  const pu = {uGlow: {value: new Float32Array(11)}, uF: {value: shapes.fields.map(f => new THREE.Vector4(f[0], f[1], f[2], f[3]))}, uFq: {value: new Float32Array(shapes.fields.map(f => f[4]))}, uGC: {value: new V3(1, .40, .10)}};
  const solid = (o, col, extra = {}) => { const m = new THREE.MeshStandardMaterial(o); m.onBeforeCompile = s => { Object.assign(s.uniforms, extra); s.vertexShader = s.vertexShader.replace('#include <common>', '#include <common>\nvarying vec3 vO;').replace('#include <begin_vertex>', '#include <begin_vertex>\nvO=position;');
    s.fragmentShader = s.fragmentShader.replace('#include <common>', `#include <common>\nvarying vec3 vO;${extra.uGlow ? 'uniform float uGlow[11];uniform vec4 uF[10];uniform float uFq[10];uniform vec3 uGC;' : ''}${NOISE}
vec3 r4(float f,vec4 p,vec3 a,vec3 b,vec3 c,vec3 d){return f<p.y?mix(a,b,clamp((f-p.x)/(p.y-p.x),0.,1.)):f<p.z?mix(b,c,(f-p.y)/(p.z-p.y)):mix(c,d,clamp((f-p.z)/(p.w-p.z),0.,1.));}
vec3 bmp(vec3 n,float hh,float k){vec3 sx=dFdx(vViewPosition),sy=dFdy(vViewPosition);vec3 r1=cross(sy,n),r2=cross(n,sx);float det=dot(sx,r1);vec3 g=sign(det)*(dFdx(hh)*r1+dFdy(hh)*r2);return normalize(abs(det)*n-k*g);}`)
      .replace('#include <color_fragment>', '#include <color_fragment>\n' + col[0]).replace('#include <roughnessmap_fragment>', 'float roughnessFactor=roughness;' + col[1]).replace('#include <normal_fragment_maps>', col[2] || '').replace('#include <emissivemap_fragment>', col[3] || ''); }; m.customProgramCacheKey = () => col.join(); m.side = THREE.DoubleSide; return m; };
  const PAN = solid({metalness: 1, roughness: .3}, ['float f=fbm(vO*22.);diffuseColor.rgb=r4(f,vec4(.36,.46,.55,.68),vec3(.20,.115,.06),vec3(.27,.185,.115),vec3(.19,.20,.235),vec3(.30,.26,.22));', 'roughnessFactor=mix(.24,.44,smoothstep(.34,.66,f));', 'normal=bmp(normal,vn(vO*30.)+.4*vn(vO*70.),.00035);diffuseColor.rgb*=mix(1.,.05,smoothstep(-.268,-.300,vO.z));',
    `float gw=uGlow[0]*exp(-pow(length(vO.xy)/.050,4.));for(int i=0;i<10;i++){vec2 d=vO.xy-uF[i].xy;float c=cos(uF[i].z),s=sin(uF[i].z);vec2 q=vec2((-d.x*s+d.y*c)/(uF[i].w*.95),(d.x*c+d.y*s)/(uFq[i]*.95));gw+=uGlow[i+1]*exp(-1.6*pow(dot(q,q),1.2));}totalEmissiveRadiance+=uGC*gw*step(-.3,vO.z);`], pu);
  const UNDER = PAN, RIMM = solid({metalness: 1, roughness: .32, color: new THREE.Color(.62, .38, .15)}, ['', 'roughnessFactor=.24+.2*vn(vO*60.);']);
  const BOWL = solid({metalness: 1, roughness: .28}, ['float f=fbm(vO*30.);diffuseColor.rgb=r4(f,vec4(.34,.50,.60,.66),vec3(.28,.13,.05),vec3(.62,.36,.13),vec3(.75,.47,.18),vec3(.82,.54,.22));', 'roughnessFactor=mix(.22,.46,smoothstep(.34,.66,f));', 'normal=bmp(normal,vn(vO*62.),.0012);']);
  const STONE = solid({metalness: 0, roughness: .62}, ['float f=fbm(vO*34.);diffuseColor.rgb=r4(f,vec4(.34,.50,.58,.68),vec3(.055,.052,.05),vec3(.15,.14,.125),vec3(.20,.185,.165),vec3(.30,.275,.24));', 'roughnessFactor=.62;', 'normal=bmp(normal,fbm(vO*46.+3.),.0060);']);
  const geo = (pos, idx) => { const g = new THREE.BufferGeometry; g.setAttribute('position', new THREE.Float32BufferAttribute(pos, 3)); g.setIndex(idx); g.computeVertexNormals(); return g; };
  const spin = (prof, n) => { const p = [], ix = [], k = prof.length; for (let i = 0; i < n; i++) { const a = 2*Math.PI*i/n; for (const [r, z] of prof) p.push(r*Math.cos(a), r*Math.sin(a), z); } for (let i = 0; i < n; i++) for (let j = 0; j < k-1; j++) { const a = i*k+j, b = (i+1)%n*k+j; ix.push(a, b, b+1, a, b+1, a+1); } return geo(p, ix); };
  const smooth = (q, n) => { const o = [], p = [q[0], ...q, q[q.length-1]]; for (let i = 1; i < p.length-2; i++) for (let s = 0; s < n; s++) { const t = s/n, c = j => .5*(2*p[i][j]+(-p[i-1][j]+p[i+1][j])*t+(2*p[i-1][j]-5*p[i][j]+4*p[i+1][j]-p[i+2][j])*t*t+(-p[i-1][j]+3*p[i][j]-3*p[i+1][j]+p[i+2][j])*t*t*t); o.push([Math.max(1e-5, c(0)), c(1)]); } o.push(q[q.length-1]); return o; };
  const shiny = (g, m) => { const o = new THREE.Mesh(g, m); o.castShadow = o.receiveShadow = true; return o; };
  const TOP = -.17, RR = .265, HH = .11, RC = (RR*RR+HH*HH)/(2*HH), pan = new THREE.Group; {
    const nr = 130, na = 420, p = [], ix = []; for (let i = 0; i < nr; i++) for (let j = 0; j < na; j++) { const r = RR*i/(nr-1), a = 2*Math.PI*j/na, x = r*Math.cos(a), y = r*Math.sin(a); let z = TOP-(RC-Math.sqrt(RC*RC-r*r))-.004*Math.exp(-(((r-.062)/.007)**2)); const d = Math.min(1, r/.03); z += .013*(1-d*d)**2;
      for (const [fx, fy, an, P, Q] of shapes.fields) { const u = (x-fx)*Math.cos(an)+(y-fy)*Math.sin(an), v = -(x-fx)*Math.sin(an)+(y-fy)*Math.cos(an), e = Math.hypot(v/P, u/Q); if (e < 1) z -= .0042*(1-e**6)*Math.min(1, (1-e)*6); const f = Math.hypot(v/P, u/Q)/.42; if (f < 1) z -= .0045*(1-f*f)**1.5; } p.push(x, y, z); }
    for (let i = 0; i < nr-1; i++) for (let j = 0; j < na; j++) { const a = i*na+j, b = i*na+(j+1)%na; ix.push(a, a+na, b+na, a, b+na, b); }
    const zr = TOP-HH, un = []; for (let i = 0; i < 40; i++) { const t = HH*.98*i/39; un.push([i ? Math.sqrt(Math.max(RC*RC-(RC-HH+t)**2, 0)) : RR, zr-.002-t]); }
    pan.add(shiny(geo(p, ix), PAN), shiny(spin(un, 160), UNDER), shiny(spin([[RR-.004, zr+.0035], [RR+.006, zr+.0025], [RR+.0085, zr], [RR+.006, zr-.0035], [RR-.004, zr-.0045]], 256), RIMM)); scene.add(pan); }
  const blob = (r, a, b, c, dz = 0, dx = 0) => { const p = [], ix = [], n = shapes.cols, m = shapes.rows; for (let j = 0; j <= m; j++) for (let i = 0; i < n; i++) { const t = Math.PI*j/m, w = 2*Math.PI*i/n, q = r[j*n+i]/1000; p.push(q*Math.sin(t)*Math.cos(w)*a+dx, q*Math.sin(t)*Math.sin(w)*b, q*Math.cos(t)*c+dz); } for (let j = 0; j < m; j++) for (let i = 0; i < n; i++) { const A = j*n+i, B = j*n+(i+1)%n; ix.push(A, A+n, B+n, A, B+n, B); } return geo(p, ix); };
  const bowlG = (() => { const h = .62; return spin(smooth([[1e-4, 0], [.45, 0], [.72, h*.12], [.93, h*.45], [1, h*.8], [.985, h*.98], [.965, h], [.945, h*.98], [.955, h*.8], [.885, h*.47], [.68, h*.17], [.42, h*.06], [1e-4, h*.055]].map(([r, z]) => [r*.093, z*.093]), 6), 120); })();
  const G = {bowl: [[bowlG, BOWL]], rock: [[blob(shapes.rock, .102, .092, .075, .018), STONE]], pebble: [[blob(shapes.pebble, .0367, .0324, .026, .006), STONE]], cairn: [[blob(shapes.stack[0], .062, .0533, .0262, .016), STONE], [blob(shapes.stack[1], .0422, .0363, .0183, .054), STONE], [blob(shapes.stack[2], .0273, .0235, .0135, .082), STONE]]};
  const items = new Map;
  function placeThings() {
    const keep = new Set; S.things.slice(0, MAXN).forEach((t, i) => { const k = KINDS[t.k], a = k.a*t.s; keep.add(t.id); let o = items.get(t.id); if (!o || o.userData.k !== t.k) { if (o) scene.remove(o); o = new THREE.Group; o.userData.k = t.k; for (const [g, m] of G[t.k]) o.add(shiny(g, m)); o.rotation.z = (t.id*2.4)%6.28; scene.add(o); items.set(t.id, o); }
      o.scale.setScalar(t.s); o.position.set(t.x, t.y, LEVEL-(t.k === 'bowl' ? .003 : 0)); uT.value[i].set(t.x, t.y, a, 0); uK.value[i].set(k.rings, k.echo); }); uN.value = Math.min(MAXN, S.things.length);
    for (const [id, o] of items) if (!keep.has(id)) { scene.remove(o); items.delete(id); } R.shadowMap.needsUpdate = true;
  }
  // dust in the light
  const ND = 110, dp = new Float32Array(ND*4); for (let i = 0; i < ND*4; i++) dp[i] = (Math.sin(i*127.1+3.7)*43758.5453)%1; const dg = new THREE.BufferGeometry; dg.setAttribute('position', new THREE.Float32BufferAttribute(new Float32Array(ND*3), 3)); dg.setAttribute('sd', new THREE.BufferAttribute(dp, 4)); const du = {uTime: su.uTime, uCol: {value: new V3}, uPx: {value: 1}};
  const dust = new THREE.Points(dg, new THREE.ShaderMaterial({transparent: true, depthWrite: false, blending: THREE.AdditiveBlending, uniforms: du, vertexShader: `attribute vec4 sd;uniform float uTime,uPx;varying float vA;void main(){vec4 s=abs(sd);vec3 b=vec3(1.7,1.7,.62);vec3 p=mod(s.xyz*b+vec3(.002+.011*s.w,.001,-.0010)*uTime,b);vec3 e=min(p,b-p)/b;vA=clamp(min(e.x,min(e.y,e.z))*10.,0.,1.)*(.3+.7*clamp(sin(uTime*.5+s.w*40.)*sin(uTime*.31+s.x*50.)*1.6,0.,1.));p+=vec3(-.85,-1.1,-.32)+.018*vec3(sin(uTime*.11+s.x*9.),sin(uTime*.09+s.y*9.),.6*sin(uTime*.13+s.z*9.));vec4 v=viewMatrix*vec4(p,1.);gl_Position=projectionMatrix*v;float z=max(-v.z,.1);gl_PointSize=clamp((.0035*(.5+s.w)+.0032*abs(z-1.3))/z*uPx,2.,60.);vA*=pow(3./gl_PointSize,1.1);}`, fragmentShader: 'uniform vec3 uCol;varying float vA;void main(){vec2 d=gl_PointCoord*2.-1.;float r=dot(d,d);if(r>1.)discard;gl_FragColor=vec4(uCol*vA*exp(-r*2.6),1.);}'})); dust.frustumCulled = false; scene.add(dust);
  // light that metal and stone reflect: soft sky above, lit sand below
  const pm = new THREE.PMREMGenerator(R), es = new THREE.Scene, eu = {uA: {value: new V3}, uB: {value: new V3}, uC: {value: new V3}, uG: {value: new V3}, uL: su.uL, uW: {value: new V3}}; es.add(new THREE.Mesh(new THREE.SphereGeometry(5, 32, 24), new THREE.ShaderMaterial({side: THREE.BackSide, uniforms: eu, vertexShader: 'varying vec3 vD;void main(){vD=position;gl_Position=projectionMatrix*modelViewMatrix*vec4(position,1.);}', fragmentShader: 'varying vec3 vD;uniform vec3 uA,uB,uC,uG;void main(){float z=normalize(vD).z;vec3 c=z<.5?mix(uA,uB,clamp(z*2.,0.,1.)):mix(uB,uC,z*2.-1.);gl_FragColor=vec4(mix(uG,c,smoothstep(-.03,.02,z)),1.);}'})));
  let env = null, envKey = '', shown = '';
  const look = {uI: {value: null}, uLut: {value: lut}, uB: {value: 1}, uSd: {value: 0}}, post = pass(`precision highp float;precision highp sampler3D;in vec2 vUv;out vec4 o;uniform sampler2D uI;uniform sampler3D uLut;uniform float uB,uSd;float h(vec2 p){return fract(sin(dot(p,vec2(12.9898,78.233)))*43758.5453);}
void main(){vec3 c=max(texture(uI,vUv).rgb*uB,0.);c=clamp(log2(1.+64.*c)/log2(1025.),0.,1.);c=texture(uLut,(c.bgr*47.+.5)/48.).rgb;o=vec4(c+(h(gl_FragCoord.xy)-.5)/255.,1.);}`, look);
  let rt = null, W = 0, H = 0, Q = 1;
  function resize(w, h, q = Q) { Q = q; W = Math.max(2, Math.round(w*q)); H = Math.max(2, Math.round(h*q)); R.setSize(W, H, false); rt?.dispose(); rt = new THREE.WebGLRenderTarget(W, H, {type: THREE.HalfFloatType, samples: 4, minFilter: THREE.LinearFilter, magFilter: THREE.LinearFilter}); look.uI.value = rt.texture; cam.aspect = W/H; view(); }
  function view() { const c = S.cam, el = c.el*Math.PI/180, az = c.az*Math.PI/180, tx = c.tx, ty = c.ty, tz = c.tz; cam.position.set(tx+c.dist*Math.cos(el)*Math.sin(az), ty-c.dist*Math.cos(el)*Math.cos(az), Math.max(LEVEL+.05, tz+c.dist*Math.sin(el))); cam.lookAt(tx, ty, tz); const hf = 2*Math.atan(18/c.lens), a = Math.max(cam.aspect, .86); cam.fov = 2*Math.atan(Math.tan(hf/2)/a)*180/Math.PI; cam.updateProjectionMatrix(); cam.updateMatrixWorld(); du.uPx.value = H/2/Math.tan(cam.fov*Math.PI/360); }
  const rot = (d, az, up) => { const a = az*Math.PI/180, l = Math.hypot(d[0], d[1]), e = Math.min(1.45, Math.max(.12, Math.atan2(-d[2], l)+up*Math.PI/180)), t = Math.atan2(d[1], d[0])+a; return [Math.cos(t)*Math.cos(e), Math.sin(t)*Math.cos(e), -Math.sin(e)]; };
  function setLight(breath) {
    const L = light(S.time), d = rot(L.d, S.sunAz, S.sunUp), b = S.bright*breath; su.uL.value.set(-d[0], -d[1], -d[2]); const E = L.sun.map(v => v*5.2*S.sun*b); sun.color.setRGB(...E.map(v => v/5.2)); sun.position.set(-d[0]*4, -d[1]*4, -d[2]*4+LEVEL+.1); sun.target.position.set(0, 0, LEVEL+.1);
    const A = [.42, .38, .36].map((v, i) => v*.42*L.s[i]*S.bright); su.uAmb.value.set(A[0]*.95, A[1]*.95, A[2]); su.uSunC.value.set(...E.map(v => v/Math.PI*-d[2]));
    for (const [k, v] of [['uHi', L.hi], ['uLo', L.lo], ['uDk', L.dk]]) sky[k].value.set(...v.map(x => x*S.bright)); sky.uMist.value = S.mist;
    du.uCol.value.set(...mul(E, [.62, .42, .24]).map(v => v*.20*S.dust*(1+.6*Math.max(0, S.time-2))));
    const key = [d, S.time, S.sunAz, S.sunUp].map(String).join(); if (key !== shown) { shown = key; R.shadowMap.needsUpdate = true; }
    const ek = [S.time.toFixed(2), S.bright.toFixed(2), S.sun.toFixed(2), S.sunUp, S.sand].join(); if (ek !== envKey) { envKey = ek; const s = .42*S.bright, m = c => c.map((v, i) => v*s*L.s[i]); eu.uA.value.set(...m([.30, .25, .22])); eu.uB.value.set(...m([.42, .38, .36])); eu.uC.value.set(...m([.30, .36, .46])); const c = su.uSand.value; eu.uG.value.set(...[c.x, c.y, c.z].map((v, i) => v*(E[i]/breath/Math.PI*-d[2]*.9+A[i]))); const old = env; env = pm.fromScene(es, 0, .1, 20); scene.environment = env.texture; old?.dispose(); }
  }
  const TONES = [[.66, .50, .35], [.74, .70, .62], [.62, .36, .22], [.10, .095, .10]];
  function draw(T, st) {      // st: ripple profile, glow, gust age, front, breath, selection
    prof.set(st.prof); pt.needsUpdate = true; const c = TONES[S.sand] || TONES[0]; su.uSand.value.set(...c); setLight(st.breath);
    hu.uDeep.value = S.deep/1000; hu.uPitch.value = S.pitch/1000; hu.uEcho.value = S.echo; hu.uFront.value = st.front; hu.uSoftAge.value = st.gust; hu.uSoft.value = .45*Math.min(1.8, S.wind); su.uAge.value = st.gust; su.uVeil.value = Math.min(.8, .26*S.wind*S.veil); su.uTime.value = T; su.uHaze.value = .35+.65*S.mist; pu.uGlow.value.set(st.glow); const n = 1-.55*Math.min(1, Math.max(0, S.time-2)); pu.uGC.value.set(1*n, .40*n, .10*n); su.uSel.value.set(...(st.sel || [0, 0, 0, 0]));
    R.setRenderTarget(hrt); R.render(hs, flat); R.setRenderTarget(rt); R.render(scene, cam); R.setRenderTarget(null); R.render(post, flat);
  }
  // what is under a finger
  const ray = new THREE.Raycaster, sphere = (c, r) => { const o = ray.ray.origin.clone().sub(c), b = o.dot(ray.ray.direction), q = b*b-(o.lengthSq()-r*r); return q < 0 ? null : -b-Math.sqrt(q); };
  function aim(x, y) { ray.setFromCamera(new THREE.Vector2(x*2-1, 1-y*2), cam); }
  function sandAt(x, y) { aim(x, y); const o = ray.ray.origin, d = ray.ray.direction; if (d.z > -.004) return null; const t = (LEVEL-o.z)/d.z; return [o.x+d.x*t, o.y+d.y*t]; }
  function hit(x, y, slack = 1.25) { aim(x, y); let best = null, bt = 1e9; const p = new V3, t = sphere(new V3(0, 0, TOP-RC), RC); if (t > 0) { ray.ray.at(t, p); if (Math.hypot(p.x, p.y) < RR) { let n = 0, e = Math.hypot(p.x, p.y)/.055; shapes.fields.forEach(([fx, fy, a, P, Q], i) => { const u = (p.x-fx)*Math.cos(a)+(p.y-fy)*Math.sin(a), v = -(p.x-fx)*Math.sin(a)+(p.y-fy)*Math.cos(a), q = Math.hypot(v/P, u/Q); if (q < e) { e = q; n = i+1; } }); best = {pan: true, note: n}; bt = t; } }
    for (const q of S.things) { const a = KINDS[q.k].a*q.s, f = Math.max(a*slack, .055*S.cam.dist/1.5), s = sphere(new V3(q.x, q.y, LEVEL+a*(q.k === 'cairn' ? .8 : .4)), f); if (s !== null && s > 0 && s < bt) { best = {thing: q}; bt = s; } } return best; }
  placeThings(); onProgress(1);
  return {resize, view, draw, placeThings, hit, sandAt, hz: shapes.hz, size: () => [W, H, Q], canvas, renderer: R};
}
