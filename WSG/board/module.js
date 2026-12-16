// CJMCU FT232H USB-C. Original photo, component side, USB jack at bottom.
// X along breadboard columns. The GPIO pad row alignment anchors the transform.
function addFT(p){
 const z0=pos('A.b3').z-4;
 const X=v=>(925-v)/73.8-29,Z=u=>(u-334.5)/73.9+z0;
 const surface=2.47,thick=.62;
 const at=(u,v,h)=>V(X(v),surface+h,Z(u));
 const image='/*PHOTO*/';
 const skin=image ? new T.TextureLoader().load('data:image/png;base64,'+image,()=>render()) : null;
 if(skin){skin.colorSpace=T.SRGBColorSpace;skin.anisotropy=4}
 const photo=skin ? new T.MeshBasicMaterial({map:skin}) : mat('#592065');
 const purple=mat('#592065'),chrome=mat('#cacfd2'),black=mat('#171621'),gold=mat('#c59b42');
 function patch(u,v,r,b,h,c,skinned=true){
    const q=at((u+r)/2,(v+b)/2,h/2);
    let part=box(c,q,(b-v)/73.8,h,(r-u)/73.9);
    clickMesh(part,p.id);
    if(skinned && skin){
       const cover=new T.BufferGeometry();
       cover.setAttribute('position',new T.Float32BufferAttribute([X(b),surface+h+.008,Z(u),X(v),surface+h+.008,Z(u),X(v),surface+h+.008,Z(r),X(b),surface+h+.008,Z(r)],3));
       cover.setAttribute('uv',new T.Float32BufferAttribute([u/672,1-b/1135,u/672,1-v/1135,r/672,1-v/1135,r/672,1-b/1135],2));
       cover.setIndex([0,2,1,0,3,2]);world.add(new T.Mesh(cover,photo))
    }
    return part;
 }
 const x=X(1109),y=-Z(660),w=X(7)-x,d=-Z(10)-y,r=.95;
 const outline=new T.Shape();
 outline.moveTo(x+r,y);outline.lineTo(x+w-r,y);outline.quadraticCurveTo(x+w,y,x+w,y+r);
 outline.lineTo(x+w,y+d-r);outline.quadraticCurveTo(x+w,y+d,x+w-r,y+d);
 outline.lineTo(x+r,y+d);outline.quadraticCurveTo(x,y+d,x,y+d-r);
 outline.lineTo(x,y+r);outline.quadraticCurveTo(x,y,x+r,y);
 for(const u of [77,594])for(const v of [75,1036]){
   const h=new T.Path();h.absarc(X(v),-Z(u),.472,0,2*Math.PI,true);outline.holes.push(h);
   const ring=new T.Mesh(new T.RingGeometry(.472,.685,32),chrome);ring.rotation.x=-Math.PI/2;ring.position.copy(at(u,v,.011));world.add(ring)
 }
 const geom=new T.ExtrudeGeometry(outline,{depth:thick,bevelEnabled:false,curveSegments:18});
 const vert=geom.attributes.position,uv=geom.attributes.uv;
 for(let n=0;n<vert.count;n++){
   uv.setXY(n,((-vert.getY(n)-z0)*73.9+334.5)/672,1-(925-(vert.getX(n)+29)*73.8)/1135)
 }
 let body=new T.Mesh(geom,[photo,purple]);body.rotation.x=-Math.PI/2;body.position.y=surface-thick;world.add(body);clickMesh(body,p.id);
 // Two eleven-way headers and twenty-two through-hole pads.
 for(const row of ['b','h']){
    const q=pos('A.'+row+'8');
    box(black,V(q.x,1.24,q.z),10.94,1.06,.86);
    for(let i=3;i<=13;i++){
       const pt=pos('A.'+row+i);box(chrome,V(pt.x,1.31,pt.z),.24,2.83,.24);
       box(chrome,V(pt.x,surface+.03,pt.z),.299,.09,.299,cyl)
    }
 }
 patch(262,495,485,726,.51,black);
 for(let i=0;i<12;i++){
    const u=278+i*17,v=512+i*17;
    patch(u,478,u+7,496,.116,chrome,false);patch(u,726,u+7,744,.116,chrome,false);
    patch(246,v,262,v+7,.116,chrome,false);patch(485,v,501,v+7,.116,chrome,false);
 }
 patch(239,12,429,123,1.08,'#eee5cc');
 patch(267,88,402,123,1.14,black,false);
 for(let i=0;i<4;i++)patch(281+i*32,98,291+i*32,139,1.20,chrome,false);
 patch(236,234,429,340,.79,'#7b7574');patch(310,308,356,345,1.02,black);
 for(const [a,b,c,d] of [[144,152,183,218],[146,231,183,294],[447,103,519,165],[451,173,522,215],[445,260,512,318],[116,502,181,558],[175,635,210,698],[146,752,182,818],[202,749,236,826],[292,782,321,849],[425,769,457,847],[477,754,514,822],[112,360,175,395],[133,428,198,460]]){
   patch(a,b,c,d,.31,chrome)
 }
 // Raised USB-C shell, rolled sides, recessed dark opening and contact tongue.
 patch(220,926,442,1131,1.27,chrome);
 for(const u of [220,442])segment(at(u,922,.65),at(u,1131,.65),.245,chrome);
 box(black,at(331,1133,.65),.13,.93,2.94);
 box(chrome,at(331,1138,.65),.071,.21,2.39);
 for(let i=0;i<12;i++)box(gold,at(253+i*14,1141,.68),.039,.09,.09)
}
