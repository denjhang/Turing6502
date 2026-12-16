// Synchronous digital model. No access to USB or physical RAM.
const hx=(a,w=2)=>a.toString(16).toUpperCase().padStart(w,'0');
const channels=[[0,5],[6,4],[11,4]], phases=[7,6,14,8,12,15];
let lut=null;
function words(ram){
 return channels.map(([start,width])=>{
  let phase=0,step=0;
  for(let j=width-1;j>=0;j--){
   const b=ram[start+j];phase=phase*16+(b&15);step=step*16+(b>>4);
  }
  return {phase,step,width,target:(phase+step)%16**width};
 });
}
function initSim(demo=false){
 const ram=data.frames[0].map(h=>parseInt(h,16));
 if(demo){
  ram.fill(0);
  ram.splice(0,5,0x1f,15,15,15,0);
  ram.splice(6,4,0x1f,15,15,15);
  ram[11]=7;
 }
 return {ram,acc:0,cmd:128,state:255,dac:null,wb:0,clocks:0,frames:0,s1:192,s2:192,
  snapshot:null,calc:null,commit:null,host:null,report:null,begin:words(ram),dirty:false,demo};
}
function tick(e,port=192,run=true){
 const t=e.state,slot=t&15,s=e.s2,c=e.cmd,carry=e.acc>>4&1;
 const ad2=s|((c&31)<<8)|(slot<<13)|((t&16)<<13)|((t&128)<<11);
 const ad3=t|((c>>7)<<8)|((c&31)<<9)|((s>>4)<<14)|((s&1)<<18);
 const command=(lut[ad2]&127)|(run?128:0),next=lut[524288+ad3],old=e.ram[slot];
 const parked=!(c&128)&&t===255;
 if(!phases.includes(next>>4))throw Error('U3 非法状态 '+hx(next));
 if(!(t&128)&&!(t&32))throw Error('DQ 驱动冲突');
 if((command&64)&&!(c&64)){
  if(t&128)throw Error('U11 未读到 SRAM');
  e.snapshot={slot,byte:old,op:(command>>5)&3,clock:e.clocks+1};
 }
 if(!(t&128)&&(next&128)){
  const op=(c>>5)&3,point=((e.acc&15)<<1)|(e.acc>>5&1);
  const ad6=old|((s&15)<<8)|(op<<12)|(carry<<14)|(slot<<15);
  const ad7=old|(point<<8)|(carry<<13)|(slot<<14);
  const r=lut[1572864+ad7];
  e.wb=lut[1048576+ad6];
  e.acc=(r&31)|((e.acc&8)<<2);
  const sample=!(r&32);
  if(sample)e.dac=(old&240)|(r&15);
  e.calc={slot,op,old,cin:[0,6,11].includes(slot)?0:carry,cout:r>>4&1,sum:r&15,
   sample,point,ad6,ad7,wb:e.wb,clock:e.clocks+1};
 }
 if(!(t&64)&&(next&64)){
  if((t&32)||!(t&128)||e.calc?.slot!==slot)throw Error('写回时序错误');
  e.ram[slot]=e.wb;
  e.commit={...e.calc,clock:e.clocks+1};
  if([1,2].includes(e.commit.op)){e.dirty=true;e.host=e.commit}
 }
 e.s2=e.s1;e.s1=port;e.cmd=command;e.state=next;e.clocks++;
 // Parked read E -> FF bypasses the write, and FF -> FF is idle.
 if(next===255&&t===0xcf){
  const end=words(e.ram);
  e.frames++;
  e.report={begin:e.begin,end,dirty:e.dirty,frame:e.frames};
  if(!e.dirty&&end.some((w,i)=>w.phase!==e.begin[i].target||w.step!==e.begin[i].step))
   throw Error('第 '+e.frames+' 帧与整字加法不符');
  e.begin=end;e.dirty=false;
 }
}
function frame(e){
 let n=0;do{tick(e);if(++n>96)throw Error('帧未闭合')}while(e.state!==255)
}
function nextSlot(e){
 let n=0;do{tick(e);if(++n>6)throw Error('槽未闭合')}while(e.state>>4!==7)
}
function transactionSim(e,a,v=null,freeze=false,stay=false){
 const read=v===null,slot=a&15,begin=e.clocks;
 if(!Number.isInteger(a)||a<0||a>=32||(!read&&(!Number.isInteger(v)||v<0||v>=16||freeze)))throw Error('地址或数据越界');
 const send=(p,n=4)=>{for(let i=0;i<n;i++)tick(e,p,!freeze)};
 // WR#=bit7, CS#=bit6, A0=bit5. Model FT C as inputs before D3 goes low.
 if(freeze&&!stay){send(192,100);if(e.state!==255)throw Error('未停在 FF')}
 if(stay&&(!freeze||e.state!==255||(e.cmd&128)))throw Error('需要先暂停');
 const byte=read?16:32|(a&16)|v;
 send(192|slot);send(128|slot);send(slot,5);send(128|slot);
 if(read){send(192|slot);send(192|byte)}
 send(128|byte);send(byte,105);send(128|byte);send(192|byte);
 let event;
 if(read){
  send(192);
  const sample=(cMask,rdHigh)=>{
   if(!rdHigh&&cMask)throw Error('U12 与 FT 同时驱动');
   send(192);return rdHigh?null:e.snapshot?.byte;
  };
  sample(0,false);
  const first=sample(0,false),second=sample(0,false);
  sample(0,true);send(192);
  event=e.snapshot;
  if(event?.op!==3||first!==second||first!==event.byte)throw Error('U11 锁存异常');
  if(freeze){if(e.state!==255)throw Error('暂停读未结束');if(!stay)tick(e,192,true)}
 }else{
  event=e.host;
  if(event?.op!==(a&16?2:1)||((event.wb>>(a&16?4:0))&15)!==v)throw Error('U5 写回错误');
 }
 if(!event||event.slot!==slot||event.clock<=begin)throw Error('槽号错误或没有新事务');
 const b=read?event.byte:event.wb;
 return {a,read,freeze,clock:event.clock,byte:b,nibble:(b>>(a&16?4:0))&15,elapsed:e.clocks-begin};
}
function verifySim(e){
 const start=e.clocks;
 function hold(p,n=4){for(let i=0;i<n;i++)tick(e,p,false)}
 function dump(){
  const commit=e.commit,frameNo=e.frames;
  const out=Array.from({length:16},(_,a)=>transactionSim(e,a,null,true,true).byte);
  if(e.commit!==commit||e.frames!==frameNo)throw Error('停读期间发生写回或推进帧');
  return out;
 }
 function check(want,actual,msg){
  const i=want.findIndex((b,j)=>b!==actual[j]);
  if(i>=0)throw Error(msg+' · 槽 '+hx(i,1)+' 应为 '+hx(want[i])+'，读到 '+hx(actual[i]));
 }
 hold(192,100);
 const base=e.frames,first=dump(),second=dump(),reads=[first,second];
 check(e.ram,first,'锁存值与 SRAM 不一致');
 check(first,second,'两轮停读不同');
 for(let n=1;n<=3;n++){
  // Special 0x11 is a one-shot at FF. Even a sustained command must run exactly one frame.
  for(const b of [0,17]){
   hold(192|b);hold(128|b);hold(b,b?105:5);hold(128|b);hold(192|b);
  }
  if(e.state!==255||e.frames!==base+n)throw Error('单步帧数错误');
  const expected=reads.at(-1).slice();
  words(expected).forEach(({target,width},j)=>{
   for(let k=0;k<width;k++){
    const i=channels[j][0]+k;
    expected[i]=(expected[i]&240)|((target>>4*k)&15);
   }
  });
  reads.push(dump());
  check(expected,reads.at(-1),'单步 '+n);
 }
 tick(e,192,true);
 return {reads,base,elapsed:e.clocks-start};
}
