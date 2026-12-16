let engine=initSim(),logicError='',auto=null,checked=0,watch='',receipt=null,reg='15',value='C';
function logicPanel(){
 return '<article class="sim"><div id="keys">'+
  [['tick','单拍'],['slot','下一槽'],['frame','帧末'],['play','慢放'],['reset','复位'],['demo','进位样例']].map(([k,t])=>'<button data-t="'+k+'">'+t+'</button>').join('')+
  '</div><div id="trace"></div><div class="signals">'+['','CARRY','PREV','OE#','WE#','DQ0','CMD6','D3'].map(n=>'<button data-watch="'+n+'">'+(n||'跟随')+'</button>').join('')+
  '</div><div id="phases"></div><h3>主机总线 · 十六进制</h3>'+
  '<div class="rowCtl"><label>地址 <input aria-label="寄存器地址" id="reg" maxlength="2"></label><label>数据 <input aria-label="写入数据" id="value" maxlength="1"></label><button data-t="write">总线写</button></div>'+
  '<div class="rowCtl"><button data-t="read">运行读</button><button data-t="freeze">帧末停读</button><small>00–0F 低位 · 10–1F 高位</small></div>'+
  '<div id="feedback" role="status"></div><button data-t="verify">两轮停读 ＋ 单步三帧</button><div id="verification"></div><div id="mem"></div>'+
  '<p class="dim">复位载入 4 MHz RTL 快照。进位样例另载测试数据。慢放约 3 拍/秒。运行读期间相位继续更新。帧末停读等到 FF，读完恢复运行。主机操作采用缩短的数字保持时间，未连接 USB，未计算器件延迟或面包板寄生。</p></article>';
}
function stopLogic(){clearInterval(auto);auto=null}
function simFailure(err){
 stopLogic();logicError=String(err);
 $('info').textContent='仿真中止 · '+logicError;
 document.querySelectorAll('[data-t]').forEach(b=>b.disabled=true)
}
let lastCheck=null;
function verifyTable(){
 if(!lastCheck)return '';
 const {reads,base,elapsed}=lastCheck;
 return '<h3 class="mint">80 字节一致 · 基准帧 '+base+'</h3><small>最近一次仿真验算 · +'+elapsed+' 拍 · 读完恢复运行</small>'+
 '<table><tr><td>槽</td><td>停 1</td><td>停 2</td><td>+1 帧</td><td>+2 帧</td><td>+3 帧</td></tr>'+
 reads[0].map((_,i)=>'<tr><td>'+hx(i,1)+'</td>'+reads.map(row=>'<td>'+hx(row[i])+'</td>').join('')+'</tr>').join('')+'</table>';
}
function showLogic(){
 if(!$('trace'))return;
 if(logicError)return simFailure(logicError);
 if(!lut){$('info').textContent='正在解压 4 张 ROM';return}
 const e=engine,t=e.state,i=t&15,k=phases.indexOf(t>>4),idle=t===255,calc=e.calc,commit=e.commit;
 const title=idle?'帧边界 FF':'第 '+(e.frames+1)+' 帧 · 槽 '+hx(i,1)+' · T'+k;
 $('info').innerHTML='<h2>'+title+'　<code>'+e.clocks+' CLK</code></h2><small>'+(e.demo?'进位样例':'RTL 初值')+' · 4 MHz · 已完成 '+e.frames+' 帧 · 数字自检 '+checked+'/3 帧</small>';
 const dq=[e.ram[i],e.ram[i],null,e.wb,e.wb,null][k];
 const msg=['U5 读数','U5 保持','U8 锁存','U8A 驱动','U5 已写回','释放总线'][k];
 let line='从 FF 开始，单拍进入槽 0。';
 if(calc){
  const c=calc;
  line='槽 '+hx(c.slot,1)+' · '+(c.sample?'波形 '+(c.old&7)+'，点 '+c.point+' → '+hx(c.sum,1)+'，音量 '+hx(c.old>>4,1):
   hx(c.old&15,1)+' + '+hx(c.old>>4,1)+' + '+c.cin+' → '+hx(c.sum,1)+'　进位 '+c.cout)+
   '<br><small>U6 @'+hx(c.ad6,5)+'　U7 @'+hx(c.ad7,5)+'　'+(c.op===1?'主机改低位':c.op===2?'主机改高位':'')+'</small>';
 }
 $('trace').innerHTML='<div class="simline">'+msg+'　DQ <code>'+(dq===null?'ZZ':hx(dq))+'</code>　U9 <code>'+(e.dac===null?'—':hx(e.dac))+'</code></div>'+
 '<div class="dim">U4B '+hx(t)+'　OE# '+(t>>7)+'　WE# '+(t>>6&1)+'　DRIVE# '+(t>>5&1)+'　MARK '+(t>>4&1)+'</div>'+
 '<div class="calc">'+line+'<br>最近写回　'+(commit?'<code>U5['+hx(commit.slot,1)+'] '+hx(commit.old)+' → '+hx(commit.wb)+'</code> · '+commit.clock+' 拍':'—')+'</div>';
 const rep=e.report,live=words(e.ram),atEnd=idle&&rep;
 $('phases').innerHTML='<h3>三声部相位　<small>'+(atEnd?'第 '+rep.frame+' 帧结果':'当前 SRAM · 分槽更新')+'</small></h3>'+
 '<table><tr><td>声部</td><td>帧初</td><td>增量</td><td>相位</td><td>整字核对</td></tr>'+
 live.map(({phase,width},j)=>{
  const w=(atEnd?rep.begin:e.begin)[j],dirty=atEnd?rep.dirty:e.dirty;
  return '<tr><td>'+(j+1)+'</td><td>'+hx(w.phase,width)+'</td><td>'+hx(w.step,width)+'</td><td class="mint">'+hx(phase,width)+'</td><td>'+(dirty?'有写入':atEnd?'一致':'→ '+hx(w.target,width))+'</td></tr>'
 }).join('')+'</table>';
 const r=receipt;
 $('feedback').innerHTML=r?'<small>最近'+(r.read?(r.freeze?'停读':'运行读'):'写入')+' @'+hx(r.a)+' · 事务 +'+r.elapsed+' 拍 · 第 '+r.clock+' 拍'+(r.read?'锁存':'提交')+'</small><br>'+
 (r.read?'U11 → U12 → C':'U8A → U5')+' <code>'+hx(r.byte)+'</code>　选中半字节 <code>'+hx(r.nibble,1)+'</code>　当前 U5 <code>'+hx(e.ram[r.a&15])+'</code>':'';
 $('mem').innerHTML='<h3>U5 · 62256 低 16 字节</h3><table><tr><td>槽</td><td>L 高</td><td>K 低</td><td>字节</td><td>用途</td></tr>'+e.ram.map((x,j)=>'<tr class="'+(!idle&&i===j?'cur':'')+'"><td>'+hx(j,1)+'</td><td>'+hx(x>>4,1)+'</td><td>'+hx(x&15,1)+'</td><td>'+hx(x)+'</td><td>'+([5,10,15].includes(j)?'音量 / 波形':'增量 / 相位')+'</td></tr>').join('')+'</table>';
 document.querySelector('[data-t="play"]').textContent=auto?'暂停':'慢放';
 const net=watch||['OE#','OE#','CARRY','WE#','DRIVE#','CLK'][k];
 for(const btn of document.querySelectorAll('[data-watch]'))btn.classList.toggle('on',btn.dataset.watch===watch);
 if(net!==active){active=net;repaint()}
}
function simStep(fn){try{fn();showLogic()}catch(err){simFailure(err)}}
document.addEventListener('click',ev=>{
 if(tab!==4)return stopLogic();
 const d=ev.target.dataset;
 if(d.watch!==undefined){watch=d.watch;hide=false;$('hide').textContent='隐藏跳线';showLogic();repaint();return}
 const key=d.t;if(!key||!lut||logicError)return;
 const prior=auto;stopLogic();
 simStep(()=>{
  if(key==='reset'||key==='demo'){engine=initSim(key==='demo');receipt=null;watch='';lastCheck=null;$('verification').innerHTML=''}
  if(key==='verify'){
   receipt=null;watch='CMD6';lastCheck=verifySim(engine);
   $('verification').innerHTML=verifyTable();
   $('verification').scrollIntoView({block:'start'});
  }
  if(key==='tick')tick(engine);
  if(key==='slot')nextSlot(engine);
  if(key==='frame')frame(engine);
  if(key==='play'&&!prior)auto=setInterval(()=>{if(tab!==4)return stopLogic();simStep(()=>tick(engine))},330);
  if(['write','read','freeze'].includes(key)){
   if(!$('reg').reportValidity()||(key==='write'&&!$('value').reportValidity()))return;
   receipt=transactionSim(engine,parseInt(reg,16),key==='write'?parseInt(value,16):null,key==='freeze');
   watch=key==='write'?'WE#':'CMD6'
  }
 });
});
function openLogic(){
 $('verification').innerHTML=verifyTable();
 for(const [id,txt,pat] of [['reg',reg,'[01]?[0-9a-fA-F]'],['value',value,'[0-9a-fA-F]']]){
  const input=$(id);input.value=txt;input.pattern=pat;input.required=true;
  input.oninput=()=>{if(id==='reg')reg=input.value;else value=input.value};
 }
 showLogic();
}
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
