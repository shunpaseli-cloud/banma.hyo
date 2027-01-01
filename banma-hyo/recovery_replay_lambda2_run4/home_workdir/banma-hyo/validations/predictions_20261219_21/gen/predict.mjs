// Generate 12/19-21 predictions with current production engine (SEL_PICK). Read-only on the repo.
import fs from 'node:fs/promises'
import path from 'node:path'
import {createHash} from 'node:crypto'
const W='/home/workdir/banma-hyo/validations/predictions_20261219_21'
const ROOT='/home/workdir/banma-hyo/validations/sel_pick_deploy_20261217/repo/frontend'
const [,, WFILE, OUT, MODE] = process.argv   // MODE: prevday19 | observed19
const sha=v=>createHash('sha256').update(v).digest('hex')
const stamp=()=>new Date().toLocaleString('sv-SE',{timeZone:'Asia/Tokyo'}).replace(' ','T')+'+09:00'
const read=n=>fs.readFile(path.join(ROOT,'src/data',n))
const PROT={'learned_model.json':'e657cd397eccf5ca5b256d5ece69422b7fe0cffd8cb595663e4bf475ee403893','learned_model_y_signals_p9.json':'5194e13b06009d7527f4bde7bffa3ec7765c66ada4b689f324290566e0851ca3','learned_model_rain.json':'470165d1cbf0e1b46c691ca1c75221e31ec5918b523de7555401effc8844255b'}
const before={}; for(const n of Object.keys(PROT)){before[n]=sha(await read(n)); if(before[n]!==PROT[n]) throw new Error('protected '+n)}
const base=JSON.parse(await read('races_from_pdf.json'))
const add=[]
for(const d of ['2026-12-19','2026-12-20','2026-12-21']) add.push(...JSON.parse(await fs.readFile(`${W}/cards/races_entries_${d}.json`)))
for(const r of add) for(const e of r.entries) if(e.body_weight!=null) throw new Error('body weight present')
const bands=JSON.parse(await fs.readFile(`${W}/band/bands_final.json`))
for(const r of add){ const b=bands[r.race_date]; if(b && b.yhat!=null) r.band_prevday=b }
const races=[...base,...add]
const raw=JSON.parse(await fs.readFile(WFILE))
const memory=new Map();globalThis.localStorage={getItem:k=>memory.get(k)??null,setItem:(k,v)=>memory.set(k,String(v)),removeItem:k=>memory.delete(k)}
const {createServer}=await import(ROOT+'/node_modules/vite/dist/node/index.js')
const server=await createServer({root:ROOT,logLevel:'error',optimizeDeps:{noDiscovery:true,include:[]},server:{middlewareMode:true}})
const NOW=stamp(); let rows
try{ const {calculateRows}=await server.ssrLoadModule('/src/calculateSnapshot.js'); rows=calculateRows(races,raw,NOW) } finally { await server.close() }
// replay check: existing saved rows reproduced?
const old=JSON.parse(await read('prediction_snapshot.json'))
const KEYS=['selection_meta','predictions','confidence','tickets','recommended']
const replay=[]
for(const o of old.races){ const n=rows.find(r=>r.race_id===o.race_id); const diff=KEYS.filter(k=>JSON.stringify(n?.[k])!==JSON.stringify(o[k])); if(diff.length) replay.push({id:o.race_id,diff, oldbox:o.selection_meta?.box_horses, newbox:n?.selection_meta?.box_horses}) }
const newRows=rows.filter(r=>r.race_date>='2026-12-19')
const after={}; for(const n of Object.keys(PROT)){after[n]=sha(await read(n)); if(after[n]!==PROT[n]) throw new Error('protected after '+n)}
await fs.writeFile(OUT, JSON.stringify({now:NOW, mode:MODE, weather_file:WFILE, protected_before:before, protected_after:after, replay_old_rows:old.races.length, replay_diffs:replay, rows:newRows},null,1))
for(const r of newRows){ const sm=r.selection_meta||{}; console.log(r.race_id, r.scheduled_start_at?.slice(11,16), r.prediction_status, r.snapshot_timing, sm.box_method, (sm.top3||[]).map(h=>h.umaban+h.name).join(' '), 'rec',r.recommended, 'moist', r.moisture?.model_selection_pct, 'band', sm.age4_classup_wet?.gate_moisture ?? '', sm.age4_elo_fallback?.reason||'', sm.age4_elo_version||'') }
console.log('replay diffs', replay.length, JSON.stringify(replay.slice(0,5)))
