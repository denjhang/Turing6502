'use strict';
const $=id=>document.getElementById(id), el=tag=>document.createElement(tag);
let waves=[], current='', path='', entries=[], list=[], state={}, cfg={wave:0,tail:-1,decay:1,speed:1,volume:15,drums:false,calibrated:true};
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
function files({preservePosition=false}={}){
  const panel=$('files'),scroll=panel.scrollTop;
  const focused=preservePosition&&panel.contains(document.activeElement)?document.activeElement.dataset.path:null;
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
  if(preservePosition){
    panel.scrollTop=scroll;
    if(focused)Array.from(panel.children).find(b=>b.dataset.path===focused)?.focus({preventScroll:true});
  }else panel.querySelector('.current')?.scrollIntoView({block:'nearest'});
}
let folderPending=false;
async function browse(target,refresh=false){
  // A user navigation always supersedes a background check, never the reverse.
  if(refresh&&(document.hidden||folderPending))return;
  folderPending=true;
  const id=++browseId;
  try{
    const result=await api('folder?path='+encodeURIComponent(target));
    if(id!==browseId)return;
    if(refresh){
      if(result.length===entries.length&&result.every(([d,n],i)=>d===entries[i][0]&&n===entries[i][1]))return;
      entries=result;
      files({preservePosition:true});
      return;
    }
    path=target;entries=result;$('search').value='';$('crumb').replaceChildren();
    const parts=path?path.split('/'):[];
    [rootName,...parts].forEach((s,i)=>{
      const b=el('button');b.textContent=s;b.onclick=()=>browse(parts.slice(0,i).join('/'));
      if(i)$('crumb').append('›');$('crumb').append(b);
    });
    $('up').disabled=!path;$('root').disabled=!path;$('files').scrollTop=0;files();
  }catch(e){
    // Keep the last usable list on a transient scan failure and retry next time.
    if(id===browseId&&!refresh)error(e.message);
  }finally{
    if(id===browseId)folderPending=false;
  }
}
const refreshFolder=()=>browse(path,true);
const channels=['#62ebc0','#80baff','#ffc176','#cd9efa','#ff9089','#a9d973'].map((color,index)=>{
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
    const signature=[row?.[0],row?.[1],w,vol,clock,cfg.ymRom,cfg.pianoRom].join(',');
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
    pre.textContent=Array.from({length:6},(_,j)=>{
      const offset=j*6;
      const group=i=>(r.sramAddresses?'0x'+hex(r.sramAddresses[i],4):hex(r.addresses[i]))+'  '+data.slice(i,i+3).map(n=>hex(n)).join(' ');
      return group(offset)+'     '+group(offset+3);
    }).join('\n');
    $('registers').append(pre);
  }
}
function render(s){
  const previous=state;
  state=s;
  const running=s.mode==='playing',loading=s.mode==='loading';
  if($('settings').open){
    lockPlaybackSettings();
    if(previous.file!==s.file||previous.notes!==s.notes)preview();
  }
  $('clockHz').disabled=running||loading;
  $('pianoPriority').disabled=running||loading||busy;
  $('priorityLabel').title='Protect the top line and bass in dense piano chords. Pause to change.'+
    (s.omitted!=null?' Last allocation: '+s.omitted+' of '+s.notes+' attacks omitted.':'');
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
  $('session').textContent=(s.linked?'USB session open':'USB released')+(s.silent?' · Silent test':'');
  const timing=s.timing;
  $('runtime').textContent=[s.backend,
    timing?.mmcss?'MMCSS Pro Audio':null,
    timing?.isolated?(running?'CPU isolation active':'Last run isolated'):null,
    timing&&s.acks?'Max USB '+timing.maxRequestMs.toFixed(2)+' ms · ≥5 ms: '+timing.requestsOver5ms+
      ' · Max event delay '+timing.maxLateMs.toFixed(2)+' ms':null
  ].filter(Boolean).join(' · ');
  if(s.silent)$('status').textContent=running?'Silent hardware test':'Silent test mode';
  if($('error').textContent==='Connection lost. Restart the local player.')error('');
  $('seek').disabled=!s.duration||s.file!==current||loading;
  if(!seeking){
    $('elapsed').textContent=time(s.position)+' / '+time(s.duration);
    $('seek').max=s.duration||1;$('seek').value=s.position;
  }
  const stats=s.dynamics;
  const trio=a=>a.map(x=>+x.toFixed(2)).join(' / ');
  const targets=stats?.levelsByLift?.[cfg.lift]??stats?.levels;
  $('source').textContent=stats?'Velocity min / mean / max  '+trio(stats.raw)
    +(targets?' · Attack target '+trio(targets):'')+' · '+s.acks.toLocaleString()+' ACKs':'Auto velocity · 88 keys';
  $('songStats').textContent=stats?'Level after CC7 & CC11 (min / mean / max) · '+trio(stats.effective)
    +' · '+stats.count.toLocaleString()+' attacks':'Load a song to preview its dynamics.';
  $('songLevel').disabled=!stats;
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
$('pianoPriority').onchange=()=>{
  if(!busy&&!running())cfg.pianoPriority=$('pianoPriority').checked;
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
$('inspector').querySelector('.close').onclick=()=>$('inspector').close();
const standard=['Sine','Triangle','Rising saw','Falling saw','Square','Pulse 25%','Pulse 12.5%','Pulse 37.5%'];
let ymPaths=[];
const romKey=p=>p.pianoRom?'piano':p.ymRom?'ym':'standard';
const romFlags=key=>({ymRom:key!=='standard',pianoRom:key==='piano'});
const editorRom=()=>$('rom').value;
const romTables=key=>key==='piano'?board.inst16v3:board.inst16;
const stages=['Attack','Decay','Sustain','Release','Damp'];
const order=[4,0,1,2,3],rates=['ar','dr','sl','rr'],flags=['eg','sus','ksr','am'];
const colors=['#62ebc0','#80baff','#ffc176','#cd9efa','#fa968b'];
const emptyDraw=()=>[[15],[15],[15],[0],[0]];
// libvgm emu2413.c, melodic carrier only. WSG slots replace the FM operators.
// Name, AR, DR, SL, RR, EG, Inst16 slot, Standard slot, KR, AM
const carriers=[
  ['Violin',          7, 8,1,7,true,  9,2],
  ['Guitar',         15, 7,1,3,false,10,1],
  ['Acoustic Piano', 12, 4,2,3,false, 3,1],
  ['Flute',           6, 4,2,7,true,  8,0],
  ['Clarinet',        7, 6,2,8,true,  7,4],
  ['Oboe',            7, 1,1,8,true, 15,5],
  ['Trumpet',         8, 1,0,7,true,  2,2],
  ['Organ',           7, 0,0,7,true, 11,7],
  ['Horn',            6, 5,1,7,true,  1,1],
  ['Synthesizer',    15, 0,0,7,true,  4,4],
  ['Harpsichord',    14,15,0,4,false, 6,6],
  ['Vibraphone',     15, 8,1,2,false,13,0,false,true],
  ['Synth Bass',     15, 5,4,2,false, 2,2,true],
  ['Acoustic Bass',   9, 0,0,2,false,10,1],
  ['Electric Guitar',14, 4,1,3,false,12,5]
];
const piano=2;
function factory(key){
  const mod=key!=='standard';
  const make=(instrument,wave,env)=>({instrument,wave,tail:-1,volume:15,calibrated:true,decay:1,
    env:{waves:Array(5).fill(-1),...env}});
  const items=carriers.map(([name,ar,dr,sl,rr,eg,inst,standard,ksr=false,am=false])=>
    make(name,mod?inst:standard,{mode:'adsr',period:16.667,...board.egInit,ar,dr,sl,rr,eg,ksr,am}));
  // YM2163 St/Or/Cl/Pf/Hc. Sample the old E1/E3/E2/E0 shapes as editable
  // relative bars. E0 needs a longer update to fit its tail in 32 bars.
  if(mod){
    const draw=(name,wave,attack,decay,hold,release,period=20)=>
      make('YM2163 · '+name,wave,{mode:'draw',period,curves:[attack,decay,[hold],release,[0]]});
    const pluck=(name,wave)=>draw(name,wave,[15],
      Array.from({length:31},(_,i)=>Math.round(15*(i===0?2/3:(1260-40*(i+1))/2400))),
      0,[15,10,5],40);
    items.push(draw('Strings',2,[0,5,10,15],[15],15,[15,13,10,8,5,3]),
      draw('Organ',5,[15],[15],15,[0]),
      draw('Clarinet',7,[15],[13,10],8,[15,10,5]),
      pluck('Piano',3),pluck('Harpsichord',6));
    if(key==='piano'){
      items[piano].wave=8;
      items.find(p=>p.instrument==='Flute').wave=0;
    }else{
      // v2 has no dedicated acoustic slot. Keep the whole note in bank 0.
      items[piano].env.waves=[-1,-1,1,1,-1];
    }
  }
  items.push(make('Electric Piano',mod?14:0,{mode:'adsr',period:16.667,
    ...board.egInit,ar:14,dr:6,sl:1,rr:2,eg:false}));
  return items;
}
// Replace only the former factory piano slots. Other edits and copies keep
// their original indices except for the new EP before the custom patches.
function upgradePianos(saved){
  if(saved.pianoVersion===1)return;
  for(const [key,items] of Object.entries(saved.banks)){
    const ep=stock[key].length-1;
    items[piano]=stock[key][piano];
    if(key==='piano')items[ep]=stock[key][ep];
    else{
      items.splice(ep,0,stock[key][ep]);
      if(romKey(saved.cfg)===key&&saved.selected>=ep)saved.selected++;
    }
  }
}
const storage='s11dr3-eg-v3';
let curves,editing=0,previewTimer,originalPatch,deletedPatch;
let banks={},selected=piano,mode,previewId=0,drag=null,rootName='',patchVersion=0;
const stock={};
const running=()=>state.mode==='playing'||state.mode==='loading';
function patch(rebuild=true){
  cfg.lift??=0;
  $('lift').value=cfg.lift;
  $('liftValue').value=cfg.lift?'+'+cfg.lift:'0';
  displayClock(cfg.clockHz);
  $('pianoPriority').checked=cfg.pianoPriority!==false;
  const key=romKey(cfg),tables=romTables(key);
  if(rebuild)populateMenu(key,tables);
  $('preset').value=String(selected);
  $('hint').textContent=(cfg.env.mode==='draw'?'Draw':'ADSR · YM2413')+
    '  ·  '+cfg.env.period+' ms  ·  Peak '+cfg.volume+'/15'+(cfg.pianoRom?'  ·  Inst16 v3':cfg.ymRom?'  ·  Inst16 v2':'');
  try{localStorage.setItem(storage,JSON.stringify({banks,selected,cfg,pianoVersion:1}))}catch{error('Cannot save instruments in this browser.')}
  channels.forEach((show,i)=>show(state.voices?.[i]));
}
function populateMenu(key,tables){
  waves=cfg.ymRom?tables.map(w=>w.name):standard;
  ymPaths=tables.map(w=>w.levels.map((v,i)=>(i?'L':'M')+(40*i/31)+' '+(18-v*16/15)).join(' '));
  const menu=$('preset');
  menu.replaceChildren();
  let group;
  const ep=stock[key].length-1;
  const order=[piano,ep,...banks[key].map((_,i)=>i).filter(i=>i!==piano&&i!==ep)];
  order.forEach(i=>{
    const p=banks[key][i];
    const family=i===piano||i===ep?'Pianos':i>=stock[key].length?'Custom':i<carriers.length?'YM2413':'YM2163';
    if(group?.label!==family){
      group=el('optgroup');group.label=family;menu.append(group);
    }
    group.append(new Option(p.instrument,i));
  });
}
let sendPatch=Promise.resolve();
async function apply(next,index,rebuild=true){
  const id=++patchVersion;
  cfg=next;selected=index;error('');patch(rebuild);
  if(!running()&&!busy)return;
  try{
    sendPatch=sendPatch.catch(()=>{}).then(()=>id===patchVersion?api('instrument',{cfg:next}):undefined);
    await sendPatch;
  }
  catch(e){if(id===patchVersion)error(e.message)}
}
$('lift').oninput=()=>{
  apply({...cfg,lift:+$('lift').value},selected,false);
  if($('settings').open)preview();
  render(state);
};
$('preset').onchange=()=>{
  const i=+$('preset').value;
  apply({...cfg,...banks[romKey(cfg)][i]},i);
  if($('settings').open)edit(cfg);
};
for(let key=0;key<128;key++)$('key').add(new Option(name(key),key));
$('key').value='60';
for(const i of order){
  const row=el('div'),title=stages[i],rate=rates[i]?.toUpperCase();
  row.className='stage';row.style.setProperty('--stage',colors[i]);
  row.innerHTML='<button type="button" class="stageName" id="pick'+i+'">'+title+'</button>'+
    '<div><label id="rate'+i+'">'+(rate?'<span>'+rate+'</span><input type="number" required id="env'+i+'" aria-label="'+rate+'" min="0" max="15">':'Fixed rate 12')+'</label>'+
    '<label id="size'+i+'"><input id="len'+i+'" type="number" required min="1" max="32" aria-label="'+title+' bars"> bars</label></div>'+
    '<select id="stage'+i+'" aria-label="'+title+' waveform"></select>';
  $('stageRows').append(row);
  $('pick'+i).onclick=()=>{editing=i;drawBars()};
  $('len'+i).oninput=()=>{
    editing=i;
    const n=+$('len'+i).value;
    if(!$('len'+i).checkValidity())return;
    const row=curves[i];
    while(row.length<n)row.push(row.at(-1));
    row.length=n;
    drawBars();
  };
}
function waveMenus(values){
  const key=editorRom();
  const names=key==='standard'?standard:romTables(key).map(w=>w.name);
  ['wave',...stages.map((_,i)=>'stage'+i)].forEach((id,i)=>{
    const menu=$(id);
    menu.replaceChildren(...names.map((name,n)=>new Option(n+' · '+name,n)));
    if(i)menu.add(new Option('Base wave',-1),0);
    menu.value=values[i];
  });
  $('romHelp').textContent=key==='piano'?'Inst16 v3 · Acoustic Piano replaces Recorder in slot 8. Its volume curve is estimated.':
    key==='ym'?'Inst16 v2 · All 16 slots measured with R5 = 10 kΩ. Crossing banks changes phase direction.':'Standard · Measured curves for slots 0, 1, 2 and 4 only.';
}
function readEnv(){
  const e={mode,period:+$('period').value,waves:stages.map((_,i)=>+$('stage'+i).value)};
  // Keep both sets of edits when switching modes. The engine reads only the active one.
  e.curves=curves.map(row=>row.slice());
  rates.forEach((k,i)=>e[k]=+$('env'+i).value);
  flags.forEach(k=>e[k]=$(k).checked);
  e.ksl=+$('ksl').value;e.vol=+$('vol').value;
  return e;
}
function setMode(next){
  mode=next;drag=null;
  const draw=mode==='draw';
  for(const btn of document.querySelectorAll('[data-mode]'))btn.setAttribute('aria-pressed',btn.dataset.mode===mode);
  $('adsrPanel').hidden=draw;$('drawPanel').hidden=!draw;
  for(const input of $('adsrPanel').querySelectorAll('input,select'))input.disabled=draw;
  for(const i of order){
    $('pick'+i).disabled=draw===false;
    $('pick'+i).setAttribute('aria-pressed',draw&&editing===i);
    $('rate'+i).hidden=draw;$('size'+i).hidden=!draw;
    if(i<4)$('env'+i).disabled=draw;
    $('len'+i).disabled=!draw;
  }
  $('units').textContent=draw?'Length':'Parameter';
  if(draw)drawBars();
  preview();
}
function drawBars(index){
  for(const i of order)$('pick'+i).setAttribute('aria-pressed',editing===i);
  const row=curves[editing],width=512/row.length;
  $('bars').innerHTML=row.map((v,i)=>'<rect x="'+(i*width+1)+'" width="'+(width-2)+'" y="'+(118-v*7.8)+'" height="'+(2+v*7.8)+'" rx="2" fill="'+(i===index?'#fff':v?colors[editing]:'#677684')+'"/>').join('');
  $('barLabel').textContent=stages[editing];
  $('barValue').textContent=index==null?(row.length*+$('period').value).toFixed(1)+' ms':'Bar '+(index+1)+' · '+row[index]+'/15';
  $('help').textContent='Pick a stage and drag its bars. One bar lasts one update. '+[
    'Bars scale each note’s attack level.','Decay scales each note’s peak.','The last bar holds until key off.',
    'Release scales the level at key off, then ends in silence.','Damp scales the previous level. A single zero starts the next attack immediately.'
  ][editing];
}
function preview(){
  clearTimeout(previewTimer);
  const id=++previewId;
  for(const k of ['volume','speed'])$(k).nextElementSibling.value=$(k).value+(k==='volume'?'/15':'×');
  if(mode==='draw')drawBars(drag?.i);
  if(!$('patchForm').checkValidity())return;
  const env=readEnv(),gate=+$('gate').value,key=+$('key').value,retrigger=$('retrigger').checked;
  if(mode==='adsr'){
    $('help').textContent='Before board mapping: SL −'+(env.sl*3)+' dB · VOL −'+(env.vol*3)+' dB. '+
      (env.eg?'Sustain holds. ':'Sustain falls at RR. ')+'Key off uses rate '+(env.sus?5:env.eg?env.rr:7)+
      '. Update controls writes. Rates follow the YM2413 clock.';
  }
  previewTimer=setTimeout(async()=>{
    try{
      const curve={volume:+$('volume').value,lift:cfg.lift,wave:+$('wave').value,...romFlags(editorRom()),calibrated:$('calibrated').checked};
      const data=await api('preview',{env,key,gate,retrigger,curve,position:$('songLevel').selectedIndex});
      if(id!==previewId)return;
      const end=Math.max(gate+50,data.at(-1)[0]),x=t=>512*t/end;
      let svg='',last=158,area='M0 158',target='M0 158';
      data.forEach(([t,v,stage,w,code,predicted],i)=>{
        const y=158-154*(predicted??v),right=x(data[i+1]?.[0]??end);
        svg+='<path d="M'+x(t)+' '+last+' V'+y+' H'+right+'" fill="none" stroke="'+colors[stage]+'" stroke-width="2"/>';
        target+=' V'+(158-154*v)+' H'+right;
        area+=' V'+y+' H'+right;
        last=y;
      });
      $('graph').innerHTML='<path d="'+area+' H512 V160 H0 Z" fill="#62ebc018"/>'+svg+
        '<path d="'+target+'" fill="none" stroke="#fff" stroke-width="1" stroke-dasharray="5 4"/>'+
        '<path d="M'+x(gate)+' 0V160" stroke="#abbac9" stroke-dasharray="4 4"/>';
      const stageMean=stage=>{
        let duration=0,total=0;
        data.forEach(([t,,s,,code],i)=>{
          if(s!==stage||t>=gate)return;
          const dt=Math.min(gate,data[i+1]?.[0]??gate)-t;
          duration+=dt;total+=dt*code;
        });
        return duration?(total/duration).toFixed(1):'–';
      };
      $('scale').textContent=name(key)+' · Peak '+data.reduce((m,r)=>Math.max(m,r[4]),0)+'/15 · D avg '+stageMean(1)+' · S avg '+stageMean(2)+' · '+Math.round(end)+' ms';
    }catch(e){if(id===previewId)$('scale').textContent=e.message}
  },55);
}
function paint(e){
  const r=$('bars').getBoundingClientRect(),bars=curves[editing];
  const i=Math.max(0,Math.min(bars.length-1,Math.floor(bars.length*(e.clientX-r.left)/r.width)));
  const v=Math.max(0,Math.min(15,Math.round(15*(r.bottom-e.clientY)/r.height)));
  if(drag&&i!==drag.i)for(let j=Math.min(i,drag.i);j<=Math.max(i,drag.i);j++)
    bars[j]=Math.round(drag.v+(v-drag.v)*(j-drag.i)/(i-drag.i));
  if(drag?.i===i&&drag.v===v)return;
  bars[i]=v;drag={i,v};
  if(!paintFrame)paintFrame=requestAnimationFrame(flushPaint);
}
let paintFrame=0;
function flushPaint(){
  cancelAnimationFrame(paintFrame);paintFrame=0;
  liveEdit();
}
$('bars').onpointerdown=e=>{
  if(mode!=='draw'||e.button!==0)return;
  e.preventDefault();$('bars').setPointerCapture(e.pointerId);paint(e);
};
$('bars').onpointermove=e=>{if(drag)paint(e)};
$('bars').onpointerup=e=>{if(drag){paint(e);drag=null;flushPaint()}};
$('bars').onlostpointercapture=()=>{if(drag){drag=null;flushPaint()}};
$('clearBars').onclick=()=>{curves[editing].fill(0);liveEdit()};
$('resetBars').onclick=()=>{
  const row=curves[editing];
  curves[editing]=row.map((_,i)=>Math.round(15*(editing===0?(i+1)/row.length:1-(i+1)/row.length)));
  liveEdit();
};
for(const b of document.querySelectorAll('[data-mode]'))b.onclick=()=>{setMode(b.dataset.mode);liveEdit()};
$('patchForm').oninput=e=>{
  if(e.target.id==='rom')return;
  if(e.target.closest('#previewInputs')){
    if(e.target.checkValidity()){
      const prefs={key:$('key').value,gate:$('gate').value,level:$('songLevel').selectedIndex,retrigger:$('retrigger').checked};
      try{localStorage.setItem(storage+'-preview',JSON.stringify(prefs))}catch{error('Cannot save preview settings.')}
    }
    preview();return;
  }
  liveEdit();
};
$('rom').onchange=()=>{
  const key=editorRom();
  if(!running()&&!busy&&key!==romKey(cfg))apply({...cfg,...romFlags(key),...banks[key][piano]},piano);
  edit(cfg);
};
function lockPlaybackSettings(){
  $('rom').disabled=true;
  for(const k of ['speed','drums'])$(k).disabled=running()||busy;
}
function edit(p){
  originalPatch=banks[romKey(p)][selected];
  cancelAnimationFrame(paintFrame);paintFrame=0;
  $('editStatus').textContent='';
  $('instrument').setCustomValidity('');
  $('settings').querySelector('.editorGrid').scrollTop=0;
  for(const k of ['instrument','volume','speed'])$(k).value=p[k];
  for(const k of ['calibrated','drums'])$(k).checked=p[k];
  lockPlaybackSettings();
  $('rom').value=romKey(p);
  const e={...board.egInit,...p.env};
  waveMenus([p.wave,...e.waves]);
  $('period').value=e.period;editing=0;
  curves=e.curves?.map(r=>r.slice())??emptyDraw();
  curves.forEach((row,i)=>$('len'+i).value=row.length);
  rates.forEach((k,i)=>$('env'+i).value=e[k]);
  flags.forEach(k=>$(k).checked=e[k]);
  $('vol').value=e.vol;$('ksl').value=e.ksl;
  const custom=romKey(p)===romKey(cfg)&&selected>=stock[romKey(p)].length;
  $('removePatch').hidden=!custom;
  $('undoDelete').hidden=deletedPatch?.key!==romKey(p);
  $('revert').textContent=custom?'Revert changes':'Reset preset';
  setMode(e.mode);
}
function toggleEditor(){
  const panel=$('settings');
  if(panel.open){
    if(paintFrame)flushPaint();
    panel.close();$('edit').focus({preventScroll:true});
  }else{
    edit(cfg);panel.show();
  }
  $('edit').setAttribute('aria-expanded',String(panel.open));
  $('edit').textContent=panel.open?'Show keyboards':'Edit instrument';
}
$('edit').onclick=toggleEditor;
$('settings').querySelector('.close').onclick=toggleEditor;
$('settings').onkeydown=e=>{if(e.key==='Escape'){e.preventDefault();toggleEditor()}};
$('removePatch').onclick=()=>{
  const key=romKey(cfg);
  if(selected<stock[key].length||editorRom()!==key)return;
  deletedPatch={key,index:selected,patch:banks[key].splice(selected,1)[0]};
  apply({...cfg,...banks[key][piano]},piano);edit(cfg);
};
$('undoDelete').onclick=()=>{
  if(!deletedPatch||deletedPatch.key!==romKey(cfg))return;
  const {key,index,patch:p}=deletedPatch;
  deletedPatch=null;
  p.instrument=uniqueName(key,p.instrument);
  banks[key].splice(index,0,p);
  apply({...cfg,...p},index);edit(cfg);
};
$('revert').onclick=()=>{
  const key=romKey(cfg),p=stock[key][selected]??originalPatch;
  banks[key][selected]=p;
  apply({...cfg,...p},selected);edit(cfg);
};
function uniqueName(key,stem){
  let instrument=stem;
  for(let n=2;banks[key].some(p=>p.instrument===instrument);n++)instrument=stem.slice(0,42)+' '+n;
  return instrument;
}
function createPatch(copy){
  const key=romKey(cfg),items=banks[key];
  const instrument=uniqueName(key,copy?cfg.instrument.slice(0,37)+' copy':'New instrument');
  const source=copy?items[selected]:stock[key][piano];
  const p={...structuredClone(source),instrument};
  items.push(p);
  apply({...cfg,...p},items.length-1);edit(cfg);
  $('instrument').focus();$('instrument').select();
}
function liveEdit(){
  const key=romKey(cfg),items=banks[key];
  const name=$('instrument').value.trim();
  const duplicate=items.some((p,j)=>j!==selected&&p.instrument===name)||
    stock[key].some((p,j)=>j!==selected&&p.instrument===name);
  $('instrument').setCustomValidity(duplicate?'Choose a unique name.':'');
  const invalid=$('patchForm').querySelector('input:invalid:not(#gate)');
  $('editStatus').textContent=invalid?(duplicate?'Choose a unique name.':'Check the highlighted field.'):'';
  if(invalid)return;
  const p={instrument:name,wave:+$('wave').value,tail:-1,volume:+$('volume').value,
    calibrated:$('calibrated').checked,decay:1,env:readEnv()};
  items[selected]=p;
  apply({...cfg,...p,speed:+$('speed').value,drums:$('drums').checked},selected,name!==cfg.instrument);
  preview();
}
$('patchForm').onsubmit=e=>e.preventDefault();
$('newPatch').onclick=()=>createPatch(false);
$('copy').onclick=()=>createPatch(true);
async function init(){
  board=await api('init');
  if(!board.egInit||board.voiceCount!==channels.length)throw Error('Restart the player to load the current envelope engine.');
  rootName=board.root;
  for(const clock of board.clocks)$('clockHz').add(new Option(clock/1e6+' MHz',clock));
  for(const key of ['standard','ym','piano']){
    stock[key]=factory(key);
    banks[key]=stock[key].slice();
  }
  state=await api('state');
  document.querySelector('header .version').textContent=state.board;
  try{
    const prefs=JSON.parse(localStorage.getItem(storage+'-preview'));
    if(prefs){
      $('key').value=prefs.key;$('gate').value=prefs.gate;
      $('songLevel').selectedIndex=prefs.level;$('retrigger').checked=prefs.retrigger;
    }
    const saved=JSON.parse(localStorage.getItem(storage)||localStorage.getItem('s11dr2-eg-v3'));
    if(saved){
      upgradePianos(saved);
      Object.assign(banks,saved.banks);selected=saved.selected;cfg=saved.cfg;
    }else{
      const old=JSON.parse(localStorage.getItem('s11dr2-eg-v2'))?.cfg||
        JSON.parse(localStorage.getItem('s11dr2-instruments-v1'))?.cfg||
        JSON.parse(localStorage.getItem('s11dr2-tone'))||state.cfg||{};
      for(const key of ['clockHz','speed','drums','ymRom','pianoRom'])if(key in old)cfg[key]=old[key];
    }
    localStorage.removeItem('s11dr2-eg-v2');
    localStorage.removeItem('s11dr2-instruments-v1');
    localStorage.removeItem('s11dr2-tone');
  }catch{}
  if(!cfg.pianoRom||!banks.piano[selected])selected=piano;
  cfg={...cfg,...romFlags('piano'),...banks.piano[selected]};
  if(state.cfg&&running()&&state.cfg.env?.waves?.length===5){
    const i=banks[romKey(state.cfg)].findIndex(p=>p.instrument===state.cfg.instrument);
    if(i>=0){selected=i;Object.assign(cfg,state.cfg)}
  }
  if(!board.clocks.includes(cfg.clockHz))cfg.clockHz=board.defaultClock;
  let previous='';
  try{previous=sessionStorage.getItem('s11dr2-current')}catch{}
  current=state.file||previous||board.initial;
  patch();render(state);
  await browse(current.split('/').slice(0,-1).join('/'));
  setInterval(refreshFolder,2000);
  document.addEventListener('visibilitychange',refreshFolder);
  window.addEventListener('focus',refreshFolder);
  poll();
}
init().catch(e=>error(e.message));
