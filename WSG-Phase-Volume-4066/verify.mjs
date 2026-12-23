import fs from 'node:fs'
import assert from 'node:assert/strict'
import {fileURLToPath} from 'node:url'
process.chdir(fileURLToPath(new URL('.',import.meta.url)))
const expected=JSON.parse(fs.readFileSync('expected.json'));process.argv[3]='eda/4066.net'
const j=file=>JSON.parse(fs.readFileSync(file,'utf8').replace(/^\uFEFF/,''))
const page=j('eda/4066.json').schematics[0].dataStr
const s=page.shape
const con=new Map()
function add(k,v){if(con.has(k))assert.equal(con.get(k),v,k);con.set(k,v)}
for(const v of s){
 let a=v.split('^^'),h=a[0].split('~')
 if(h[0]==='F')add(a[1].replace('~',','),a[2].split('~')[0])
 if(h[0]==='O'){assert.match(h[4],/M .* L .* M .* L /);add(h.slice(1,3).join(','),'NC')}
}
for(let iter=0;iter<20;iter++)for(const v of s.filter(x=>x.startsWith('W~'))){
 let p=v.split('~')[1].split(' ').map(Number),k=[p.slice(0,2).join(','),p.slice(-2).join(',')]
 for(let i=0;i<2;i++)if(con.has(k[i]))add(k[1-i],con.get(k[i]))
}
let found={}
for(let lib of s.filter(t=>t.startsWith('LIB~')&&!t.includes('frame_lib'))){
 let parts=lib.split('#@$'),u=parts.find(x=>x.startsWith('T~P~')).split('~')[12].split('.')[0]
 for(let v of parts.filter(x=>x.startsWith('P~'))){
  let [h,xy]=v.split('^^'),k=u+'-'+h.split('~')[3],n=con.get(xy.replace('~',','))
  assert.equal(n,expected[k],k);assert(!(k in found));found[k]=n
 }
}
assert.deepEqual(found,expected)
console.log('JSON matched',Object.keys(found).length,'pins; NC',Object.keys(found).filter(k=>found[k]==='NC'))
if(process.argv[3]){
 let actual={}
 for(let m of fs.readFileSync(process.argv[3],'utf8').replace(/\r/g,'').matchAll(/\(\n([^)]*)\)/g)){
 let [n,...pins]=m[1].trim().split('\n').map(t=>t.trim())
 for(let pin of pins){assert(!(pin in actual));actual[pin]=n}
 }
 for(let [p,n] of Object.entries(expected))assert.equal(actual[p]??'NC',n,p)
 assert(Object.keys(actual).every(p=>p in expected))
 console.log('Protel matched',Object.keys(actual).length,'pins')
}
const hits=new Map(), dots=[]
function touch(xy){hits.set(xy,1+(hits.get(xy)||0))}
for(const t of s){
 let h=t.split('~')
 if(h[0]==='J')dots.push(h.slice(1,3).join(','))
 if(h[0]==='W'){
  const k=h[1].split(' ')
  touch(k.slice(0,2).join(',')); touch(k.slice(-2).join(','))
 }
 if(h[0]==='F')touch(t.split('^^')[1].replace('~',','))
 if(h[0]==='LIB')for(const p of t.split('#@$').filter(x=>x.startsWith('P~')))touch(p.split('^^')[1].replace('~',','))
}
assert.deepEqual(dots.sort(),Array.from(hits).filter(x=>x[1]>2).map(x=>x[0]).sort())
const r={}
for(const t of s.filter(x=>x.startsWith('LIB~')&&x.includes('R_0603_EU'))){
 const val=k=>t.split('#@$').find(x=>x.startsWith('T~'+k+'~')).split('~')[12]
 r[val('P')]=Number(val('N').replace('k',''))
}
const gains=Array.from({length:16},(_,i)=>[1,2,3,4].reduce((v,k)=>v+((i>>(k-1))&1)*r.R5/r['R'+k],0))
assert(gains.every((v,i)=>i===0?v===0:v>gains[i-1]&&v<1))
fs.writeFileSync('gain.csv','code,magnitude,dB_rel_15\n'+gains.map((g,i)=>[i,g.toFixed(6),i?(20*Math.log10(g/gains[15])).toFixed(3):'-inf'].join(',')).join('\n')+'\n')
console.log('J',dots.length,'nets',new Set(Object.values(expected).filter(x=>x!=='NC')).size,'gain',gains[15])

