'use strict';
const $=id=>document.getElementById(id), el=tag=>document.createElement(tag);
let waves=[], current='', path='', entries=[], list=[], state={}, cfg={wave:3,tail:0,decay:1,speed:1,volume:15,drums:false};
let seeking=false, busy=false, reading=false, lastRead='', browseId=0, version=0;
const presets=[['钢琴 · 锯齿 → 正弦',3,0],['纯正弦',0,-1],['纯三角',1,-1],['纯锯齿',2,-1],['纯方波',4,-1],['柔和 · 三角 → 正弦',1,0]];
const time=x=>Math.floor(x/60).toString().padStart(2,'0')+':'+Math.floor(x%60).toString().padStart(2,'0');
const hex=(v,n=2)=>v.toString(16).toUpperCase().padStart(n,'0');
const names='C C♯ D D♯ E F F♯ G G♯ A A♯ B'.split(' ');
const name=k=>names[k%12]+(Math.floor(k/12)-1);
const hz=step=>(step*4000000/168/1048576).toFixed(2);
async function api(route,data){
  const res=await fetch('/'+route,data===undefined?{}:{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(data)});
  const body=await res.json();
  if(!res.ok)throw Error(body.error||'请求失败');
  return body;
}
function error(text){$('error').textContent=text;$('error').hidden=!text}
function showFile(){
  $('title').textContent=current?current.split('/').pop().replace(/(?:\.mp3)?\.(mid|kar|midi)$/i,''):'选择左侧 MIDI 播放';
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
  $('count').textContent=(visible.length-list.length)+' 个文件夹  ·  '+list.length+' 首 MIDI';
  $('prev').disabled=$('next').disabled=!list.length;
  if(!visible.length)$('files').textContent='当前目录没有匹配的曲目';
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
  a.innerHTML='<div class="line"><span class="ch">CH 0'+index+'</span><span class="note"></span><span class="hz"></span><span class="spacer"></span><svg viewBox="0 0 40 20" class="wave"><path/></svg><span class="wname"></span><span>音量</span><div class="level">'+'<i></i>'.repeat(15)+'</div><span class="vol"></span></div><div class="keys"></div>';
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
    const signature=[row?.[0],w,vol].join(',');
    if(signature===previous)return;
    previous=signature;
    down?.classList.remove('down');down=vol?keys[row[0]]:null;down?.classList.add('down');
    find('.note').textContent=vol?name(row[0]):'—';
    find('.hz').textContent=vol?hz(row[1])+' Hz':'— Hz';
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
  $('stamp').textContent=r.kind+' '+r.time+' · '+(r.same?'双读一致':'两次不一致');
  $('stamp').style.color=r.same?'var(--mint)':'#ffa57d';
  const t=el('table');
  t.innerHTML='<tr><th>声部</th><th>步长</th><th>相位</th><th>波号</th><th>音量</th></tr>';
  r.voices.forEach(([k,p,w,v],i)=>{
    const tr=t.insertRow();[i,hex(k,5),hex(p,5),w,v].forEach(x=>tr.insertCell().textContent=x);
  });
  $('registers').replaceChildren(t);
  for(const data of r.same?[r.raw]:[r.raw,r.second]){
    const pre=el('pre');
    pre.textContent=[0,8,16,24].map(i=>hex(i)+'   '+data.slice(i,i+8).map(n=>hex(n)).join('  ')).join('\n');
    $('registers').append(pre);
  }
}
function render(s){
  state=s;
  const running=s.mode==='playing',loading=s.mode==='loading';
  $('device').textContent='FT232H · 26  '+s.device;
  $('device').className=s.device==='在线'?'ok':'';
  $('status').textContent=s.error?'播放出错':({idle:s.position&&s.position>=s.duration?'曲终':'待播放',paused:'已暂停',loading:'准备中',playing:'实板演奏中'})[s.mode];
  $('play').textContent=running?'Ⅱ':'▶';
  $('play').title=running?'暂停':s.mode==='paused'?'继续':'播放';
  $('play').setAttribute('aria-label',$('play').title);
  $('play').disabled=loading||busy||!current;
  $('read').disabled=running||loading||reading||s.device!=='在线';
  $('seek').disabled=!s.duration||s.file!==current||loading;
  if(!seeking){
    $('elapsed').textContent=time(s.position)+' / '+time(s.duration);
    $('seek').max=s.duration||1;$('seek').value=s.position;
  }
  $('source').textContent=running?'下发值 · 按演奏进度显示':'下发值 · 88 键';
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
  }catch(e){$('device').textContent='服务离线';$('device').className='';error('本地服务已断开，请重新启动播放器')}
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
  $('preset').value=String(presets.findIndex(p=>p[1]===cfg.wave&&p[2]===cfg.tail));
  $('hint').textContent='起音 '+cfg.volume+'/15  ·  衰减 '+cfg.decay+'×  ·  速度 '+cfg.speed+'×';
  try{localStorage.setItem('s11a-tone',JSON.stringify(cfg))}catch{}
  channels.forEach((show,i)=>show(state.voices?.[i]));
}
function apply(next){
  const pos=(state.position||0)*cfg.speed/next.speed;
  cfg=next;patch();
  if(state.mode==='playing')play(current,pos);
}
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
  try{await api('read',{});render(await api('state'))}catch(e){$('readError').textContent=e.message}
  finally{reading=false;$('read').disabled=false}
};
document.querySelectorAll('.close').forEach(b=>b.onclick=()=>b.closest('dialog').close());
$('edit').onclick=()=>{
  for(const k of Object.keys(cfg)){
    if(k==='drums')$(k).checked=cfg[k];else $(k).value=cfg[k];
    if($(k).type==='range'){
      $(k).oninput=()=>$(k).nextElementSibling.value=$(k).value+(k==='volume'?'/15':'×');
      $(k).oninput();
    }
  }
  $('settings').showModal();
};
$('patchForm').onsubmit=e=>{
  e.preventDefault();const next={};
  for(const k of Object.keys(cfg))next[k]=k==='drums'?$(k).checked:+$(k).value;
  $('settings').close();apply(next);
};
$('preset').onchange=()=>{
  const p=presets[+$('preset').value];
  if(p)apply({...cfg,wave:p[1],tail:p[2]});else $('edit').click();
};
let rootName='';
async function init(){
  const info=await api('init');waves=info.waves;rootName=info.root;
  $('tail').add(new Option('保持起音波形',-1));
  waves.forEach((w,i)=>['wave','tail'].forEach(id=>$(id).add(new Option(i+' · '+w,i))));
  presets.forEach((p,i)=>$('preset').add(new Option(p[0],i)));
  $('preset').add(new Option('自定义',-1));
  try{const saved=JSON.parse(localStorage.getItem('s11a-tone'));if(saved)Object.assign(cfg,saved)}catch{}
  state=await api('state');
  if(state.cfg&&state.mode!=='idle')cfg=state.cfg;
  current=state.file||info.initial;
  patch();render(state);
  await browse(current.split('/').slice(0,-1).join('/'));
  poll();
}
init().catch(e=>error(e.message));
