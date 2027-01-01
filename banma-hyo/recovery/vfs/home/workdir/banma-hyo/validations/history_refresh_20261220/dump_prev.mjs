import fs from 'node:fs/promises'
import path from 'node:path'
const W='/home/workdir/banma-hyo/validations/history_refresh_20261220'
const ROOT='/home/workdir/banma-hyo/validations/sel_pick_deploy_20261217/repo/frontend'
const read=n=>fs.readFile(path.join(ROOT,'src/data',n))
const races=JSON.parse(await read('races_from_pdf.json')).filter(r=>r.race_date==='2026-12-20'||r.race_date==='2026-12-21')
const memory=new Map();globalThis.localStorage={getItem:k=>memory.get(k)??null,setItem:(k,v)=>memory.set(k,String(v)),removeItem:k=>memory.delete(k)}
const {createServer}=await import(ROOT+'/node_modules/vite/dist/node/index.js')
const server=await createServer({root:ROOT,logLevel:'error',optimizeDeps:{noDiscovery:true,include:[]},server:{middlewareMode:true}})
const out={}
try{
 const PF=await server.ssrLoadModule('/src/prevFinish.js')
 const YS=await server.ssrLoadModule('/src/ySignalsScore.js')
 for(const race of races){
  out[race.race_id]=race.entries.map(e=>{
   const pv=PF.prevFinish(e.name,race.race_id)
   const ys=(YS.HIST.starts[e.name]||[]).filter(r=>r[0].slice(0,8)<race.race_id.slice(0,8))
   return {u:e.umaban,name:e.name,body_card:e.body_weight??null,prev_rid:pv?.rid??null,prev_bw:pv?.body_weight??null,y_last:ys.length?ys[ys.length-1][0]:null}
  })
 }
} finally { await server.close() }
await fs.writeFile(W+'/'+(process.env.OUT||'prev.json'),JSON.stringify(out,null,1))
