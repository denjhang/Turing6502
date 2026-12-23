import fs from 'node:fs'
import assert from 'node:assert/strict'
import {fileURLToPath} from 'node:url'
process.chdir(fileURLToPath(new URL('.',import.meta.url)))
const log=console.log
function verifyS(sh,e){
 let names={},pinmap={},lines=[],joins=new Set(),seen=new Set(),deg={},pinName={}
 function bind(k,n){if(names[k])assert.equal(names[k],n,k);names[k]=n}
 let inc=k=>deg[k]=(deg[k]||0)+1
 for(let q of sh){
  let f=q.split('~')
  if(f[0]=='LIB'&&!q.includes('frame_lib')){
   let u=q.match(/T~P~.*?comment~(.*?)~/)[1].split('.')[0];
   for(let pin of q.split('#@$').filter(a=>a.startsWith('P~'))){
    let a=pin.split('^^'),p=u+'-'+a[0].split('~')[3],k=a[1].replace('~',',')
    assert(!pinmap[p]);pinmap[p]=k;pinName[p]=a[3].split('~')[4];inc(k)
   }
  }
  if(f[0]=='F'){let a=q.split('^^'),k=a[1].replace('~',',');bind(k,a[2].split('~')[0]);inc(k)}
  if(f[0]=='O'){let k=f.slice(1,3).join(',');bind(k,'NC');inc(k);assert(q.includes('#33cc33'))}
  if(f[0]=='J'){let k=f.slice(1,3).join(',');assert(!joins.has(k));joins.add(k)}
  if(f[0]=='W'){let a=f[1].split(' '),k=a.slice(0,2).join(','),j=a.slice(-2).join(',');lines.push([k,j]);inc(k);inc(j)}
 }
 for(let i=0;i<3;i++)bind(pinmap['R'+(8+i)+'-1'],'TAP'+(2-i))
 for(let t=0;t<10;t++)for(let [k,j] of lines){if(names[k])bind(j,names[k]);if(names[j])bind(k,names[j])}
 for(let [k,n] of Object.entries(deg)){assert(n>1,'open '+k);if(n>=3)assert(joins.has(k),'missing J '+k)}
 for(let k of joins)assert(deg[k]>=3,'extra J '+k)
 assert.deepEqual(Object.keys(pinmap).sort(),Object.keys(e).sort())
 for(let [p,k] of Object.entries(pinmap))assert.equal(names[k],e[p],p+' at '+k)
 log(Object.keys(e).length+' pins, '+joins.size+' joins, NC '+Object.values(e).filter(a=>a=='NC').length)
 return pinName
}

function checkNet(file,expected){
 let net=fs.readFileSync(file,'utf8').replace(/\r/g,'')
 let seen={},taps={};
 for(let [,content] of net.matchAll(/\(\n([^)]*)\)/g)){
  let [n,...pins]=content.trim().split(/\s+/)
  for(let p of pins){
   if(expected[p]?.startsWith('TAP')){assert(!taps[n]||taps[n]===expected[p]);taps[n]=expected[p]}
  }
  for(let p of pins){assert(!seen[p],p);seen[p]=taps[n]||n}
 }
 assert.equal(new Set(Object.values(taps)).size,3)
 for(let [p,n] of Object.entries(expected))if(n==='NC')assert(!seen[p],p);else assert.equal(seen[p],n,p);
 assert.equal(Object.keys(seen).length,Object.keys(expected).length-7);
 log('Protel verified',Object.keys(seen).length)
}

let j=JSON.parse(fs.readFileSync('eda/015D.json','utf8').replace(/^\uFEFF/,''))
let e=JSON.parse(fs.readFileSync('expected.json','utf8'))
assert.equal(j.schematics.length,1)
let sh=j.schematics[0].dataStr.shape
let names=verifyS(sh,e)
checkNet('eda/015D.net',e)
const csv=v=>'"'+String(v).replaceAll('"','""')+'"'
fs.writeFileSync('pins.csv','\ufeff位号,脚号,原脚名,网络,同网其余端点\n'+Object.entries(e).map(([p,n])=>[...p.split('-'),names[p],n,n=='NC'?'':Object.keys(e).filter(z=>z!==p&&e[z]==n).join(' ')].map(csv).join(',')).join('\n')+'\n')
