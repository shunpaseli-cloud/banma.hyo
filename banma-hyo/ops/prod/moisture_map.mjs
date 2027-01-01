// 水分v2 ログから、指定日の各Rの有効値（stage2 があれば stage2、なければ stage1）を取り出す。app の effectiveV2Map と同じ規則。
// 使い方: node moisture_map.mjs --date 2027-01-02 [--log /workspace/banma-moisture-state/moisture_prediction_log.json] --out-v2 v2map.json --out-pct moisture.json
import fs from 'node:fs/promises'
import {createServer} from '/workspace/banma-hyo/app/frontend/node_modules/vite/dist/node/index.js'
const a=process.argv.slice(2),arg=(k,d=null)=>{const i=a.indexOf(k);return i<0?d:a[i+1]}
const date=arg('--date'),log=arg('--log','/workspace/banma-moisture-state/moisture_prediction_log.json')
const ids=new Set(Array.from({length:12},(_,i)=>date.replaceAll('-','')+'-R'+String(i+1).padStart(2,'0')))
const server=await createServer({root:'/workspace/banma-hyo/app/frontend',logLevel:'error',optimizeDeps:{noDiscovery:true,include:[]},server:{middlewareMode:true,hmr:false}})
try{
 const {effectiveV2Map}=await server.ssrLoadModule('/src/moistureV2.js')
 const m=effectiveV2Map(JSON.parse(await fs.readFile(log)),ids)
 const pct=Object.fromEntries(Object.entries(m).map(([k,v])=>[k,v.value]))
 if(arg('--out-v2'))await fs.writeFile(arg('--out-v2'),JSON.stringify(m,null,1)+'\n')
 if(arg('--out-pct'))await fs.writeFile(arg('--out-pct'),JSON.stringify(pct,null,1)+'\n')
 console.log(JSON.stringify({date,races:Object.keys(m).length,stages:[...new Set(Object.values(m).map(v=>v.stage))],values:pct}))
}finally{await server.close()}
