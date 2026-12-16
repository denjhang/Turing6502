const stage=$('stage'),canvas=$('view');
function viewer(){
const T=THREE,V=(x,y,z)=>new T.Vector3(x,y,z),pos=(h,y=0)=>V(holes[h][0]-32,y,holes[h][1]-baseZ);
const gl=new T.WebGLRenderer({canvas,antialias:true,alpha:true});
gl.setPixelRatio(Math.min(1.25,devicePixelRatio||1));
const world=new T.Scene(),cam=new T.OrthographicCamera(-1,1,1,-1,.1,720);
world.add(new T.HemisphereLight(0xf6fbff,0xc3cfdf,2.05));
const sun=new T.DirectionalLight(0xfff5e7,2.0);sun.position.set(-35,88,41);world.add(sun);
const fill=new T.DirectionalLight(0xaacaff,.8);fill.position.set(60,20,-42);world.add(fill);
const blocks=new T.BoxGeometry(1,1,1),cyl=new T.CylinderGeometry(1,1,1,10),metal='#9aa7b1';
let hittable=[],lineMeshes=[],chips={},labels=[],picks=[],pool=[],fields=[];
function mat(color){return new T.MeshLambertMaterial({color})}
function box(c,pt,w,h,l,shape=blocks){let m=new T.Mesh(shape,typeof c==='string'?mat(c):c);m.position.copy(pt);m.scale.set(w,h,l);world.add(m);return m}
function segment(a,b,r,c){let m=box(c,a.clone().lerp(b,.5),r,a.distanceTo(b),r,cyl);m.quaternion.setFromUnitVectors(V(0,1,0),b.clone().sub(a).normalize());return m}
function texture(w,l,fn){
 const c=document.createElement('canvas');c.width=w;c.height=l;const g=c.getContext('2d');fn(g);
 const tex=new T.CanvasTexture(c);tex.colorSpace=T.SRGBColorSpace;tex.anisotropy=1;
 return new T.MeshBasicMaterial({map:tex,transparent:true,depthWrite:true,alphaTest:.15})
}
function sticker(m,pt,w,d){
 let o=new T.Mesh(new T.PlaneGeometry(w,d),m);o.position.copy(pt);o.rotation.x=-Math.PI/2;world.add(o);return o
}
function text(g,s,x,y,sz,c,bold=true){
 g.textAlign='center';g.textBaseline='middle';g.fillStyle=c;g.font=(bold?'bold ':'')+sz+'px Consolas, monospace';g.fillText(s,x,y)
}
function boardTex(board){return texture(3072,1009,g=>{
 g.scale(48,48);
 const bg=g.createLinearGradient(0,0,0,21.02);
 for(const [v,c] of [[0,'#d4d5d0'],[.17,'#fffef4'],[.45,'#e6e5dc'],[.54,'#e3e3d9'],[.8,'#fbfcf6'],[1,'#d8d9d2']])bg.addColorStop(v,c);
 g.fillStyle=bg;g.fillRect(0,0,64,21.02);
 for(const y of [3.48,17.5]){g.fillStyle='#969e9d';g.fillRect(0,y,64,.07)}
 g.fillStyle='#999fa4';g.fillRect(0,10.03,64,.95);g.fillStyle='#717f85';g.fillRect(0,10.03,64,.17);
 for(let y of [0,17.52]){for(let [k,col] of [[.53,'#dd4547'],[2.96,'#296baf']]){
 g.fillStyle=col;g.fillRect(2,k,0,0);g.fillRect(2,k+y,60,.085);
 for(let x of [1,63])text(g,k<1?'+':'−',x,(k<1?1.18:2.24)+y,.81,col)
 }}
 for(let i=1;i<=63;i++){if(i%5===0||i===1||i===63)for(let y of [4.04,16.98])text(g,i,i,y,.53,'#465560')}
 const l='jihgfedcba'; for(let j=0;j<10;j++)for(let x of [.39,63.61])text(g,l[j].toUpperCase(),x,5.01+j+(j>4?2:0),.45,'#54616b');
 for(const [id,[x,y0]] of Object.entries(holes)){if(id[0]!==board)continue;const y=y0-offset*B.indexOf(board);
 g.fillStyle='#ffffff';g.fillRect(x-.32,y-.29,.64,.66);g.fillStyle='#a7b0af';g.fillRect(x-.3,y-.33,.6,.62);
 g.fillStyle='#38424a';g.fillRect(x-.202,y-.197,.404,.402);g.fillStyle='#171f27';g.fillRect(x-.145,y-.145,.29,.27);
 }
 text(g,'MB-102   /   '+board,31.8,10.55,.52,'#f1eee5');
})}
function tag(t,cls){let el=document.createElement('div');el.textContent=t;el.className=cls;stage.appendChild(el);return el}
for(let [i,b] of [...B].entries()){
 const z=i*offset+10.51-baseZ;
 box('#a8abac',V(0,-1.63,z),64,3.22,21.02);box('#475367',V(0,-3.26,z),63.8,.19,20.8);
 const surface=boardTex(b);surface.transparent=false;sticker(surface,V(0,0,z),64,21.02);
 labels.push([tag(b,'boardlabel'),V(-32.7,0,z)])
}
function clickMesh(o,id){o.userData.id=id;hittable.push(o)}
/*FT*/
function labelChip(p,w,d){
 const color=p.id==='U11'?'#b5f4c6':p.model.startsWith('SST')?'#8be3f5':p.id==='U5'?'#ffdb84':'#e1e6eb';
 return texture(800,Math.round(800*d/w),g=>{
 g.scale(800/w,800/w);
 const light=p.type==='osc';const ink=light?'#112e36':color;
 text(g,p.id,w*.51,d*.31,Math.min(.98,d*.30),ink);
 text(g,p.model,w*.516,d*.684,Math.min(.82,d*.225),ink);
 if(w>12)text(g,p.id==='U2'?'HOST':p.id==='U3'?'SEQ':p.id==='U5'?'SRAM':p.id==='U6'?'WRITE':'VOICE',w*.82,d*.30,.53,ink);
 g.fillStyle='#ffcb67';g.beginPath();g.arc(.52,d-.47,.18,0,7);g.fill();
 g.fillStyle=light?'#586670':'#020811';g.beginPath();g.arc(0,d/2,.48,0,7);g.fill();
 })
}
const audioObjects=[];
for(const p of parts){
 const start=world.children.length;
 const coords=p.pins.map(x=>pos(x[3])),a=coords[0],b=coords.at(-1),ctr=new T.Box3().setFromPoints(coords).getCenter(new T.Vector3());
 if(p.type==='module'){addFT(p)}else if(['dip','osc','pack'].includes(p.type)){
 const w=Math.max(...coords.map(v=>v.x))-a.x+.95,d=Math.abs(a.z-b.z)-.51;
 let body=box(p.type==='osc'?'#c4c8cc':'#222c39',V(ctr.x,1.22,ctr.z),w,1.48,d);
 clickMesh(body,p.id);chips[p.id]=body;
 box('#141b23',V(ctr.x,.49,ctr.z),w-.15,.32,d-.2);
 sticker(labelChip(p,w,d),V(ctr.x,1.98,ctr.z),w,d);
 for(let pt of coords){
    let s=Math.sign(ctr.z-pt.z);
    box(metal,V(pt.x,.45,pt.z),.39,.9,.13);box('#c4cacd',V(pt.x,.94,pt.z+s*.24),.4,.17,.56);
 }
 }else if(p.type==='port'){
 const o=box('#384051',V(a.x,.66,a.z),.84,1.32,.84);clickMesh(o,p.id);box('#ecca7a',V(a.x,1.63,a.z),.26,.72,.26);
 }else{
 const top=p.type==='res'?1.03:.88;
 const va=V(a.x,top,a.z),vb=V(b.x,top,b.z);
 segment(a,va,.07,metal);segment(b,vb,.07,metal);segment(va,vb,.07,metal);
 if(p.type==='res'){
    const f=t=>va.clone().lerp(vb,t);
    const body=segment(f(.14),f(.86),.33,'#dfb584');clickMesh(body,p.id);
    let bands={'2K2':[2,2,2],'3K3':[3,3,2],'10K':[1,0,3],'22K':[2,2,3],'100K':[1,0,4],'47K':[4,7,3],'4K7':[4,7,2],'1K':[1,0,2],'470':[4,7,1]}[p.model];
    const codes=['#131822','#74341c','#c93230','#ec9025','#f8d53d','#259957','#204fa0','#883db2'];
    [.24,.37,.5,.74].forEach((t,i)=>segment(f(t-.024),f(t+.024),.341,i===3?'#b08526':codes[bands[i]]))
 }else{
    let body=box('#d7822d',V(ctr.x,1.22,ctr.z),.48,1.18,1.42);clickMesh(body,p.id)
 }
 }
 if(p.audio)audioObjects.push(...world.children.slice(start));
}
// Batch static, non-interactive details. Keep all picking targets independent.
const selectable=new Set([...hittable,...audioObjects]);
for(const geometry of [blocks,cyl]){
 const list=world.children.filter(o=>o.geometry===geometry&&!selectable.has(o)&&o.material.isMeshLambertMaterial);
 if(!list.length)continue;
 const batch=new T.InstancedMesh(geometry,mat('#ffffff'),list.length);
 list.forEach((o,i)=>{o.updateMatrix();batch.setMatrixAt(i,o.matrix);batch.setColorAt(i,o.material.color);world.remove(o)});
 world.add(batch);
}
const orange=new T.MeshBasicMaterial({color:'#ffcf48'});
// Vertical stems, then a cubic arch whose controls are all above the board.
// The curve never dips below the endpoints or passes through the substrate.
function makeWire(w,i){
 const a=pos(w.a,.03),b=pos(w.b,.03),h=4.6+Math.min(7,a.distanceTo(b)*.08)+(i%5)*.23;
 const at=(pt,y)=>V(pt.x,y,pt.z);
 const line=new T.CubicBezierCurve3(at(a,2.6),at(a,h),at(b,h),at(b,2.6));
 const g=new T.TubeGeometry(line,16,.147,6,false);
 const color=mat(colors[w.kind]),m=new T.Mesh(g,color);
 const tips=[a,b].map(pt=>segment(pt,at(pt,2.65),.15,color));
 world.add(m);clickMesh(m,w.id);
 return {m,tips};
}
const visibleIds=new Set();
let dirty=false,yaw=.025,pitch=1.075,center=V(0,0,0),span=95,W=1,H=1;
function render(){
 const r=W/H,s=span/2;cam.left=-s*r;cam.right=s*r;cam.top=s;cam.bottom=-s;
 cam.position.copy(center).add(V(Math.sin(yaw)*Math.cos(pitch),Math.sin(pitch),Math.cos(yaw)*Math.cos(pitch)).multiplyScalar(195));
 cam.lookAt(center);cam.updateProjectionMatrix();cam.updateMatrixWorld();
 gl.render(world,cam);
 $('draws').textContent=gl.info.render.calls+' 次绘制';
 for(const [el,v] of labels.concat(picks)){
 const pt=v.clone().project(cam);
 el.style.left=(pt.x+1)*W/2+'px';el.style.top=(1-pt.y)*H/2-6+'px';
 }
}
function resize(){W=Math.max(1,stage.clientWidth);H=Math.max(1,stage.clientHeight);gl.setSize(W,H,false);frame()}
new ResizeObserver(resize).observe(stage);resize();
function mark(h,s){
 let m=new T.Mesh(new T.TorusGeometry(.49,.115,8,24),orange);
 m.rotation.x=-Math.PI/2;m.position.copy(pos(h,.26));world.add(m);pool.push(m);
 const v=pos(h,1.2);picks.push([tag(s,'tag'),v])
}
repaint=()=>{

 const shown=visibleWires();
 const ids=new Set(shown.map(w=>w.id));
 for(const o of audioObjects)o.visible=!digital;
 for(const id of visibleIds)if(!ids.has(id)){
    const {m,tips}=lineMeshes[id];m.visible=false;for(const t of tips)t.visible=false;
    visibleIds.delete(id);
 }
 for(const w of shown){
    const {m,tips}=lineMeshes[w.id]??=makeWire(w,+w.id.slice(1));
    visibleIds.add(w.id);m.visible=true;for(const t of tips)t.visible=true;
    const exact=w===chosen;
    m.material.color.set(exact?'#ffab13':colors[w.kind]);
    m.material.emissive.set(exact?'#804000':'#000000');
 }
 $('wireTotal').textContent='显示 '+shown.length+' 根';
 for(const m of pool){world.remove(m);m.geometry.dispose()}pool=[];picks.forEach(([e])=>e.remove());picks=[];
 for(const [id,m] of Object.entries(chips)){m.material.emissive.set((chosen?.id===id||chosen?.p?.id===id)?'#18594e':'#000000')}
 if(chosen?.a){mark(chosen.a,chosen.a);mark(chosen.b,chosen.b);
 if(distH(chosen.a,chosen.b)<6){picks[0][1].x-=1.3;picks[1][1].x+=1.3}}
 else if(chosen?.h)mark(chosen.h,chosen.h+' · '+chosen.s);
 else if(chosen?.pins)mark(chosen.pins[0][3],chosen.id+' · '+chosen.pins[0][3]);
 frame()
};
function distH(a,b){return pos(a).distanceTo(pos(b))}
reset=(b='',top=false)=>{
 yaw=Math.PI/2;pitch=top?Math.PI/2-.0001:1.155;center=V(0,0,b?B.indexOf(b)*offset+10.51-baseZ:0);
 span=Math.max(top?81:76,(b?31:96)*H/W);frame()
};
locate=z=>{
 const names=z.a?[z.a,z.b]:z.p?[z.h]:z.pins.map(x=>x[3]);
 const bounds=new T.Box3().setFromPoints(names.map(h=>pos(h))),size=bounds.getSize(new T.Vector3());
 center=bounds.getCenter(new T.Vector3());yaw=Math.PI/2;pitch=Math.PI/2-.0001;span=Math.max(z.id==='FT'?26:18,(size.z+10)*H/W,(size.x+9)*1.42);frame()
};
const ray=new T.Raycaster();
let drag=null;
function frame(){if(!dirty){dirty=true;requestAnimationFrame(()=>{dirty=false;render()})}}
function pan(x,y){center.x+=(-x*Math.cos(yaw)-y*Math.sin(yaw)/Math.sin(pitch))*span/H;center.z+=(x*Math.sin(yaw)-y*Math.cos(yaw)/Math.sin(pitch))*span/H}
canvas.oncontextmenu=e=>e.preventDefault();
canvas.onpointerdown=e=>{drag={x:e.clientX,y:e.clientY,d:0,p:e.button!==2};canvas.setPointerCapture(e.pointerId)};
canvas.onpointercancel=()=>{drag=null};
canvas.onpointermove=e=>{
 if(!drag)return;const dx=e.clientX-drag.x,dy=e.clientY-drag.y;drag.x=e.clientX;drag.y=e.clientY;drag.d+=Math.abs(dx)+Math.abs(dy);
 if(drag.p)pan(dx,dy);else{yaw-=dx*.009;pitch=Math.min(1.5707,Math.max(.17,pitch+dy*.009))}frame()
};
canvas.onpointerup=e=>{
 if(drag?.d<5&&e.button===0){
  ray.setFromCamera({x:e.offsetX/W*2-1,y:1-2*e.offsetY/H},cam);
  const hit=ray.intersectObjects(hittable.filter(o=>o.visible&&o.material.opacity>.10),false)[0];
  if(hit){const id=hit.object.userData.id;if(byId.get(id).pins)selectPart(id);else pick(id,true)}
  else {const v=ray.ray.intersectPlane(new T.Plane(V(0,1,0),0),new T.Vector3());
   if(v){const h=Object.keys(holes).find(id=>pos(id).distanceTo(v)<.45);
    if(h){const n=netAt[holes[h][2]];$('tip').textContent=h+'  ·  '+(n||'空孔')+'  ·  '+around(h);
    if(wireByHole[h]&&(!digital||!wireByHole[h].audio))pick(wireByHole[h].id,true);else if(n&&n!=='NC')focusNet(n)}
   }
  }
 }drag=null;
};
canvas.onwheel=e=>{e.preventDefault();const before=span;span=Math.max(4,Math.min(260,span*Math.exp(e.deltaY*.001)));let r=1-before/span;pan((e.offsetX-W/2)*r,(e.offsetY-H/2)*r);frame()};
repaint();if(chosen)locate(chosen);else reset("",true);window.sceneReady=true;
}
try{viewer()}catch(err){$('err').textContent='3D 需要启用 WebGL 2。请在 Edge 或 Chrome 中启用图形加速。可继续使用右侧逐孔接线表。'+err;console.error(err)}
