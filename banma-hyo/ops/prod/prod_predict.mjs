// ばん馬表 本番アプリスコア計算（復旧版 2027-01-01 再実装）。
// app/frontend の calculateRows（UI・CLIと同じ唯一の計算経路）を vite SSR で呼び、指定日の出走表からスコア・BOXを作る。
// 公開・src/data への書き込みはしない。出力は --out の下だけ。
// 使い方: node prod_predict.mjs --races races.json --weather weather_raw.json [--moisture-v2-map map.json | --moisture-v2-log log.json] --out DIR
import fs from 'node:fs/promises'
import path from 'node:path'
import {createHash} from 'node:crypto'
import {createServer} from '/workspace/banma-hyo/app/frontend/node_modules/vite/dist/node/index.js'
const APP='/workspace/banma-hyo/app/frontend'
const a=process.argv.slice(2),arg=(k,d=null)=>{const i=a.indexOf(k);return i<0?d:a[i+1]}
const sha=b=>createHash('sha256').update(b).digest('hex')
const stamp=()=>new Date().toLocaleString('sv-SE',{timeZone:'Asia/Tokyo'}).replace(' ','T')+'+09:00'
const races=JSON.parse(await fs.readFile(arg('--races'))),out=arg('--out')
const raw=JSON.parse(await fs.readFile(arg('--weather')))
const generated=arg('--generated')||stamp()
const PROTECTED=['learned_model.json','learned_model_y_signals_p9.json','learned_model_rain.json']
const before=Object.fromEntries(await Promise.all(PROTECTED.map(async n=>[n,sha(await fs.readFile(path.join(APP,'src/data',n)))])))
const memory=new Map();globalThis.localStorage={getItem:k=>memory.get(k)??null,setItem:(k,v)=>memory.set(k,String(v)),removeItem:k=>memory.delete(k)}
const server=await createServer({root:APP,logLevel:'error',optimizeDeps:{noDiscovery:true,include:[]},server:{middlewareMode:true,hmr:false,ws:false}})
let rows,v2=null
try{
 const {calculateRows}=await server.ssrLoadModule('/src/calculateSnapshot.js')
 if(arg('--moisture-v2-map'))v2=JSON.parse(await fs.readFile(arg('--moisture-v2-map')))
 else if(arg('--moisture-v2-log')){const {effectiveV2Map}=await server.ssrLoadModule('/src/moistureV2.js');v2=effectiveV2Map(JSON.parse(await fs.readFile(arg('--moisture-v2-log'))),new Set(races.map(r=>r.race_id)))}
 rows=v2?calculateRows(races,raw,generated,{moistureV2:v2}):calculateRows(races,raw,generated)
}finally{await server.close()}
const after=Object.fromEntries(await Promise.all(PROTECTED.map(async n=>[n,sha(await fs.readFile(path.join(APP,'src/data',n)))])))
for(const n of PROTECTED)if(before[n]!==after[n])throw new Error('Protected file changed: '+n)
await fs.mkdir(out,{recursive:true})
await fs.writeFile(path.join(out,'prod_rows.json'),JSON.stringify({generated,moisture_v2:v2,protected_sha256:after,rows},null,1)+'\n')
const box=rows.map(r=>({race_id:r.race_id,status:r.prediction_status,box:(r.tickets[0]||[]).join('-'),recommended:r.recommended,confidence:r.confidence,moist:r.model?.moist}))
await fs.writeFile(path.join(out,'prod_box.json'),JSON.stringify(box,null,1)+'\n')
console.log(JSON.stringify({out,races:rows.length,available:rows.filter(r=>r.prediction_status==='available').length,protected:after}))
