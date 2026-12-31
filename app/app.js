{
const $=id=>document.getElementById(id),uid=()=>Math.random().toString(36).slice(2,9),clamp=(v,a,b)=>Math.min(b,Math.max(a,v));
const RULER=30,ROW=92,MAXMIN=30,COL=['#a64e2d','#4a6791','#76517f','#8a6420','#3f7272','#9b4560'];
const fmt=s=>{s=Math.max(0,s);return Math.floor(s/60)+':'+String(Math.floor(s%60)).padStart(2,'0')};
let P={v:1,name:'My handpan mix',master:100,srcs:{},tracks:[]},sel={t:null,c:null},pps=4,snap=true,bypass=false;
const bufs=new Map(),peaks=new Map(),state=new Map(); // src id -> audio, waveform, 'loading' | 'missing'
let hist=[],hi=-1,pos=0,live=null,ac=null,starting=0;

// ---- saving work in this browser
const idb=()=>new Promise((ok,no)=>{const r=indexedDB.open('handpan-studio',1);r.onupgradeneeded=()=>r.result.createObjectStore('audio');r.onsuccess=()=>ok(r.result);r.onerror=()=>no(r.error)});
const store=async(mode,fn)=>{const db=await idb();try{return await new Promise((ok,no)=>{const t=db.transaction('audio',mode),q=fn(t.objectStore('audio'));t.oncomplete=()=>ok(q.result);t.onerror=t.onabort=()=>no(t.error)})}finally{db.close()}};
const persist=()=>{try{localStorage.setItem('handpan-studio',JSON.stringify(P))}catch{}};
let sayT;function say(t,ms=5000){$('say').textContent=t;clearTimeout(sayT);if(ms)sayT=setTimeout(()=>$('say').textContent='',ms)}

// ---- undo
function commit(){const j=JSON.stringify(P);if(j===hist[hi])return;hist=hist.slice(0,hi+1);hist.push(j);if(hist.length>100)hist.shift();hi=hist.length-1;persist();buttons()}
function step(d){if(!hist[hi+d])return;hi+=d;P=JSON.parse(hist[hi]);persist();ensure();draw();replay()}
const T=()=>P.tracks.find(t=>t.id===sel.t)||P.tracks[0],findClip=id=>{for(const t of P.tracks){const c=t.clips.find(c=>c.id===id);if(c)return[t,c]}return[]};

// ---- loading audio
function wave(b){const n=Math.ceil(b.length/480),o=new Float32Array(n),L=b.getChannelData(0),Q=b.getChannelData(b.numberOfChannels-1);for(let i=0;i<n;i++){let m=0;for(let j=i*480,e=Math.min(b.length,j+480);j<e;j+=2){const a=Math.max(Math.abs(L[j]),Math.abs(Q[j]));if(a>m)m=a}o[i]=m}let top=.01;for(const x of o)if(x>top)top=x;o.top=top;return o}
const decode=ab=>new OfflineAudioContext(2,1,SR).decodeAudioData(ab);
const loads=new Map();
function load(id){
  if(bufs.has(id))return Promise.resolve();if(loads.has(id))return loads.get(id);
  const s=P.srcs[id];state.set(id,'loading');
  const p=(async()=>{let b;
    if(s.kind==='gen')b=await makeLayer(s.gen,s.dur);
    else if(s.kind==='file'){const r=await fetch(s.file);if(!r.ok)throw Error('missing');b=await decode(await r.arrayBuffer())}
    else{const blob=await store('readonly',o=>o.get(id));if(!blob)throw Error('missing');b=await decode(await blob.arrayBuffer())}
    bufs.set(id,b);peaks.set(id,wave(b));state.delete(id);s.dur=b.duration})()
    .catch(e=>{state.set(id,'missing');loads.delete(id);throw e});
  loads.set(id,p);return p}
function ensure(){for(const id of new Set(P.tracks.flatMap(t=>t.clips.map(c=>c.src))))if(!bufs.has(id))load(id).then(()=>{draw();replay()},()=>{draw();say('"'+P.srcs[id].name+'" could not be loaded in this browser. Open the file again.',9000)})}
function addTrack(srcId,name,vol=100,start=0){const t={id:uid(),name,vol,pan:0,mute:false,solo:false,fx:fx0(),clips:[{id:uid(),src:srcId,off:0,len:P.srcs[srcId].dur,start,gain:1,fin:0,fout:0}]};P.tracks.push(t);sel={t:t.id,c:t.clips[0].id};return t}
async function addFile(s){const id='f:'+s.file;P.srcs[id]??={name:s.name,kind:'file',file:s.file};say('Loading '+s.name,0);
  try{await load(id);const first=!P.tracks.length;addTrack(id,s.name);commit();if(first)fit();else draw();replay();say('')}catch{say(s.name+' could not be loaded. Check your connection and try again.',9000)}}
const lengthOf=f=>new Promise(ok=>{const a=new Audio(),u=URL.createObjectURL(f),end=v=>{URL.revokeObjectURL(u);ok(v)};a.onloadedmetadata=()=>end(a.duration);a.onerror=()=>end(0);a.src=u;setTimeout(()=>ok(0),4000)});
async function openFiles(files){for(const f of files){
  if(await lengthOf(f)>MAXMIN*60||f.size>4e8){say(f.name+' is longer than '+MAXMIN+' minutes, which is too big for this page. Open a shorter piece, then copy the settings for the full track.',12000);continue}
  say('Opening '+f.name,0);const id='u:'+uid(),name=f.name.replace(/\.[^.]+$/,'');let b;
  try{b=await decode(await f.arrayBuffer())}catch{say(f.name+' is not a sound file this browser can read. Try an MP3 or WAV.',9000);continue}
  if(b.duration>MAXMIN*60){say(f.name+' is longer than '+MAXMIN+' minutes.',9000);continue}
  bufs.set(id,b);peaks.set(id,wave(b));P.srcs[id]={name,kind:'idb',dur:b.duration};
  let kept=true;try{await store('readwrite',o=>o.put(f,id))}catch{kept=false}
  const first=!P.tracks.length;addTrack(id,name);commit();if(first)fit();else draw();replay();say(kept?'':'Opened, but this browser could not keep a copy. You will need to open it again next time.',9000)}}
async function addLayer(kind){const len=kind==='bowl'?34:clamp(Math.ceil(projectEnd(P))||120,20,MAXMIN*60),id='g:'+kind+':'+len;P.srcs[id]??={name:LAYERS[kind],kind:'gen',gen:kind,dur:len};
  say('Making '+LAYERS[kind].toLowerCase(),0);try{await load(id);const t=addTrack(id,LAYERS[kind],100,kind==='bowl'?pos:0);if(kind!=='bowl')t.clips[0].fin=t.clips[0].fout=Math.min(8,len/4);commit();draw();replay();say('')}catch{say('That layer could not be made. Try again.')}}

// ---- playing
async function play(from=pos){
  const k=++starting;stop(false);if(!P.tracks.length)return;
  if(from>=projectEnd(P)-.05)from=0;pos=from;
  ac??=new AudioContext({sampleRate:SR,latencyHint:'playback'});if(ac.state!=='running')await ac.resume();
  const ir=await room();if(k!==starting)return;
  const t0=R(ac.currentTime+.06),mix=buildMix(ac,P,bufs,ir,from,t0,bypass),out=N(ac,'Gain',{},ac.destination),an=N(ac,'Analyser',{fftSize:2048},out);
  mix.master.connect(an);live={mix,out,an,t0,from,buf:new Float32Array(2048)};buttons();requestAnimationFrame(tick)}
function stop(bump=true){if(bump)starting++;if(!live)return;pos=now();const l=live;live=null;l.out.gain.setTargetAtTime(0,ac.currentTime,.012);setTimeout(()=>{l.mix.sources.forEach(s=>{try{s.stop()}catch{}});l.out.disconnect()},90);$('meter').firstChild.style.transform='scaleX(0)';buttons();place()}
const now=()=>live?clamp(live.from+ac.currentTime-live.t0,live.from,projectEnd(P)+5):pos;
const replay=()=>{if(live)play(now())};
const seek=t=>{t=Math.max(0,t);if(live)play(t);else{pos=t;place()}};
const tweak=()=>{if(live)live.mix.update(P,bypass,ac.currentTime)};
let hot=0;function tick(ts){if(!live)return;const p=now();if(p>=projectEnd(P)+(usesTail(P)?4.9:.05)){stop();pos=0;place();return}
  live.an.getFloatTimeDomainData(live.buf);let m=0;for(const x of live.buf)m=Math.max(m,Math.abs(x));$('meter').firstChild.style.transform='scaleX('+Math.min(1,m)+')';
  if(m>1)hot=ts;const w=hot&&ts-hot<1500?'Too loud':'';if($('loud').textContent!==w)$('loud').textContent=w;
  place();const S=$('scroll'),x=p*pps;if(!drag&&(x>S.scrollLeft+S.clientWidth*.92))S.scrollLeft=x-S.clientWidth*.1;
  requestAnimationFrame(tick)}
function place(){const p=Math.min(now(),Math.max(projectEnd(P),pos));$('head').style.transform=`translateX(${p*pps}px)`;const h=fmt(p);if($('time').dataset.v!==h+projectEnd(P)){$('time').dataset.v=h+projectEnd(P);$('time').innerHTML=h+' <small>of '+fmt(projectEnd(P))+'</small>'}}

// ---- timeline
const viewW=()=>$('scroll').clientWidth;
function fit(){pps=Math.max(.2,(viewW()-24)/Math.max(10,projectEnd(P)));$('scroll').scrollLeft=0;draw()}
function zoom(k){const S=$('scroll'),a=now()*pps-S.scrollLeft,vis=a>=0&&a<=viewW(),x=vis?a:viewW()/2,t=(S.scrollLeft+x)/pps;pps=clamp(pps*k,.2,240);draw();S.scrollLeft=t*pps-x;paint()}
let drag=null;
function draw(){
  if(!P.tracks.some(t=>t.id===sel.t))sel.t=P.tracks[0]?.id??null;if(sel.c&&!findClip(sel.c)[1])sel.c=null;
  const h=RULER+Math.max(2,P.tracks.length)*ROW;$('inner').style.cssText=`height:${h}px;width:${Math.max(viewW(),(projectEnd(P)+Math.max(15,viewW()/pps*.25*(projectEnd(P)*pps>viewW())))*pps)}px`;
  if(projectEnd(P)*pps<=viewW())$('inner').style.width='100%';
  const H=$('heads'),keep=document.activeElement?.dataset?.k;H.innerHTML='<div></div>'+P.tracks.map((t,i)=>`<div class="head${t.id===sel.t?' on':''}" data-t="${t.id}"><input id="n-${t.id}" data-k="n${t.id}" aria-label="Track name" maxlength="40"><div><button data-a="mute" data-k="m${t.id}" aria-pressed="${t.mute}">Mute</button><button data-a="solo" data-k="s${t.id}" aria-pressed="${t.solo}">Solo</button></div></div>`).join('');
  P.tracks.forEach(t=>$('n-'+t.id).value=t.name);
  const hit=$('hit');hit.innerHTML=P.tracks.map((t,i)=>t.clips.map(c=>`<div class="clip${c.id===sel.c?' on':''}" tabindex="0" role="button" data-c="${c.id}" data-k="c${c.id}" style="left:${c.start*pps}px;width:${Math.max(6,c.len*pps)}px;top:${RULER+i*ROW+6}px"><span></span><b data-e="l"></b><b data-e="r"></b></div>`).join('')).join('');
  hit.querySelectorAll('.clip').forEach(e=>{const[,c]=findClip(e.dataset.c),st=state.get(c.src),n=P.srcs[c.src].name;e.firstChild.textContent=n+(st==='loading'?', loading':st==='missing'?', open the file again':'');e.setAttribute('aria-label',`${n}, from ${fmt(c.start)} to ${fmt(c.start+c.len)}`)});
  if(keep)document.querySelector(`[data-k="${keep}"]`)?.focus({preventScroll:true});
  paint();panel();buttons();place()}
function paint(){
  const cv=$('cv'),w=viewW(),h=$('inner').clientHeight,d=Math.min(2,devicePixelRatio||1),S=$('scroll').scrollLeft,g=cv.getContext('2d');
  if(cv.width!==Math.round(w*d)||cv.height!==Math.round(h*d)){cv.width=Math.round(w*d);cv.height=Math.round(h*d);cv.style.width=w+'px';cv.style.height=h+'px'}
  g.setTransform(d,0,0,d,0,0);g.clearRect(0,0,w,h);g.font='13px Gabarito,sans-serif';
  const st=[10,30,60,120,300,600,1200].find(s=>s*pps>=62)||1800,fine=pps*10>=7?10:st;
  for(let t=Math.floor(S/pps/fine)*fine;t*pps<S+w;t+=fine){const x=Math.round(t*pps-S)+.5,big=t%st===0;g.strokeStyle=big?'#5f4d69':'#382a42';g.beginPath();g.moveTo(x,big?6:22);g.lineTo(x,h);g.stroke();if(big){g.fillStyle='#d9cbdc';g.fillText(fmt(t),x+5,18)}}
  P.tracks.forEach((t,i)=>{const y=RULER+i*ROW+6,solo=P.tracks.some(t=>t.solo),off=t.mute||solo&&!t.solo;g.strokeStyle='#4d3d57';g.beginPath();g.moveTo(0,y-5.5);g.lineTo(w,y-5.5);g.stroke();
    for(const c of t.clips){const x0=c.start*pps-S,x1=x0+Math.max(6,c.len*pps);if(x1<0||x0>w)continue;const pk=peaks.get(c.src);
      g.globalAlpha=off?.35:1;g.fillStyle=COL[i%COL.length];g.beginPath();g.roundRect(x0,y,x1-x0,80,9);g.fill();
      if(pk){const mid=y+49,a=Math.max(0,Math.floor(x0)),z=Math.min(w,x1);g.fillStyle='#fff';g.globalAlpha*=.88;g.beginPath();
        for(let x=a;x<z;x++){const u=(x-x0)/pps,k0=Math.floor((c.off+u)*100),k1=Math.max(k0+1,Math.floor((c.off+u+1/pps)*100));let m=0;for(let k=k0;k<k1;k++)if(pk[k]>m)m=pk[k];const q=Math.min(27,m/pk.top*27*Math.min(1.3,c.gain)*env(c,u,c.fin,c.fout));g.rect(x,mid-q,1,Math.max(1,q*2))}g.fill()}
      g.globalAlpha=1}})
  if(!P.tracks.length){g.fillStyle='#d9cbdc';g.font='17px Gabarito,sans-serif';g.fillText('Open a music file, or add a layer below.',18,RULER+50)}}
const snapTo=(t,skip)=>{if(!snap)return t;const near=8/pps;let best=t,bd=near;const tryIt=v=>{const d=Math.abs(v-t);if(d<bd){bd=d;best=v}};tryIt(Math.round(t/BREATH)*BREATH);tryIt(now());for(const k of P.tracks)for(const c of k.clips)if(c.id!==skip){tryIt(c.start);tryIt(c.start+c.len)}return best};
$('hit').addEventListener('pointerdown',e=>{if(e.button)return;const el=e.target.closest('.clip');
  if(!el){const x0=e.clientX,y0=e.clientY;addEventListener('pointerup',u=>{if(Math.hypot(u.clientX-x0,u.clientY-y0)<6)seek((u.clientX-$('inner').getBoundingClientRect().left)/pps)},{once:true});return}
  const[t,c]=findClip(el.dataset.c);sel={t:t.id,c:c.id};drag={id:e.pointerId,x:e.clientX,s:$('scroll').scrollLeft,edge:e.target.dataset.e,o:{...c},cid:c.id,moved:false};draw();
  $('hit').querySelector(`[data-c="${c.id}"]`)?.focus({preventScroll:true})});
addEventListener('pointermove',e=>{if(!drag||e.pointerId!==drag.id)return;const dx=e.clientX-drag.x+$('scroll').scrollLeft-drag.s;if(!drag.moved&&Math.abs(dx)<4)return;drag.moved=true;
  const[t,c]=findClip(drag.cid),o=drag.o,dt=dx/pps,full=P.srcs[c.src].dur;
  if(drag.edge==='l'){const s=clamp(snapTo(o.start+dt,c.id),Math.max(0,o.start-o.off),o.start+o.len-.1),m=s-o.start;c.start=s;c.off=o.off+m;c.len=o.len-m}
  else if(drag.edge==='r')c.len=clamp(snapTo(o.start+o.len+dt,c.id)-o.start,.1,full-o.off);
  else{let s=o.start+dt;const a=snapTo(s,c.id),b=snapTo(s+o.len,c.id)-o.len;s=a!==s?a:b;c.start=Math.max(0,s);
    const row=Math.floor((e.clientY-$('inner').getBoundingClientRect().top-RULER)/ROW),to=P.tracks[row];if(to&&to!==t){t.clips.splice(t.clips.indexOf(c),1);to.clips.push(c);sel.t=to.id}}
  limitFades(c);draw()});
const endDrag=()=>{if(!drag)return;const m=drag.moved;drag=null;if(m){commit();draw();replay()}};
addEventListener('pointerup',endDrag);
addEventListener('pointercancel',()=>{if(!drag)return;const[,c]=findClip(drag.cid);Object.assign(c,drag.o);drag=null;draw()});
const limitFades=c=>{c.fin=Math.min(c.fin,c.len/2);c.fout=Math.min(c.fout,c.len/2)};
$('scroll').addEventListener('scroll',paint,{passive:true});
$('scroll').addEventListener('wheel',e=>{if(e.ctrlKey||e.metaKey){e.preventDefault();zoom(e.deltaY<0?1.15:1/1.15)}},{passive:false});
$('heads').addEventListener('click',e=>{const h=e.target.closest('.head');if(!h)return;const t=P.tracks.find(t=>t.id===h.dataset.t),a=e.target.dataset.a;if(sel.t!==t.id){sel={t:t.id,c:null}}if(a){t[a]=!t[a];tweak();commit()}if(e.target.tagName==='INPUT'){document.querySelectorAll('.head').forEach(x=>x.classList.toggle('on',x===h));$('hit').querySelectorAll('.on').forEach(x=>{if(!sel.c)x.classList.remove('on')});panel()}else draw()});
$('heads').addEventListener('focusin',e=>{if(e.target.tagName==='INPUT'){const id=e.target.closest('.head').dataset.t;if(sel.t!==id){sel={t:id,c:null};panel()}}});
$('heads').addEventListener('change',e=>{const t=P.tracks.find(t=>'n-'+t.id===e.target.id);if(t){t.name=e.target.value.trim()||t.name;e.target.value=t.name;commit();panel()}});

// ---- clip edits
function split(){const p=now(),s=findClip(sel.c)[1],inside=c=>p>c.start+.05&&p<c.start+c.len-.05,t=s?findClip(sel.c)[0]:T(),c=s&&inside(s)?s:t?.clips.find(inside);
  if(!c){say('Move the playhead over the clip, then split.');return}
  const a=R(p-c.start),n={...c,id:uid(),start:c.start+a,off:c.off+a,len:c.len-a,fin:0};c.len=a;c.fout=0;limitFades(c);limitFades(n);t.clips.push(n);sel={t:t.id,c:n.id};commit();draw();replay()}
function dup(){const[t,c]=findClip(sel.c);if(!c)return;const n={...c,id:uid(),start:c.start+c.len};t.clips.push(n);sel.c=n.id;commit();draw();replay()}
function del(){const[t,c]=findClip(sel.c);if(!c)return;t.clips.splice(t.clips.indexOf(c),1);sel.c=null;commit();draw();replay()}
$('split').onclick=split;$('dup').onclick=dup;$('del').onclick=del;
$('delt').onclick=()=>{const t=T();if(!t)return;P.tracks.splice(P.tracks.indexOf(t),1);sel={t:null,c:null};commit();draw();if(!P.tracks.length)stop();else replay();say('Deleted '+t.name+'. Undo brings it back.')};
const CL={cgain:['gain',v=>v/100,c=>c.gain*100],cin:['fin',v=>+v,c=>c.fin],cout:['fout',v=>+v,c=>c.fout]};
for(const id in CL){$(id).oninput=()=>{const c=findClip(sel.c)[1];if(!c)return;c[CL[id][0]]=CL[id][1]($(id).value);limitFades(c);paint();clipOut(c)};$(id).onchange=()=>{commit();replay()}}
$('tpan').oninput=()=>{const t=T();if(t){t.pan=+$('tpan').value;panOut(t);tweak()}};$('tpan').onchange=commit;
const clipOut=c=>{$('gO').textContent=Math.round(c.gain*100)+'%';$('iO').textContent=c.fin.toFixed(1)+' s';$('oO').textContent=c.fout.toFixed(1)+' s'},panOut=t=>$('pO').textContent=!t?.pan?'Centre':Math.abs(t.pan)+(t.pan<0?' left':' right');
function panel(){const t=T(),c=findClip(sel.c)[1];$('ptitle').textContent=t?'Texture of '+t.name:'Texture';$('ctitle').textContent=c?'Clip: '+P.srcs[c.src].name:'Clip';$('cnone').hidden=!!c;$('cbox').hidden=!c;
  if(c){const m=Math.min(20,c.len/2);$('cin').max=$('cout').max=m;$('cgain').value=c.gain*100;$('cin').value=c.fin;$('cout').value=c.fout;clipOut(c)}
  $('tpan').value=t?.pan??0;$('tpan').disabled=$('delt').disabled=!t;panOut(t);fields()}

// ---- the handpan: each tone field is one texture control
const F=[['vol','Volume',0,150],...Object.entries(FX).map(([k,v])=>[k,...v])];
$('pan').innerHTML=F.map(([k,n,a,b],i)=>{const q=(i-1)/7*2*Math.PI-Math.PI/2,p=i?[50+35.5*Math.cos(q),50+35.5*Math.sin(q)]:[50,50];return`<div class="f${i?'':' ding'}" id="f-${k}" role="slider" tabindex="0" aria-orientation="vertical" aria-label="${n}" aria-valuemin="${a}" aria-valuemax="${b}" style="left:${p[0]}%;top:${p[1]}%"><span>${n}</span><b></b></div>`}).join('');
const get=k=>{const t=T();return t?k==='vol'?t.vol:t.fx[k]:k==='vol'?100:0},put=(k,v)=>{const t=T();if(!t)return;if(k==='vol')t.vol=v;else t.fx[k]=v;if(bypass&&k!=='vol')setAB(false);fields();tweak()};
function fields(){for(const[k,,a,b]of F){const e=$('f-'+k),v=get(k),two=a<0,h=two?Math.abs(v)/2:(v-a)/(b-a)*100,top=two?(v>0?50-h:50):100-h;
  e.style.setProperty('--h',h+'%');e.style.setProperty('--y',h>=100?'0%':top/(100-h)*100+'%');e.lastChild.textContent=(two&&v>0?'+':'')+v;e.setAttribute('aria-valuenow',v)}
  const t=T();document.querySelectorAll('#presets button').forEach((b,i)=>b.setAttribute('aria-pressed',!!t&&Object.keys(FX).every(k=>t.fx[k]===(PRE[i][1][k]||0))))}
F.forEach(([k,,a,b])=>{const e=$('f-'+k);let d=null,last=0;const def=k==='vol'?100:0;
  e.onpointerdown=v=>{if(v.button)return;e.setPointerCapture(v.pointerId);d={y:v.clientY,v:get(k),m:false}};
  e.onpointermove=v=>{if(!d)return;const dy=d.y-v.clientY;if(Math.abs(dy)>2)d.m=true;if(d.m)put(k,clamp(Math.round(d.v+dy/170*(b-a)),a,b))};
  e.onpointerup=e.onpointercancel=v=>{if(!d)return;const m=d.m;d=null;if(m){commit();last=0}else if(v.timeStamp-last<400){put(k,def);commit();last=0}else last=v.timeStamp};
  e.onkeydown=v=>{const s={ArrowUp:1,ArrowRight:1,ArrowDown:-1,ArrowLeft:-1,PageUp:10,PageDown:-10}[v.key];if(s)put(k,clamp(get(k)+s*(v.shiftKey?5:1),a,b));else if(v.key==='Home')put(k,a);else if(v.key==='End')put(k,b);else return;v.preventDefault();commit()}});
const PRE=[['As recorded',{}],['Warm and deep',{warm:45,body:40,bright:-15,space:30,width:25}],['Wide room',{warm:20,body:10,bright:5,space:50,echo:12,width:60}],['Temple',{warm:25,body:25,bright:-10,space:85,echo:20,width:45,breath:20}],['Close and bright',{warm:15,body:15,bright:35,space:10,width:20}],['Far and soft',{warm:30,body:-20,bright:-60,space:75,echo:25,width:50,breath:40}]];
$('presets').innerHTML=PRE.map(p=>`<button aria-pressed="false">${p[0]}</button>`).join('');
[...$('presets').children].forEach((b,i)=>b.onclick=()=>{const t=T();if(!t)return;t.fx={...fx0(),...PRE[i][1]};setAB(false);fields();tweak();commit()});
function setAB(v){bypass=v;$('ab').setAttribute('aria-pressed',v);tweak()}
$('ab').onclick=()=>setAB(!bypass);

// ---- layers and files
$('layers').innerHTML=Object.entries(LAYERS).map(([k,n])=>`<button data-l="${k}">${n}</button>`).join('');
$('layers').onclick=e=>{const b=e.target.closest('button');if(!b)return;if(b.dataset.l)addLayer(b.dataset.l);else if(b.src)addFile(b.src)};
$('open').onclick=()=>$('file').click();$('file').onchange=()=>{const f=[...$('file').files];$('file').value='';openFiles(f)};
addEventListener('dragover',e=>{if([...e.dataTransfer.types].includes('Files')){e.preventDefault();document.body.classList.add('drop')}});
addEventListener('dragleave',e=>{if(!e.relatedTarget)document.body.classList.remove('drop')});
addEventListener('drop',e=>{e.preventDefault();document.body.classList.remove('drop');openFiles([...e.dataTransfer.files])});

// ---- buttons and keys
function buttons(){$('undo').disabled=hi<1;$('redo').disabled=hi>=hist.length-1;$('play').textContent=live?'Pause':'Play';$('play').disabled=$('save').disabled=!P.tracks.some(t=>t.clips.length)}
const toggle=()=>live?stop():play();
$('play').onclick=toggle;$('home').onclick=()=>{$('scroll').scrollLeft=0;seek(0)};$('undo').onclick=()=>step(-1);$('redo').onclick=()=>step(1);
$('zin').onclick=()=>zoom(1.6);$('zout').onclick=()=>zoom(1/1.6);$('fit').onclick=fit;$('snap').onclick=()=>{snap=!snap;$('snap').setAttribute('aria-pressed',snap)};
addEventListener('keydown',e=>{if(document.querySelector('dialog[open]')||e.target.matches('input:not([type=range]),textarea'))return;const k=e.key.toLowerCase(),m=e.ctrlKey||e.metaKey,on=e.target.closest?.('.clip');
  if(on&&(k==='enter'||k===' ')&&sel.c!==on.dataset.c){e.preventDefault();sel={t:findClip(on.dataset.c)[0].id,c:on.dataset.c};draw();return}
  if(on&&(k==='arrowleft'||k==='arrowright')){e.preventDefault();const[,c]=findClip(on.dataset.c);c.start=Math.max(0,c.start+(k==='arrowleft'?-1:1)*(e.shiftKey?10:1));commit();draw();replay();return}
  if(m&&k==='z'){e.preventDefault();step(e.shiftKey?1:-1)}else if(m&&k==='y'){e.preventDefault();step(1)}else if(m&&k==='d'){e.preventDefault();dup()}
  else if(m)return;else if(k===' '&&!e.target.matches('button')){e.preventDefault();toggle()}else if(k==='s')split();else if((k==='delete'||k==='backspace')&&!e.target.matches('[role=slider],input')){e.preventDefault();del()}});

// ---- save as file
let dl=null,ready=null,busy=false;(async()=>{try{dl=await window.claude?.use('downloads')}catch{}})();
const reset=()=>{ready=null;$('go').textContent='Make file';$('dmsg').textContent='';$('prog').hidden=true};
$('save').onclick=()=>{stop();if(!busy)reset();$('fname').value=P.name;$('dlg').showModal()};$('close').onclick=()=>$('dlg').close();
for(const i of['fname','fm','fw','raise'])$(i).addEventListener('change',()=>{if(!busy)reset()});
let wurl=null;const workerUrl=async()=>wurl??=URL.createObjectURL(new Blob(await Promise.all(['lame.min.js','encode.js'].map(async f=>{const r=await fetch(f);if(!r.ok)throw Error('encoder did not load');return await r.text()+';\n'})),{type:'text/javascript'}));
const encode=async(b,kind,name)=>{const u=await workerUrl();return new Promise((ok,no)=>{const w=new Worker(u),L=b.getChannelData(0).slice(),Q=b.getChannelData(1).slice();w.onmessage=({data:d})=>{if(d.progress!=null)$('prog').value=.4+d.progress*.6;else{w.terminate();d.blob?ok(d.blob):no(Error(d.error))}};w.onerror=e=>{w.terminate();no(Error(e.message||'encoder did not start'))};w.postMessage({L,R:Q,sr:SR,kind,name},[L.buffer,Q.buffer])})};
async function makeFile(kind,name,raise){const b=await renderMix(P,bufs,v=>$('prog').value=v*.4),lv=levelFor(b.getChannelData(0),b.getChannelData(1),raise);return{blob:await encode(b,kind,name),lv,secs:b.duration}}
$('go').onclick=async()=>{
  if(busy)return;
  if(!ready){busy=true;$('go').disabled=true;const kind=$('fw').checked?'wav':'mp3',name=($('fname').value.trim()||'My handpan mix').replace(/[\\/:*?"<>|]/g,' ');P.name=name;persist();
    for(const i of['fname','fm','fw','raise'])$(i).disabled=true;$('prog').hidden=false;$('prog').value=0;$('dmsg').textContent='Mixing your music. Keep this page open.';
    try{await Promise.all(P.tracks.flatMap(t=>t.clips.map(c=>load(c.src))));const r=await makeFile(kind,name,$('raise').checked);ready={filename:name+(kind==='mp3'?'.mp3':'.zip'),data:r.blob};
      $('dmsg').textContent=`Ready: ${fmt(r.secs)}, ${(r.blob.size/1048576).toFixed(1)} MB.`+(r.lv.gain<1?' The mix was too loud, so it was turned down to avoid distortion.':r.lv.gain>1.01?' Raised to full level.':'');$('go').textContent='Save '+ready.filename}
    catch(e){$('dmsg').textContent='The file could not be made ('+(e.message||e)+'). Reload any missing music, or try a shorter piece.'}
    busy=false;$('go').disabled=false;$('prog').hidden=true;for(const i of['fname','fm','fw','raise'])$(i).disabled=false;return}
  dl??=await window.claude?.use('downloads').catch(()=>null);
  if(!dl){$('dmsg').textContent='Saving is not available in this view. Open the app on claude.ai in a browser and try again.';return}
  try{await dl.save(ready);$('dmsg').textContent='Saved '+ready.filename+'.'}
  catch(e){$('dmsg').textContent=e.code==='declined'?'Not saved. Press the button again when you are ready.':e.code==='rate_limited'?'Another save is open. Wait a moment and try again.':'Saving did not work here. Open the app in a browser on a computer and try again.'}};

// ---- settings for the full-length render
function recipe(){return'Handpan studio settings: '+P.name+'\n'+P.tracks.map(t=>`\n${t.name}${t.mute?' (muted)':''}\n  volume ${t.vol}%, left/right ${t.pan}\n  `+Object.keys(FX).map(k=>`${k} ${t.fx[k]}`).join(', ')+'\n'+t.clips.map(c=>`  clip "${P.srcs[c.src].name}": at ${c.start.toFixed(2)} s, from ${c.off.toFixed(2)} s, length ${c.len.toFixed(2)} s, level ${Math.round(c.gain*100)}%, fades ${c.fin.toFixed(1)}/${c.fout.toFixed(1)} s`).join('\n')).join('\n')}
$('copy').onclick=async()=>{const t=recipe();try{await navigator.clipboard.writeText(t);say('Copied. Paste it to Claude.')}catch{$('ctext').value=t;$('cdlg').showModal();$('ctext').select()}};$('cclose').onclick=()=>$('cdlg').close();

// ---- start
new ResizeObserver(()=>{const f=Math.abs(projectEnd(P)*pps-lastW+24)<2;lastW=viewW();f?fit():draw()}).observe($('scroll'));let lastW=0;
document.fonts?.ready.then(paint);
(async()=>{let list=[];try{list=await(await fetch('music.json')).json()}catch{}
  for(const s of list){const b=document.createElement('button');b.textContent=s.name;b.src=s;$('layers').prepend(b)}
  try{const s=JSON.parse(localStorage.getItem('handpan-studio'));if(s?.v===1&&s.tracks.length)P=s}catch{}
  if(P.tracks.length){hist=[JSON.stringify(P)];hi=0;fit();ensure()}
  else{draw();if(list.length){await addFile(list[list.length-1]);if(P.tracks.length){hist=[JSON.stringify(P)];hi=0;buttons()}}}})();
window.studio={get P(){return P},bufs,recipe,makeFile,now,get live(){return live}};
}
