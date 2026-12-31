// Worker: turns rendered stereo audio into an MP3, or a WAV inside a zip.
// app.js joins this file to lame.min.js and starts them as one worker.
const to16=(f)=>{const o=new Int16Array(f.length);for(let i=0;i<f.length;i++){const d=Math.random()-Math.random();o[i]=Math.max(-32768,Math.min(32767,Math.round(f[i]*32767+d)))}return o};
function mp3(L,R,sr){
  const enc=new lamejs.Mp3Encoder(2,sr,320),out=[],N=1152*50;
  for(let i=0;i<L.length;i+=N){
    const b=enc.encodeBuffer(L.subarray(i,i+N),R.subarray(i,i+N));if(b.length)out.push(new Uint8Array(b));
    postMessage({progress:i/L.length});
  }
  const e=enc.flush();if(e.length)out.push(new Uint8Array(e));
  return new Blob(out,{type:'audio/mpeg'});
}
const T=new Uint32Array(256).map((_,n)=>{for(let k=0;k<8;k++)n=n&1?0xEDB88320^(n>>>1):n>>>1;return n>>>0});
function crc(parts){let c=~0;for(const p of parts)for(let i=0;i<p.length;i++)c=T[(c^p[i])&255]^(c>>>8);return ~c>>>0}
function wavZip(L,R,sr,name){
  const n=L.length*4,h=new DataView(new ArrayBuffer(44)),s=(o,t)=>[...t].forEach((c,i)=>h.setUint8(o+i,c.charCodeAt(0)));
  s(0,'RIFF');h.setUint32(4,36+n,true);s(8,'WAVEfmt ');h.setUint32(16,16,true);h.setUint16(20,1,true);h.setUint16(22,2,true);
  h.setUint32(24,sr,true);h.setUint32(28,sr*4,true);h.setUint16(32,4,true);h.setUint16(34,16,true);s(36,'data');h.setUint32(40,n,true);
  const pcm=new Int16Array(L.length*2);for(let i=0;i<L.length;i++){pcm[2*i]=L[i];pcm[2*i+1]=R[i]}
  const parts=[new Uint8Array(h.buffer),new Uint8Array(pcm.buffer)],size=44+n,c=crc(parts),fn=new TextEncoder().encode(name+'.wav');
  postMessage({progress:.8});
  const head=(central)=>{const b=new DataView(new ArrayBuffer(central?46:30));let o=0;const u4=v=>{b.setUint32(o,v,true);o+=4},u2=v=>{b.setUint16(o,v,true);o+=2};
    u4(central?0x02014b50:0x04034b50);if(central)u2(20);u2(20);u2(0x800);u2(0);u2(0);u2(0x21);u4(c);u4(size);u4(size);u2(fn.length);u2(0);
    if(central){u2(0);u2(0);u2(0);u4(0);u4(0)}return new Uint8Array(b.buffer)};
  const local=30+fn.length+size,e=new DataView(new ArrayBuffer(22));
  e.setUint32(0,0x06054b50,true);e.setUint16(8,1,true);e.setUint16(10,1,true);e.setUint32(12,46+fn.length,true);e.setUint32(16,local,true);
  return new Blob([head(false),fn,...parts,head(true),fn,new Uint8Array(e.buffer)],{type:'application/zip'});
}
onmessage=({data:{L,R,sr,kind,name}})=>{
  try{const l=to16(L),r=to16(R);postMessage({blob:kind==='mp3'?mp3(l,r,sr):wavZip(l,r,sr,name)})}
  catch(e){postMessage({error:String(e&&e.message||e)})}
};
