'use strict';
const $=id=>document.getElementById(id), el=tag=>document.createElement(tag);
let waves=[], current='', path='', entries=[], list=[], state={}, cfg={wave:3,tail:0,decay:1,speed:1,volume:15,drums:false,calibrated:true};
let seeking=false, busy=false, reading=false, lastRead='', browseId=0, version=0;
const time=x=>Math.floor(x/60).toString().padStart(2,'0')+':'+Math.floor(x%60).toString().padStart(2,'0');
const hex=(v,n=2)=>v.toString(16).toUpperCase().padStart(n,'0');
const names='C C♯ D D♯ E F F♯ G G♯ A A♯ B'.split(' ');
const name=k=>names[k%12]+(Math.floor(k/12)-1);
let board;
const hz=(step,clock)=>(step*clock/board.frameTicks/board.phaseMod).toFixed(2);
function displayClock(clock){
  $('clockHz').value=String(clock);
  $('sampleRate').textContent=(clock/board.frameTicks/1000).toFixed(3)+' kHz / voice';
}
// Translate only server messages. Preserve filenames and paths exactly as stored.
const labels = {
  '在线':'Connected','检测中':'Checking…','未连接':'Disconnected','占用中':'Busy','检测失败':'Detection failed',
  '停止时':'Stopped','曲终':'Track end','手动':'Manual',
  '曲库路径错误':'Invalid library path','仅可浏览 MIDI 曲库':'Choose a folder in the MIDI library',
  '参数超出范围':'Setting out of range','无效的波形或音量':'Invalid waveform or volume',
  '演奏中禁止停扫读回':'Pause or stop playback before reading the registers.',
  '未知操作':'Unknown command','请选择 MIDI 文件':'Select a MIDI file','时间超出范围':'Position out of range',
  '等待 USB 收尾，请稍后再试':'Waiting for USB transfers to finish. Try again shortly.',
  '实板校验未通过，请检查连接':'Hardware verification failed. Check the connection.',
  '请求长度无效':'Invalid request length','设备访问失败':'Device access failed',
  '请使用正常模式 Python，硬件校验不能关闭':'Run Python without optimization to enable hardware checks.',
  '位置 26 的 FT232H 未连接或被占用':'FT232H at location 26 is disconnected or busy.',
  'USB 写入不完整':'Incomplete USB write','USB 回读超时':'USB read timed out',
  'MPSSE 同步失败':'MPSSE synchronization failed','MIDI 超过 16 MiB':'MIDI file exceeds 16 MiB',
  '仅支持按拍计时的 MIDI 0 / 1':'Only beat-based MIDI files of type 0 or 1 are supported.',
  '曲目超过 3 小时或 25 万个音符':'Track exceeds 3 hours or 250,000 notes.',
  '没有可播放的音符，可尝试开启第 10 轨鼓声':'No playable notes. Try enabling MIDI channel 10.',
  '无效的时间序列':'Invalid event timing','FT232H 运行状态异常':'Unexpected FT232H status'
};
function message(s){
  if(Object.hasOwn(labels,s))return labels[s];
  return /[\u3400-\u9fff]/.test(s)?'Operation failed. Check the MIDI file and device connection.':s;
}
async function api(route,data){
  const res=await fetch('/'+route,data===undefined?{}:{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(data)});
  const body=await res.json();
  if(!res.ok)throw Error(message(body.error||'Request failed'));
  if(route==='state'){
    body.device=message(body.device);
    if(body.read)body.read.kind=message(body.read.kind);
    if(body.error)body.error=message(body.error);
  }
  return body;
}
function error(text){$('error').textContent=text;$('error').hidden=!text}
function showFile(){
  try{if(current)sessionStorage.setItem('s11dr2-current',current)}catch{}
  $('title').textContent=current?current.split('/').pop().replace(/(?:\.mp3)?\.(mid|kar|midi)$/i,''):'Select a MIDI file to play';
  $('title').title=current;
  for(const item of $('files').children)item.classList.toggle('current',item.dataset.path===current);
}
function files(){
  const filter=$('search').value.trim().toLowerCase();
  const visible=entries.filter(([d,n])=>n.toLowerCase().includes(filter));
  $('files').replaceChildren();list=[];
  for(const [dir,label] of visible){
    const full=(path?path+'/':'')+label;
    const btn=el('button'),text=el('span');
    btn.title=label;btn.dataset.path=full;btn.setAttribute('aria-label',label);
    // Keep movement numbers visible in folders with a long common artist prefix.
    const stem=label.replace(/(?:\.mp3)?\.(mid|kar|midi)$/i,'');
    text.textContent=dir?label:stem.length>54?stem.slice(0,17)+'… '+stem.slice(-36):stem;
    btn.className=dir?'folder':'song';
    btn.innerHTML='<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linejoin="round">'+(dir?'<path d="M2 5h8l2 3h10v12H2z"/>':'<path d="M9 17V6l11-3v12M9 10l11-3"/><ellipse cx="6" cy="18" rx="3" ry="2.5"/><ellipse cx="17" cy="16" rx="3" ry="2.5"/>')+'</svg>';
    btn.append(text);$('files').append(btn);
    if(!dir)list.push(full);
    btn.onclick=()=>dir?browse(full):play(full);
  }
  const folders=visible.length-list.length;
  $('count').textContent=folders+' folder'+(folders===1?'':'s')+' · '+list.length+' MIDI file'+(list.length===1?'':'s');
  $('prev').disabled=$('next').disabled=!list.length;
  if(!visible.length)$('files').textContent='No matching files or folders';
  showFile();
  $('files').querySelector('.current')?.scrollIntoView({block:'nearest'});
}
async function browse(target){
  const id=++browseId;
  try{
    const result=await api('folder?path='+encodeURIComponent(target));
    if(id!==browseId)return;
    path=target;entries=result;$('search').value='';$('crumb').replaceChildren();
    const parts=path?path.split('/'):[];
    [rootName,...parts].forEach((s,i)=>{
      const b=el('button');b.textContent=s;b.onclick=()=>browse(parts.slice(0,i).join('/'));
      if(i)$('crumb').append('›');$('crumb').append(b);
    });
    $('up').disabled=!path;$('root').disabled=!path;$('files').scrollTop=0;files();
  }catch(e){error(e.message)}
}
const channels=['#62ebc0','#80baff','#ffc176','#cd9efa'].map((color,index)=>{
  const a=el('article');a.style.setProperty('--ch',color);
  a.innerHTML='<div class="line"><span class="ch">CH 0'+index+'</span><span class="note"></span><span class="hz"></span><span class="spacer"></span><svg viewBox="0 0 40 20" class="wave"><path/></svg><span class="wname"></span><span>Volume</span><div class="level">'+'<i></i>'.repeat(15)+'</div><span class="vol"></span></div><div class="keys"></div>';
  const find=s=>a.querySelector(s);
  $('voices').append(a);
  let white=0,keys={},down=null,previous='';
  for(let k=21;k<=108;k++){
    let key=el('i'),black=[1,3,6,8,10].includes(k%12);
    key.className=black?'black':'white';
    key.style.width=black?'1.24%':'calc(100% / 52 - 1px)';
    key.style.left=((white-(black?.33:0))*100/52)+'%';
    key.title=name(k);
    if(k%12===0)key.textContent=name(k);
    if(!black)white++;
    keys[k]=key;find('.keys').append(key);
  }
  return row=>{
    const packed=row?.[2]||0,vol=packed&15,w=vol?packed>>4:cfg.wave;
    const clock=state.cfg?.clockHz??cfg.clockHz;
    const signature=[row?.[0],row?.[1],w,vol,clock,cfg.ymRom].join(',');
    if(signature===previous)return;
    previous=signature;
    down?.classList.remove('down');down=vol?keys[row[0]]:null;down?.classList.add('down');
    find('.note').textContent=vol?name(row[0]):'—';
    find('.hz').textContent=vol?hz(row[1],clock)+' Hz':'— Hz';
    find('.wname').textContent=waves[w]||'—';
    const pulse=[0,0,0,0,20,10,5,15][w];
    find('path').setAttribute('d',(cfg.ymRom&&ymPaths[w])||['M0 10Q10 -8 20 10T40 10','M0 18L20 2L40 18','M0 18L38 2V18','M0 2L38 18V2'][w]||'M0 18V2H'+pulse+'V18H40');
    find('.vol').textContent=vol+'/15';
    Array.from(find('.level').children).forEach((bar,j)=>bar.classList.toggle('on',j<vol));
  };
});
function readback(r){
  if(!r||JSON.stringify(r)===lastRead)return;
  lastRead=JSON.stringify(r);
  $('stamp').textContent=r.kind+' '+r.time+' · '+(r.clockHz/1e6)+' MHz · '+(r.same?'Reads match':'Reads differ');
  $('stamp').style.color=r.same?'var(--mint)':'#ffa57d';
  const t=el('table');
  t.innerHTML='<tr><th>Voice</th><th>Step</th><th>Hz</th><th>Phase</th><th>Wave</th><th>Volume</th></tr>';
  r.voices.forEach(([k,p,w,v],i)=>{
    const reverse=cfg.ymRom&&k>=board.phaseMod/2;
    const tr=t.insertRow();[i,hex(k,5),hz(reverse?board.phaseMod-k:k,r.clockHz),p===null?'—':hex(p,5),reverse?w+8:w,v].forEach(x=>tr.insertCell().textContent=x);
  });
  $('registers').replaceChildren(t);
  for(const data of r.same?[r.raw]:[r.raw,r.second]){
    const pre=el('pre');
    pre.textContent=[0,8,16].map(i=>hex(i)+'   '+data.slice(i,i+8).map(n=>hex(n)).join('  ')).join('\n');
    $('registers').append(pre);
  }
}
function render(s){
  state=s;
  const running=s.mode==='playing',loading=s.mode==='loading';
  $('clockHz').disabled=running||loading;
  const clock=running||loading?s.cfg.clockHz:cfg.clockHz;
  if(+$('clockHz').value!==clock)displayClock(clock);
  $('device').textContent='FT232H · 26  '+s.device;
  $('device').className=s.device==='Connected'?'ok':'';
  $('status').textContent=s.error?'Playback error':({idle:s.position&&s.position>=s.duration?'Finished':'Ready',paused:'Paused',loading:'Loading…',playing:'Playing on hardware'})[s.mode];
  $('play').textContent=running?'Ⅱ':'▶';
  $('play').title=running?'Pause':s.mode==='paused'?'Resume':'Play';
  $('play').setAttribute('aria-label',$('play').title);
  $('play').disabled=loading||busy||!current;
  $('read').disabled=running||loading||reading||s.device!=='Connected';
  $('release').disabled=running||loading||reading||!s.linked;
  $('session').textContent=s.linked?'USB session open':'USB released';
  $('seek').disabled=!s.duration||s.file!==current||loading;
  if(!seeking){
    $('elapsed').textContent=time(s.position)+' / '+time(s.duration);
    $('seek').max=s.duration||1;$('seek').value=s.position;
  }
  const range=(a,b)=>a===b?String(a):a+'–'+b;
  const v=s.velocity;
  $('source').textContent=v?'Velocity '+range(v[0],v[1])+' → Peak '+range(v[2],v[3])+' · '+s.acks.toLocaleString()+' ACKs':'Auto velocity · 88 keys';
  channels.forEach((show,i)=>show(s.voices[i]));
  readback(s.read);
  if(s.error)error(s.error);
}
async function poll(){
  const id=version;
  try{
    const s=await api('state');
    if(id===version&&!busy){
      if(s.file&&s.file!==current){current=s.file;showFile()}
      render(s);
    }
  }catch(e){$('device').textContent='Server offline';$('device').className='';error('Connection lost. Restart the local player.')}
  setTimeout(poll,state.mode==='playing'||state.mode==='loading'?42:550);
}
async function action(op,data={}){
  if(busy)return;
  busy=true;version++;error('');
  try{await api(op,data);render(await api('state'))}
  catch(e){error(e.message)}
  finally{busy=false;$('play').disabled=!current}
}
function play(file,start=0){
  if(!file||busy)return;
  current=file;showFile();action('play',{file,cfg,start});
}
$('clockHz').onchange=()=>{
  if(busy||state.mode==='playing'||state.mode==='loading'){displayClock(state.cfg?.clockHz??cfg.clockHz);return}
  cfg.clockHz=+$('clockHz').value;
  patch();
};
$('play').onclick=()=>state.mode==='playing'?action('pause'):play(current,state.mode==='paused'?state.position:0);
$('stop').onclick=()=>action('stop');
$('seek').oninput=()=>{seeking=true;$('elapsed').textContent=time(+$('seek').value)+' / '+time(state.duration)};
$('seek').onchange=()=>{seeking=false;play(current,+$('seek').value)};
$('seek').onblur=()=>seeking=false;
$('prev').onclick=()=>play(list[(Math.max(list.indexOf(current),0)+list.length-1)%list.length]);
$('next').onclick=()=>play(list[(list.indexOf(current)+1)%list.length]);
$('search').oninput=files;$('up').onclick=()=>browse(path.split('/').slice(0,-1).join('/'));$('root').onclick=()=>browse('');
$('reg').onclick=()=>$('inspector').showModal();
$('release').onclick=()=>action('release');
$('read').onclick=async()=>{
  $('readError').textContent='';reading=true;$('read').disabled=true;
  try{await api('read',{clockHz:cfg.clockHz});render(await api('state'))}catch(e){$('readError').textContent=e.message}
  finally{reading=false;$('read').disabled=false}
};
document.querySelectorAll('.close').forEach(b=>b.onclick=()=>b.closest('dialog').close());
const standard=['Sine','Triangle','Rising saw','Falling saw','Square','Pulse 25%','Pulse 12.5%','Pulse 37.5%'];
let modified=[],ymPaths=[];
const ramp=()=>Array.from({length:32},(_,i)=>Math.round(15*(31-i)/31));
const envelope=(mode='piano',args={})=>({mode,period:16.667,attack:20,decay:250,sustain:8,release:160,
  bars:ramp(),waves:[-1,-1,-1,-1],ym:0,sus:false,...args});
