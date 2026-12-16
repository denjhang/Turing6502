// Logical edge model, using the four complete socket images in this file.
const hx=(a,w=2)=>a.toString(16).toUpperCase().padStart(w,'0');
let lut=null,engine,logicError='',traceTick=null,auto=null,checked=0;
const initSim=()=>({ram:data.frames[0].map(h=>parseInt(h,16)),acc:0,cmd:128,state:255,dac:0,
 wb:0,clocks:0,frames:0,s1:192,s2:192,snapshot:null});
engine=initSim();
function tick(e,port=192){
 const t=e.state,slot=t&15,s=e.s2,c=e.cmd,mark=t>>4,carry=e.acc>>4&1;
 const ad2=s|((c&31)<<8)|(slot<<13)|((t&16)<<13)|((t&128)<<11);
 const ad3=t|((c>>7)<<8)|((c&31)<<9)|((s>>4)<<14)|((s&1)<<18);
 const command=(lut[ad2]&127)|128,next=lut[524288+ad3],old=e.ram[slot];
 if((t&128)===0 && (t&32)===0)throw Error('DQ 驱动冲突');
 if((command&64)&&!(c&64))e.snapshot=old;
 if(!(t&128)&&(next&128)){
  const ad6=old|((s&15)<<8)|(((c>>5)&3)<<12)|(carry<<14)|(slot<<15);
  const ad7=old|((e.acc>>5&1)<<8)|((e.acc&15)<<9)|(carry<<13)|(slot<<14);
  const r=lut[1572864+ad7];
  e.wb=lut[1048576+ad6];
  e.acc=(r&31)|((e.acc&8)<<2);
  if(!(r&32))e.dac=(old&240)|(r&15);
 }
 if(!(t&64)&&(next&64))e.ram[slot]=e.wb;
 e.s2=e.s1;e.s1=port;e.cmd=command;e.state=next;e.clocks++;
 if(next===255)e.frames++;
}
function frame(e){let count=0;do{tick(e);if(++count>96)throw Error('帧未闭合')}while(e.state!==255)}
function commandSim(a,v){
 const send=(p,n)=>{for(let i=0;i<n;i++)tick(engine,p)};
 send(192,4);send(a&15,5);send(192,5);send(32|(a&16)|v,103);send(192,6);
}
function logicPanel(){return '<article><div id="trace"></div><div id="keys" style="margin-top:9px;display:flex;gap:5px;flex-wrap:wrap"><button data-t="tick">单拍</button><button data-t="slot">下一槽</button><button data-t="frame">帧末</button><button data-t="play">慢放</button><button data-t="reset">复位</button></div><p style="margin-top:10px">逻辑写入（十六进制）</p><input id="reg" style="width:58px" value="15" maxlength="2"> ← <input id="value" style="width:48px" value="C" maxlength="1"> <button data-t="write">总线写</button> <span id="feedback"></span><div id="mem" style="margin-top:12px"></div><p class="dim">从 4 MHz 仿真暂停快照开始，读取四片 SST39SF040 的完整镜像。总线写会推进 123 拍。这里只模拟数字功能，不计算真实器件延迟。慢放每秒约 3 拍。</p></article>'}
function showLogic(){
 if(!$('trace'))return;
 $('info').innerHTML='<h2>ROM 逐拍仿真</h2><span class="mint">'+(checked===3?'已对照 RTL 连续三帧 · 48 字节一致':'镜像自检中')+'</span>';
 if(!lut||logicError){$('trace').textContent=logicError||'正在解压四张 ROM';return}
 const e=engine,t=e.state,h=t>>4,i=t&15,k=[7,6,14,8,12,15].indexOf(h),owner=k<2?'U5 读取':k===3||k===4?'U8A 驱动':'高阻';
 const controls=[(t>>7)&1,(t>>6)&1,(t>>5)&1,t>>4&1];
 $('trace').innerHTML='<h2>第 '+e.frames+' 帧　槽 '+hx(i,1)+'　T'+k+'</h2><p><code>U4B '+hx(t)+'　'+e.clocks+' CLK</code>　'+owner+'</p><table><tr><td>OE#</td><td>WE#</td><td>DRIVE#</td><td>MARK</td></tr><tr>'+controls.map(v=>'<td>'+v+'</td>').join('')+'</tr></table><p>DQ <code>'+((k===2||k===5)?'ZZ':hx(k<2?e.ram[i]:e.wb))+'</code>　写回 <code>'+hx(e.wb)+'</code>　音量 / 波形 <code>'+hx(e.dac)+'</code></p>';
 $('mem').innerHTML='<table><tr><td>槽</td><td>L</td><td>K</td><td>62256</td></tr>'+e.ram.map((x,j)=>'<tr style="'+(i===j?'background:#245457;color:#ffde82':'')+'"><td>'+hx(j,1)+'</td><td>'+hx(x>>4,1)+'</td><td>'+hx(x&15,1)+'</td><td>'+hx(x)+'</td></tr>').join('')+'</table>';
 document.querySelector('[data-t="play"]').textContent=auto?'暂停':'慢放';
 active=['OE#','OE#','MARK','WE#','DRIVE#','CLK'][k];repaint()
}
function stopLogic(){clearInterval(auto);auto=null}
document.addEventListener('click',ev=>{
 if(tab!==4)stopLogic();
 const key=ev.target.dataset.t;if(!key||!lut||logicError)return;
 const prior=auto;stopLogic();
 if(key==='reset')engine=initSim();
 if(key==='tick')tick(engine);
 if(key==='slot'){do{tick(engine)}while((engine.state>>4)!==7)}
 if(key==='frame')frame(engine);
 if(key==='play'&&!prior)auto=setInterval(()=>{if(tab!==4)return stopLogic();tick(engine);showLogic()},330);
 if(key==='write'){
  let a=$('reg').value,v=$('value').value;
  if(!/^[01]?[0-9a-f]$/i.test(a)||!/^[0-9a-f]$/i.test(v)){$('feedback').textContent='00–1F / 0–F';return}
  commandSim(parseInt(a,16),parseInt(v,16));$('feedback').textContent='已执行'
 }
 showLogic()
});
(async()=>{
 try{
  const buf=Uint8Array.from(atob('/*ROM*/'),s=>s.charCodeAt(0));
  const input=new Blob([buf]).stream().pipeThrough(new DecompressionStream('deflate'));
  lut=new Uint8Array(await new Response(input).arrayBuffer());if(lut.length!==2097152)throw Error('ROM 长度错误');
  const e=initSim();
  for(let i=1;i<4;i++){frame(e);if(e.ram.some((x,j)=>hx(x)!==data.frames[i][j]))throw Error('第 '+i+' 帧与 RTL 不同');checked++}
 }catch(err){logicError=String(err);console.error(err)}
 if(tab===4)showLogic()
})();
