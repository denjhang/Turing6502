// Run after build.py. Test the actual logic and ROM bytes contained in the portable page.
const fs=require('node:fs'), zlib=require('node:zlib'), vm=require('node:vm'),assert=require('node:assert/strict');
const html=fs.readFileSync(__dirname+'/index.html','utf8');
const data=JSON.parse(html.match(/const data=(\{.*?\}),files=/)[1]);
const buf=zlib.inflateSync(Buffer.from(html.match(/atob\('([A-Za-z0-9+/=]+)'\)/)[1],'base64'));
if(data.report.length)assert.equal(data.report.join('\n'),fs.readFileSync(__dirname+'/../build/stress/board-tests.txt','utf8').trim().replaceAll('\r',''));
const code=fs.readFileSync(__dirname+'/engine.js','utf8');
assert.ok(html.replaceAll('\r','').includes(code.replaceAll('\r','')));
assert.equal(buf.length,2097152);
const api=vm.runInNewContext(code+'\nlut=buf;({initSim,tick,nextSlot,frame,transactionSim,verifySim})',{buf,data});
const {initSim,tick,nextSlot,frame,transactionSim,verifySim}=api;
const hex=row=>Array.from(row,b=>b.toString(16).padStart(2,'0').toUpperCase()).join('');
const e=initSim();
for(let i=1;i<=3;i++){
 frame(e);assert.equal(e.frames,i);assert.equal(e.clocks,i*96);
 assert.equal(hex(e.ram),data.frames[i].join(''));
}
const c=initSim(true);
for(let i=0;i<5;i++){
 nextSlot(c);assert.equal(c.state,112+i);
 tick(c);tick(c);
 assert.equal(c.calc.cout,i<4?1:0);
 assert.equal(c.calc.cin,i===0?0:1);
 assert.equal(c.ram[i],i===0?31:i<4?15:0);
 tick(c);tick(c);assert.equal(c.ram[i],i===0?16:i<4?0:1);
}
frame(c);assert.equal(hex(c.ram),'10000000010010000000000700000000');
assert.throws(()=>transactionSim(c,32),/越界/);
assert.throws(()=>transactionSim(c,0,16),/越界/);
let changed=0;
for(let offset=0;offset<96;offset++){
 const x=initSim();
 for(let i=0;i<offset;i++)tick(x);
 const r=transactionSim(x,0);
 if(r.byte!==x.ram[0])changed++;
 const y=initSim();
 for(let i=0;i<offset;i++)tick(y);
 const v=verifySim(y);
 assert.equal(v.reads.length,5);assert.equal(hex(v.reads[0]),hex(v.reads[1]));
 assert.equal(hex(v.reads.at(-1)),hex(y.ram));
 assert.equal(v.base,1);assert.equal(y.frames,4);
 for(let j=0;j<3;j++)assert.equal(hex(v.reads[j+1]),data.frames[j+1].join(''));
}
assert.ok(changed>0);
for(let a=0;a<32;a++)for(let val=0;val<16;val++){
 const x=initSim();x.ram.fill(0);x.begin.forEach(w=>w.step=w.phase=w.target=0);
 for(let i=0;i<(a*16+val)%96;i++)tick(x);
 const w=transactionSim(x,a,val);
 assert.equal(transactionSim(x,a).nibble,val);
 assert.equal(transactionSim(x,a,null,true).nibble,val);
 const slot=a&15;
 assert.equal(x.ram[slot]>>(a&16?4:0),val);
 const want=Array(16).fill(0);
 want[slot]=val<<(a&16?4:0);
 // A high-bank frequency write starts changing K in the *next* frame.
 const updates=x.frames-Math.ceil(w.clock/96);
 for(const [lo,hi] of [[0,5],[6,10],[11,15]]){
  if(a<16||slot<lo||slot>=hi)continue;
  const phase=updates*val*16**(slot-lo);
  for(let j=lo;j<hi;j++)want[j]|=Math.floor(phase/16**(j-lo))&15;
 }
 assert.equal(hex(x.ram),hex(want),'addr='+a+' value='+val+' frames='+updates);
}
const saved=buf[1048576];
buf[1048576]^=1;
assert.throws(()=>{const x=initSim();x.ram.fill(0);x.begin.forEach(w=>w.step=w.phase=w.target=0);frame(x)},/整字加法/);
buf[1048576]=saved;
console.log('PASS: RTL 3 frames, carry, 512 writes + live/parked reads, 96 offsets x 80-byte readback, fault injection. Live snapshot differed from later RAM at '+changed+'/96 offsets.');