const instrument=(name,wave,env= envelope(),tail=-1)=>({instrument:name,wave,tail,env,volume:15,calibrated:true,decay:1});
function factory(mod){
  if(mod)return [
    instrument('Grand Piano',3,envelope(),0),
    instrument('Recorder',8,envelope('adsr',{attack:36,decay:120,sustain:13,release:90})),
    instrument('Violin',9,envelope('adsr',{attack:85,decay:130,sustain:12,release:220})),
    instrument('Guitar',10,envelope('adsr',{attack:0,decay:920,sustain:2,release:125})),
    instrument('Pipe Organ',11,envelope('adsr',{attack:26,decay:100,sustain:15,release:140})),
    instrument('Accordion',12,envelope('adsr',{attack:47,decay:140,sustain:12,release:145})),
    instrument('Celesta',13,envelope('ym',{ym:0,sus:true})),
    instrument('Electric Piano',14,envelope('adsr',{attack:0,decay:460,sustain:4,release:230})),
    instrument('Oboe',15,envelope('adsr',{attack:40,decay:90,sustain:12,release:110})),
    ...[['Strings',2,1],['Organ',5,3],['Clarinet',7,2],['Piano',3,0],['Harpsichord',6,0]]
      .map(([name,wave,ym])=>instrument('YM2163 · '+name,wave,envelope('ym',{ym}))),
    instrument('Flute',0,envelope('ym',{ym:1})),instrument('Music Box',1,envelope('ym',{ym:0})),
    instrument('Chiptune Lead',4,envelope('ym',{ym:3}))
  ];
  const instruments=[
    instrument('Grand Piano',3,envelope(),0),
    instrument('Electric Piano',1,envelope('adsr',{attack:0,decay:370,sustain:3,release:210,waves:[-1,1,0,0]})),
    instrument('Flute',0,envelope('adsr',{attack:65,decay:90,sustain:13,release:100})),
    instrument('Violin',2,envelope('adsr',{attack:90,decay:180,sustain:11,release:200})),
    instrument('Clarinet',4,envelope('ym',{ym:2})),
    instrument('Pipe Organ',1,envelope('ym',{ym:3})),
    instrument('Music Box',0,envelope('ym',{ym:0,sus:true})),
    instrument('Harp',1,envelope('draw',{period:25}))];
  return instruments;
}
const stages=['Attack','Decay','Sustain','Release'],fields=['attack','decay','sustain','release'];
const colors=['#62ebc0','#80baff','#ffc176','#cd9efa'];
let banks={},selected=0,mode,bars,previewId=0,drag=null,rootName='',patchVersion=0;
const bank=mod=>banks[mod?'ym':'standard'];
const running=()=>state.mode==='playing'||state.mode==='loading';
function patch(){
  displayClock(cfg.clockHz);
  waves=cfg.ymRom?modified:standard;
  $('preset').replaceChildren(...bank(cfg.ymRom).map((p,i)=>new Option(p.instrument,i)));
  $('preset').value=String(selected);
  $('hint').textContent=({adsr:'ADSR',ym:'YM2163 · E'+cfg.env.ym,piano:'Piano',draw:'Drawn'})[cfg.env.mode]+
    '  ·  '+cfg.env.period+' ms  ·  Peak '+cfg.volume+'/15'+(cfg.ymRom?'  ·  Inst16 v2':'');
  try{localStorage.setItem('s11dr2-instruments-v1',JSON.stringify({banks,selected,cfg,revision:2}))}catch{error('Cannot save instruments in this browser.')}
  channels.forEach((show,i)=>show(state.voices?.[i]));
}
async function apply(next,index){
  const id=++patchVersion;
  cfg=next;selected=index;patch();error('');
  if(!running()&&!busy)return;
  try{await api('instrument',{cfg:next})}
  catch(e){if(id===patchVersion)error(e.message)}
}
$('preset').onchange=()=>{
  const i=+$('preset').value;
  apply({...cfg,...bank(cfg.ymRom)[i]},i);
};
for(const [i,k] of fields.entries()){
  const row=el('div');
  row.className='stage';row.style.setProperty('--stage',colors[i]);
  row.innerHTML='<b>'+stages[i]+'</b><label><input type="number" required id="env'+i+'" aria-label="'+stages[i]+'" min="0" max="'+(i===2?15:5000)+'">'+(i===2?'/ 15':'ms')+'</label><select id="stage'+i+'" aria-label="'+stages[i]+' waveform"></select>';
  $('adsrPanel').append(row);
}
const isMod=()=>$('rom').selectedIndex===1;
function waveMenus(values){
  const names=isMod()?modified:standard;
  ['wave','tail','stage0','stage1','stage2','stage3'].forEach((id,i)=>{
    const menu=$(id),value=values?values[i]:menu.value;
    menu.replaceChildren(...names.map((name,n)=>new Option(n+' · '+name,n)));
    if(i)menu.add(new Option(i===1?'Keep base wave':'Base wave',-1),0);
    menu.value=value;
  });
  $('romHelp').textContent=isMod()?'Requires Inst16 v2 in U4. Only slots 0, 1, 2 and 4 have measured curves. Crossing slots 7 / 8 changes phase direction.':'Match the installed U4. YM2163 envelopes work with either ROM. Stop playback to change ROM, speed or percussion.';
}
function readEnv(){
  const e=envelope(mode,{period:+$('period').value,bars:bars.slice(),ym:$('ym').selectedIndex,sus:$('sus').checked});
  fields.forEach((k,i)=>{e[k]=+$('env'+i).value;e.waves[i]=+$('stage'+i).value});
  if(mode==='draw')e.release=+$('drawRelease').value;
  return e;
}
function setMode(next){
  mode=next;
  for(const btn of document.querySelectorAll('[data-mode]')){
    const visible=btn.dataset.mode===mode;
    btn.setAttribute('aria-pressed',visible);
    const panel=$(btn.dataset.mode+'Panel');
    panel.hidden=!visible;
    for(const input of panel.querySelectorAll('input,select'))input.disabled=!visible;
  }
  $('tailRow').hidden=mode==='adsr';
  $('graph').classList.toggle('editable',mode==='draw');
  $('help').textContent={
    piano:'Natural decay from the first strike. The tail wave enters after 33–117 ms, depending on pitch and velocity.',
    adsr:'Each stage can use a different wave. Zero-length stages are skipped. Release starts at the current level on key-up.',
    draw:'Drag across 32 bars. Each bar lasts one update. The last level holds until key-up, then fades over the release time.',
    ym:'YM2163 envelope model · SUS extends release to 1.2 s. With E0 it allows the natural decay to finish.'
  }[mode];
  preview();
}
function drawBars(index){
  $('graph').innerHTML=bars.map((v,i)=>'<rect x="'+(i*16+1)+'" width="14" y="'+(158-v*10.4)+'" height="'+(2+v*10.4)+'" rx="2" fill="'+(i===index?'#ffc176':v?'#62ebc0':'#677684')+'"/>').join('');
  $('scale').textContent=(index==null?'32 steps':'Step '+(index+1)+' · Level '+bars[index]+'/15')+'  ·  '+(32*+$('period').value).toFixed(1)+' ms';
}
async function preview(){
  const id=++previewId;
  for(const k of ['volume','speed','decay'])$(k).nextElementSibling.value=$(k).value+(k==='volume'?'/15':'×');
  if(mode==='draw'){drawBars();return}
  if(!$('patchForm').checkValidity())return;
  const env=readEnv();
  try{
    const gate=mode==='adsr'?Math.max(600,env.attack+env.decay+150):600;
    const data=await api('preview',{env,decay:+$('decay').value});
    if(id!==previewId)return;
    const end=Math.max(gate+50,data.at(-1)[0]),x=t=>512*t/end;
    let svg='',last=158,area='M0 158';
    data.forEach(([t,v],i)=>{
      const stage=t>=gate?3:t<env.attack?0:t<env.attack+env.decay?1:2;
      const color=mode==='adsr'?colors[stage]:t>=600?colors[3]:colors[0];
      const y=158-154*Math.round(v*15)/15;
      svg+='<path d="M'+x(t)+' '+last+' V'+y+' H'+x(data[i+1]?.[0]??end)+'" fill="none" stroke="'+color+'" stroke-width="2"/>';
      area+=' H'+x(t)+' V'+y;
      last=y;
    });
    $('graph').innerHTML='<path d="'+area+' H512 V160 H0 Z" fill="#62ebc018"/>'+svg+
      '<path d="M'+x(gate)+' 0V160" stroke="#abbac9" stroke-dasharray="4 4"/>';
    $('scale').textContent='Key off at '+gate+' ms  ·  '+Math.round(end)+' ms';
  }catch(e){if(id===previewId)$('editStatus').textContent=e.message}
}
function paint(e){
  const r=$('graph').getBoundingClientRect();
  const i=Math.max(0,Math.min(31,Math.floor(32*(e.clientX-r.left)/r.width)));
  const v=Math.max(0,Math.min(15,Math.round(15*(r.bottom-e.clientY)/r.height)));
  if(drag&&i!==drag.i)for(let j=Math.min(i,drag.i);j<=Math.max(i,drag.i);j++)
    bars[j]=Math.round(drag.v+(v-drag.v)*(j-drag.i)/(i-drag.i));
  bars[i]=v;drag={i,v};drawBars(i);
}
$('graph').onpointerdown=e=>{
  if(mode!=='draw'||e.button!==0)return;
  e.preventDefault();$('graph').setPointerCapture(e.pointerId);paint(e);
};
$('graph').onpointermove=e=>{if(drag)paint(e)};
$('graph').onpointerup=e=>{if(drag)paint(e);drag=null};
$('graph').onlostpointercapture=()=>{drag=null};
$('clearBars').onclick=()=>{bars=Array(32).fill(0);drawBars()};
$('resetBars').onclick=()=>{bars=ramp();drawBars()};
for(const b of document.querySelectorAll('[data-mode]'))b.onclick=()=>setMode(b.dataset.mode);
$('patchForm').oninput=e=>{if(e.target.id!=='instrument')preview()};
$('rom').onchange=()=>{
  const mod=isMod();
  edit(mod===!!cfg.ymRom?cfg:{...cfg,ymRom:mod,...bank(mod)[0]});
};
function edit(p){
  $('editStatus').textContent='';
  for(const k of ['instrument','volume','speed','decay'])$(k).value=p[k];
  for(const k of ['calibrated','drums'])$(k).checked=p[k];
  for(const k of ['speed','drums','rom'])$(k).disabled=running();
  $('rom').selectedIndex=+!!p.ymRom;
  const e=p.env;
  waveMenus([p.wave,p.tail,...e.waves]);
  $('period').value=e.period;bars=e.bars.slice();$('drawRelease').value=e.release;
  fields.forEach((k,i)=>$('env'+i).value=e[k]);
  $('ym').selectedIndex=e.ym;$('sus').checked=e.sus;
  const custom=!!p.ymRom===!!cfg.ymRom&&selected>=factory(p.ymRom).length;
  $('removePatch').hidden=!custom;
  $('removePatch').textContent='Delete';
  $('revert').textContent=custom?'Revert changes':'Reset preset';
  setMode(e.mode);
}
$('edit').onclick=()=>{edit(cfg);$('settings').showModal()};
$('removePatch').onclick=()=>{
  if(selected<factory(cfg.ymRom).length||isMod()!==!!cfg.ymRom)return;
  if($('removePatch').textContent==='Delete'){$('removePatch').textContent='Confirm delete';return}
  bank(cfg.ymRom).splice(selected,1);
  $('settings').close();apply({...cfg,...bank(cfg.ymRom)[0]},0);
};
$('revert').onclick=()=>edit({...cfg,ymRom:isMod(),...factory(isMod())[isMod()===!!cfg.ymRom?selected:0]});
function save(copy){
  if(!$('patchForm').reportValidity())return;
  const mod=isMod(),items=bank(mod);
  let i=mod!==!!cfg.ymRom?0:selected;
  let name=$('instrument').value.trim();
  if(copy||i<0){
    i=items.length;
    const stem=name.slice(0,42);
    for(let n=2;items.some(p=>p.instrument===name);n++)name=stem+' '+n;
  }
  if(items.some((p,j)=>i!==j&&p.instrument===name)){$('editStatus').textContent='Choose a unique name.';return}
  if(running()&&(mod!==!!cfg.ymRom||+$('speed').value!==cfg.speed||$('drums').checked!==cfg.drums)){
    $('editStatus').textContent='Stop to change playback settings.';return;
  }
  const p={instrument:name,wave:+$('wave').value,tail:+$('tail').value,volume:+$('volume').value,
    calibrated:$('calibrated').checked,decay:+$('decay').value,env:readEnv()};
  items[i]=p;
  $('settings').close();
  apply({...p,ymRom:mod,clockHz:cfg.clockHz,speed:+$('speed').value,drums:$('drums').checked},i);
}
$('patchForm').onsubmit=e=>{e.preventDefault();save(false)};
$('copy').onclick=()=>save(true);
async function init(){
  board=await api('init');rootName=board.root;
  for(const clock of board.clocks)$('clockHz').add(new Option(clock/1e6+' MHz',clock));
  modified=board.inst16.map(w=>w.name);
  ymPaths=board.inst16.map(w=>w.levels.map((v,i)=>(i?'L':'M')+(40*i/31)+' '+(18-v*16/15)).join(' '));
  banks={standard:factory(false),ym:factory(true)};
  try{
    const saved=JSON.parse(localStorage.getItem('s11dr2-instruments-v1'));
    if(saved){banks=saved.banks;selected=saved.selected;cfg=saved.cfg;
      if(saved.revision!==2){banks.ym=factory(true);if(cfg.ymRom)selected=0}
    }
    else{
      const old=JSON.parse(localStorage.getItem('s11dr2-tone'));
      if(old){
        Object.assign(cfg,old);
        if(old.wave!==3||old.tail!==0){
          selected=banks.standard.length;
          banks.standard.push({...instrument('Previous instrument',old.wave),tail:old.tail,volume:old.volume,decay:old.decay,calibrated:old.calibrated});
        }else Object.assign(banks.standard[0],{volume:old.volume,decay:old.decay,calibrated:old.calibrated});
      }
    }
  }catch{}
  cfg={...cfg,...bank(cfg.ymRom)[selected]};
  state=await api('state');
  if(state.cfg&&state.mode!=='idle'){
    Object.assign(cfg,state.cfg);
    const i=bank(cfg.ymRom).findIndex(p=>p.instrument===cfg.instrument);
    if(i>=0)selected=i;
  }
  if(!board.clocks.includes(cfg.clockHz))cfg.clockHz=board.defaultClock;
  let previous='';
  try{previous=sessionStorage.getItem('s11dr2-current')}catch{}
  current=state.file||previous||board.initial;
  patch();render(state);
  await browse(current.split('/').slice(0,-1).join('/'));
  poll();
}
init().catch(e=>error(e.message));
