// Sound engine. The same graph is used for listening and for saving, so they match.
const SR=48000, BREATH=10, ROOT=999/8;
const FX={ // id: [label, min, max]
  warm:['Warmth',0,100], body:['Body',-100,100], bright:['Brightness',-100,100], space:['Space',0,100],
  echo:['Echo',0,100], width:['Width',0,100], breath:['Breath',0,100]};
const fx0=()=>({warm:0,body:0,bright:0,space:0,echo:0,width:0,breath:0});
function rng(a){return()=>{a|=0;a=a+0x6D2B79F5|0;let t=Math.imul(a^a>>>15,1|a);t=t+Math.imul(t^t>>>7,61|t)^t;return((t^t>>>14)>>>0)/4294967296}}
const N=(ctx,type,props={},...to)=>{const n=ctx['create'+type]();for(const k in props){const v=props[k];n[k] instanceof AudioParam?n[k].value=v:n[k]=v}to.forEach(t=>n.connect(t));return n};
function noise(ctx,sec,seed){const b=ctx.createBuffer(2,Math.round(sec*SR),SR),r=rng(seed);for(let c=0;c<2;c++){const d=b.getChannelData(c);for(let i=0;i<d.length;i++)d[i]=r()*2-1}return b}
// sine that is at the right point of its cycle when playback starts part-way in
function lfo(ctx,hz,at,t0,phase=0){const p=2*Math.PI*hz*at+phase,w=ctx.createPeriodicWave(new Float32Array([0,Math.sin(p)]),new Float32Array([0,Math.cos(p)]),{disableNormalization:true});const o=ctx.createOscillator();o.setPeriodicWave(w);o.frequency.value=hz;o.start(t0);return o}

let roomBuf=null;
async function room(){
  if(roomBuf)return roomBuf;
  const T=4.8,ctx=new OfflineAudioContext(2,T*SR,SR),src=N(ctx,'BufferSource',{buffer:noise(ctx,T,7)});
  for(const [f,q,rt,g] of [[190,.7,4.6,.8],[700,.6,3.9,1],[2500,.7,2.3,.7],[6300,.9,1.1,.35]]){
    const e=N(ctx,'Gain',{},ctx.destination),bp=N(ctx,'BiquadFilter',{type:'bandpass',frequency:f,Q:q},e);
    const c=new Float32Array(400);for(let i=0;i<400;i++){const t=i/399*T;c[i]=g*Math.exp(-6.91*t/rt)*(1-Math.exp(-t/.035))*(1-(i/399)**8)}
    e.gain.setValueCurveAtTime(c,0,T);src.connect(bp);
  }
  src.start();const b=await ctx.startRendering();
  for(let c=0;c<2;c++){const d=b.getChannelData(c);let s=0;for(const x of d)s+=x*x;s=1/Math.sqrt(s);for(let i=0;i<d.length;i++)d[i]*=s}
  return roomBuf=b;
}

// ---- built-in layers, made in the page in the same key as the handpan (B = 999 Hz)
const LAYERS={drone:'Deep drone',bowl:'Singing bowl',rain:'Soft rain',ocean:'Ocean breath'};
async function makeLayer(kind,dur){
  const ctx=new OfflineAudioContext(2,Math.round(dur*SR),SR),out=N(ctx,'Gain',{},ctx.destination);
  const osc=(f,g,pan,stop)=>{const p=N(ctx,'StereoPanner',{pan},out),e=N(ctx,'Gain',{gain:g},p),o=N(ctx,'Oscillator',{frequency:f},e);o.start(0);return e.gain};
  if(kind==='bowl'){
    for(const [m,a,d,b] of [[1,1,30,.13],[3,.42,20,.21],[16/3,.10,11,.35],[8,.085,16,.17]])for(const s of [-1,1]){
      const g=osc(ROOT*m+s*b/2,0,s*.6),A=.13*a;g.setValueAtTime(0,0);g.linearRampToValueAtTime(A,.03);g.setTargetAtTime(0,.03,d/6.91)}
    out.gain.setValueAtTime(1,dur-1.5);out.gain.linearRampToValueAtTime(0,dur);
  }else if(kind==='drone'){
    let k=0;for(const [m,a] of [[.5,.022],[1,.034],[1.5,.014],[2,.009],[3,.005]])for(const s of [-1,1]){
      const g=osc(ROOT*m+s*.06*m,a,s*.7);const l=N(ctx,'Gain',{gain:a*.45},g);lfo(ctx,.031+.011*(k%4),0,0,k*1.7).connect(l);k++}
  }else{
    const src=N(ctx,'BufferSource',{buffer:noise(ctx,23,kind==='rain'?11:12),loop:true});
    if(kind==='rain'){
      for(const [f,q,g] of [[900,.4,.036],[3800,.5,.026]])src.connect(N(ctx,'BiquadFilter',{type:'bandpass',frequency:f,Q:q},N(ctx,'Gain',{gain:g},out)));
      const r=rng(5),drop=ctx.createBuffer(1,2400,SR),d=drop.getChannelData(0);for(let i=0;i<2400;i++)d[i]=Math.sin(i*(.16+i*6e-6))*Math.exp(-i/330);
      for(let t=.2;t<dur-.1;t+=-Math.log(1-r()*.999)*.16){const s=N(ctx,'BufferSource',{buffer:drop,playbackRate:.5+r()*1.4},N(ctx,'Gain',{gain:.004+.016*r()**3},N(ctx,'StereoPanner',{pan:r()*1.8-.9},out)));s.start(t)}
    }else{
      const g=N(ctx,'Gain',{gain:.09},out),lp=N(ctx,'BiquadFilter',{type:'lowpass',frequency:700,Q:.3},g);src.connect(lp);
      // rises and falls once per 10 second breath
      const l=lfo(ctx,1/BREATH,0,0,-Math.PI/2);l.connect(N(ctx,'Gain',{gain:.076},g.gain));l.connect(N(ctx,'Gain',{gain:450},lp.frequency));
    }
    src.start();
  }
  return ctx.startRendering();
}

