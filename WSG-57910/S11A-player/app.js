'use strict';
const $=id=>document.getElementById(id), el=tag=>document.createElement(tag);
let waves=[], current='', path='', entries=[], list=[], state={}, cfg={wave:3,tail:0,decay:1,speed:1,volume:15,drums:false,calibrated:true};
let seeking=false, busy=false, reading=false, lastRead='', browseId=0, version=0;
const presets=[['Piano · Saw → Sine',3,0],['Sine',0,-1],['Triangle',1,-1],['Sawtooth',2,-1],['Square',4,-1],['Soft · Triangle → Sine',1,0]];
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
    const signature=[row?.[0],row?.[1],w,vol,clock].join(',');
    if(signature===previous)return;
    previous=signature;
    down?.classList.remove('down');down=vol?keys[row[0]]:null;down?.classList.add('down');
    find('.note').textContent=vol?name(row[0]):'—';
    find('.hz').textContent=vol?hz(row[1],clock)+' Hz':'— Hz';
    find('.wname').textContent=waves[w]||'—';
    const pulse=[0,0,0,0,20,10,5,15][w];
    find('path').setAttribute('d',['M0 10Q10 -8 20 10T40 10','M0 18L20 2L40 18','M0 18L38 2V18','M0 2L38 18V2'][w]||'M0 18V2H'+pulse+'V18H40');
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
    const tr=t.insertRow();[i,hex(k,5),hz(k,r.clockHz),p===null?'—':hex(p,5),w,v].forEach(x=>tr.insertCell().textContent=x);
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
  $('seek').disabled=!s.duration||s.file!==current||loading;
  if(!seeking){
    $('elapsed').textContent=time(s.position)+' / '+time(s.duration);
    $('seek').max=s.duration||1;$('seek').value=s.position;
  }
  const range=(a,b)=>a===b?String(a):a+'–'+b;
  const v=s.velocity;
  $('source').textContent=v?'Velocity '+range(v[0],v[1])+' → Attack '+range(v[2],v[3])+' · '+s.acks.toLocaleString()+' ACKs':'Auto velocity · 88 keys';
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
function patch(){
  displayClock(cfg.clockHz);
  $('preset').value=String(presets.findIndex(p=>p[1]===cfg.wave&&p[2]===cfg.tail));
  $('hint').textContent=(cfg.calibrated?'Calibrated':'Raw')+' · Peak '+cfg.volume+'/15  ·  Decay '+cfg.decay+'×  ·  Speed '+cfg.speed+'×';
  try{localStorage.setItem('s11dr2-tone',JSON.stringify(cfg))}catch{}
  channels.forEach((show,i)=>show(state.voices?.[i]));
}
function apply(next){
  const pos=(state.position||0)*cfg.speed/next.speed;
  cfg=next;patch();
  if(state.mode==='playing')play(current,pos);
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
$('read').onclick=async()=>{
  $('readError').textContent='';reading=true;$('read').disabled=true;
  try{await api('read',{clockHz:cfg.clockHz});render(await api('state'))}catch(e){$('readError').textContent=e.message}
  finally{reading=false;$('read').disabled=false}
};
document.querySelectorAll('.close').forEach(b=>b.onclick=()=>b.closest('dialog').close());
$('edit').onclick=()=>{
  for(const k of toneFields){
    if($(k).type==='checkbox')$(k).checked=cfg[k];else $(k).value=cfg[k];
    if($(k).type==='range'){
      $(k).oninput=()=>$(k).nextElementSibling.value=$(k).value+(k==='volume'?'/15':'×');
      $(k).oninput();
    }
  }
  $('settings').showModal();
};
$('patchForm').onsubmit=e=>{
  e.preventDefault();const next={clockHz:cfg.clockHz};
  for(const k of toneFields)next[k]=$(k).type==='checkbox'?$(k).checked:+$(k).value;
  $('settings').close();apply(next);
};
$('preset').onchange=()=>{
  const p=presets[+$('preset').value];
  if(p)apply({...cfg,wave:p[1],tail:p[2]});else $('edit').click();
};
const toneFields=Object.keys(cfg);
let rootName='';
async function init(){
  const info=await api('init');waves=['Sine','Triangle','Rising saw','Falling saw','Square','Pulse 25%','Pulse 12.5%','Pulse 37.5%'];rootName=info.root;
  board=info;
  for(const clock of board.clocks)$('clockHz').add(new Option(clock/1e6+' MHz',clock));
  $('tail').add(new Option('Keep attack waveform',-1));
  waves.forEach((w,i)=>['wave','tail'].forEach(id=>$(id).add(new Option(i+' · '+w,i))));
  presets.forEach((p,i)=>$('preset').add(new Option(p[0],i)));
  $('preset').add(new Option('Custom',-1));
  try{const saved=JSON.parse(localStorage.getItem('s11dr2-tone'));if(saved)Object.assign(cfg,saved)}catch{}
  state=await api('state');
  if(state.cfg&&state.mode!=='idle'){
    const savedClock=cfg.clockHz;
    Object.assign(cfg,state.cfg);
    if(state.mode==='paused'&&board.clocks.includes(savedClock))cfg.clockHz=savedClock;
  }
  if(!board.clocks.includes(cfg.clockHz))cfg.clockHz=board.defaultClock;
  let previous='';
  try{previous=sessionStorage.getItem('s11dr2-current')}catch{}
  current=state.file||previous||info.initial;
  patch();render(state);
  await browse(current.split('/').slice(0,-1).join('/'));
  poll();
}
init().catch(e=>error(e.message));
