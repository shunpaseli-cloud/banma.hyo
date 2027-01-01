// Read-only dump of production engine internals for 12/19 (copies inputs exactly as gen/predict.mjs prevday19).
import fs from 'node:fs/promises'
import path from 'node:path'
import {createHash} from 'node:crypto'
const W='/home/workdir/banma-hyo/validations/predictions_20261219_21'
const ROOT='/home/workdir/banma-hyo/validations/sel_pick_deploy_20261217/repo/frontend'
const OUT='/home/workdir/banma-hyo/validations/mismatch_20261219_audit/prod_features_1219.json'
const sha=v=>createHash('sha256').update(v).digest('hex')
const read=n=>fs.readFile(path.join(ROOT,'src/data',n))
const PROT={'learned_model.json':'e657cd397eccf5ca5b256d5ece69422b7fe0cffd8cb595663e4bf475ee403893','learned_model_y_signals_p9.json':'5194e13b06009d7527f4bde7bffa3ec7765c66ada4b689f324290566e0851ca3','learned_model_rain.json':'470165d1cbf0e1b46c691ca1c75221e31ec5918b523de7555401effc8844255b'}
for(const n of Object.keys(PROT)){ if(sha(await read(n))!==PROT[n]) throw new Error('protected '+n)}
const base=JSON.parse(await read('races_from_pdf.json'))
const add=[]
for(const d of ['2026-12-19','2026-12-20','2026-12-21']) add.push(...JSON.parse(await fs.readFile(`${W}/cards/races_entries_${d}.json`)))
const bands=JSON.parse(await fs.readFile(`${W}/band/bands_final.json`))
for(const r of add){ const b=bands[r.race_date]; if(b && b.yhat!=null) r.band_prevday=b }
const races=[...base,...add]
const raw=JSON.parse(await fs.readFile(`${W}/gen/weather_1219_prevday.json`))
const memory=new Map();globalThis.localStorage={getItem:k=>memory.get(k)??null,setItem:(k,v)=>memory.set(k,String(v)),removeItem:k=>memory.delete(k)}
const {createServer}=await import(ROOT+'/node_modules/vite/dist/node/index.js')
const server=await createServer({root:ROOT,logLevel:'error',optimizeDeps:{noDiscovery:true,include:[]},server:{middlewareMode:true}})
const out={}
try{
 const {calculateRows}=await server.ssrLoadModule('/src/calculateSnapshot.js')
 const LS=await server.ssrLoadModule('/src/learnScore.js')
 const PF=await server.ssrLoadModule('/src/prevFinish.js')
 const LC=await server.ssrLoadModule('/src/learnCore.js')
 const YS=await server.ssrLoadModule('/src/ySignalsScore.js')
 const MO=await server.ssrLoadModule('/src/moisture.js')
 MO.setForecastDaily(raw.daily)
 const rows=calculateRows(races,raw,'2026-12-20T04:22:57+09:00')
 for(const race of races.filter(r=>r.race_date==='2026-12-19')){
  const row=rows.find(r=>r.race_id===race.race_id)
  const lp=LS.learnedPredict(race)
  const n=race.entries.length
  const hs=[]
  for(const e of race.entries){
   const hist=PF.priorFinishes(e.name, race.race_id, 1e9)
   const pv=PF.prevFinish(e.name, race.race_id)
   const h2=hist.map(x=>LC.histEntry(LC.finScore(x.finish,x.field), null, x.rid, x.sled_weight)).reverse()
   const ee={...e, body_weight: e.body_weight ?? pv?.body_weight}
   const x=LC.featureVec(ee, race.race_id, n, {jockeyCount:0, jockey:e.jockey, hist:h2, jockeyWins:[], isGrade:0})
   let ex=null
   try{ ex=YS.yExtraVec(e, race, {date:race.race_date, moist: lp?.moist, last5:x[17]}) }catch(err){ ex=String(err) }
   const p=row.predictions.find(p=>p.horse_id===e.horse_id)
   hs.push({u:e.umaban,name:e.name,body_card:e.body_weight,body_used:ee.body_weight??null,prev_rid:pv?.rid??null,hist_last:hist[0]?.rid??null,hist_n:hist.length,
     x29:x.map(v=>Number.isNaN(v)?null:v), extras:Array.isArray(ex)?ex.map(v=>Number.isNaN(v)?null:v):ex, score:p?.score, raw:p?.raw_finish_score, rank:p?.pred_rank, past_form:p?.past_form, horse_streak:p?.horse_streak})
  }
  out[race.race_id]={box:row.selection_meta.box_horses, method:row.selection_meta.box_method, reason:row.selection_meta.box_method_reason, lp_moist:lp?.moist, lp_model:lp?.model, y_signals:lp?.y_signals, track_moisture:race.track_moisture??null, band:race.band_prevday??null, horses:hs, feat:LC.FEATURE_NAMES}
 }
} finally { await server.close() }
for(const n of Object.keys(PROT)){ if(sha(await read(n))!==PROT[n]) throw new Error('protected after '+n)}
await fs.writeFile(OUT, JSON.stringify(out,null,1))
for(const [k,v] of Object.entries(out)) console.log(k, v.method, v.box.join(' '), 'moist',v.lp_moist, v.lp_model, 'ysig',v.y_signals)