// ---- mix graph
const R=t=>Math.round(t*SR)/SR;
const warmCurve=v=>{if(!v)return null;const k=.5+v/100*3.5,b=.25*v/100,n=4097,c=new Float32Array(n),z=Math.tanh(b),s=1/(k*(1-z*z));for(let i=0;i<n;i++){const x=i/(n-1)*2-1;c[i]=(Math.tanh(k*x+b)-z)*s}return c};
const env=(c,t,i,o)=>{let g=1;if(i&&t<i)g=Math.sin(Math.max(0,t/i)*Math.PI/2);if(o&&t>c.len-o)g*=Math.sin(Math.max(0,(c.len-t)/o)*Math.PI/2);return g};
function edges(track,c){ // tiny fades stop clicks, except where two clips continue each other exactly
  const near=(a,b)=>Math.abs(a-b)<1e-4;
  const l=track.clips.some(o=>o!==c&&o.src===c.src&&near(o.start+o.len,c.start)&&near(o.off+o.len,c.off)&&!o.fout&&near(o.gain,c.gain));
  const r=track.clips.some(o=>o!==c&&o.src===c.src&&near(c.start+c.len,o.start)&&near(c.off+c.len,o.off)&&!o.fin&&near(o.gain,c.gain));
  return [c.fin||(l?0:.005),c.fout||(r?0:.005)];
}
const projectEnd=p=>Math.max(0,...p.tracks.flatMap(t=>t.clips.map(c=>c.start+c.len)));
const usesTail=p=>p.tracks.some(t=>t.fx.space||t.fx.echo);
function buildMix(ctx,p,bufs,ir,from,t0,bypass=false){
  const master=N(ctx,'Gain'),chains=new Map();
  const rev=N(ctx,'Convolver',{normalize:false},master);rev.buffer=ir;
  const eIn=N(ctx,'Gain'),merge=N(ctx,'ChannelMerger',{},master),dl=ctx.createDelay(2),dr=ctx.createDelay(2),lp=N(ctx,'BiquadFilter',{type:'lowpass',frequency:2400,Q:-3},dl);
  dl.delayTime.value=dr.delayTime.value=.625;eIn.channelCount=1;eIn.channelCountMode='explicit';
  eIn.connect(lp);dl.connect(merge,0,0);dl.connect(dr);dr.connect(merge,0,1);dr.connect(N(ctx,'Gain',{gain:.38},lp));
  const sources=[];
  for(const t of p.tracks){
    const c={};
    c.sR=N(ctx,'Gain',{gain:0},rev);c.sE=N(ctx,'Gain',{gain:0},eIn);
    c.pan=N(ctx,'StereoPanner',{},master,c.sR,c.sE);c.vol=N(ctx,'Gain',{},c.pan);
    c.br=N(ctx,'Gain',{},c.vol);
    const osc=lfo(ctx,1/BREATH,from,t0,-Math.PI/2);c.brD=N(ctx,'Gain',{gain:0},c.br.gain);osc.connect(c.brD);
    c.wet=N(ctx,'Gain',{gain:0},c.br);const wm=N(ctx,'ChannelMerger',{},c.wet);
    c.hi=N(ctx,'BiquadFilter',{type:'highshelf',frequency:3500},c.br);c.brH=N(ctx,'Gain',{gain:0},c.hi.gain);osc.connect(c.brH);
    const sp=N(ctx,'ChannelSplitter');c.hi.connect(sp);
    [[.013,.23,0],[.019,.31,2]].forEach(([d,hz,ph],i)=>{const n=ctx.createDelay(.1);n.delayTime.value=d;sp.connect(n,1-i);n.connect(wm,0,i);lfo(ctx,hz,from,t0,ph).connect(N(ctx,'Gain',{gain:.0022},n.delayTime))});
    c.lo=N(ctx,'BiquadFilter',{type:'lowshelf',frequency:220},c.hi);
    c.hp=N(ctx,'BiquadFilter',{type:'highpass',frequency:0},c.lo);
    c.ws=N(ctx,'WaveShaper',{},c.hp);
    c.in=N(ctx,'Gain',{channelCount:2,channelCountMode:'explicit'},c.ws);
    chains.set(t.id,c);
    for(const k of t.clips){
      const b=bufs.get(k.src),end=k.start+k.len;if(!b||end<=from+.001)continue;
      const skip=Math.max(0,from-k.start),when=t0+Math.max(0,k.start-from),[fi,fo]=edges(t,k),g=N(ctx,'Gain',{gain:0},c.in),s=N(ctx,'BufferSource',{buffer:b},g);
      const seg=(a,z)=>{a=Math.max(a,skip);if(z-a<.0005)return;const n=Math.max(8,Math.min(400,Math.ceil((z-a)*60))),cv=new Float32Array(n);for(let i=0;i<n;i++)cv[i]=k.gain*env(k,a+(z-a)*i/(n-1),fi,fo);g.gain.setValueCurveAtTime(cv,R(t0+k.start-from+a),z-a-.001)};
      g.gain.value=k.gain*env(k,skip,fi,fo);g.gain.setValueAtTime(g.gain.value,0);
      if(skip<fi){seg(0,fi);g.gain.setValueAtTime(k.gain,R(t0+k.start-from+fi))}
      if(fo)seg(k.len-fo,k.len);
      s.start(R(when),R(k.off+skip),R(k.len-skip));sources.push(s);
    }
  }
  const mix={master,chains,sources,update(p,bypass,now=0){
    const solo=p.tracks.some(t=>t.solo),set=(a,v)=>now?a.setTargetAtTime(v,now,.025):a.value=v;
    set(master.gain,p.master/100);
    for(const t of p.tracks){const c=chains.get(t.id);if(!c)continue;const f=bypass?fx0():t.fx;
      if(c.w!==f.warm){c.ws.curve=warmCurve(f.warm);c.w=f.warm;c.hp.frequency.value=f.warm?12:0}
      set(c.lo.gain,f.body*.09);set(c.hi.gain,f.bright*.09);
      set(c.wet.gain,f.width/100*.6);set(c.sR.gain,(f.space/100)**1.3*.6);set(c.sE.gain,f.echo/100*.6);
      const d=f.breath/100*.3;set(c.br.gain,1-d);set(c.brD.gain,d);set(c.brH.gain,f.breath/100*4);
      set(c.vol.gain,t.mute||(solo&&!t.solo)?0:t.vol/100);set(c.pan.pan,t.pan/100);
    }}};
  mix.update(p,bypass);return mix;
}
async function renderMix(p,bufs,onProgress){
  const ir=await room(),dur=projectEnd(p)+(usesTail(p)?5:0),ctx=new OfflineAudioContext(2,Math.ceil(dur*SR),SR);
  buildMix(ctx,p,bufs,ir,0,0).master.connect(ctx.destination);
  const iv=setInterval(()=>onProgress&&onProgress(ctx.currentTime/dur),200);
  try{return await ctx.startRendering()}finally{clearInterval(iv)}
}
function levelFor(L,R,raise){let m=0;for(const d of [L,R])for(let i=0;i<d.length;i++){const a=Math.abs(d[i]);if(a>m)m=a}const g=m>.891||(raise&&m>1e-4)?.891/m:1;if(g!==1)for(const d of [L,R])for(let i=0;i<d.length;i++)d[i]*=g;return{peak:m,gain:g}}
