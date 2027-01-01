import fs from 'node:fs'
const root='repo/frontend/src/data/'
const races=JSON.parse(fs.readFileSync(root+'races_from_pdf.json'))
const res=JSON.parse(fs.readFileSync(root+'results_from_pdf.json')).races
const snap=JSON.parse(fs.readFileSync(root+'prediction_snapshot.json')).races
const cards={}
for(const f of fs.readdirSync(root+'racecards')){const c=JSON.parse(fs.readFileSync(root+'racecards/'+f));for(const rc of c.races||[])cards[rc.race_id]=rc}
const past={}
for(const f of fs.readdirSync(root+'past')){const c=JSON.parse(fs.readFileSync(root+'past/'+f));for(const rc of (Array.isArray(c)?c:c.races||[]))past[rc.race_id]=rc}
const fmt=d=>`${+d.slice(4,6)}月${+d.slice(6,8)}日`
const only=process.argv.slice(2).map(Number)
for(const race of races.filter(r=>r.race_date==='2026-12-28'&&(!only.length||only.includes(r.race_no)))){
 const s=snap.find(x=>x.race_id===race.race_id)
 console.log(`\n######## ${race.race_id} ${race.name} 水分${race.track_moisture} ${s.recommended?'推奨':'見送り'} conf=${s.confidence} method=${s.selection_meta.box_method} axis=${s.selection_meta.axis?.umaban}${s.selection_meta.axis?.name}`)
 console.log('BOX top3:', s.selection_meta.top3.map(h=>`${h.umaban}${h.name} sc${h.score} pf${h.past_form}`).join(' | '))
 const preds=[...s.predictions].sort((a,b)=>a.pred_rank-b.pred_rank)
 console.log('順位:', preds.map(p=>`${p.pred_rank}:${p.name} ${p.score} pf${(p.past_form??0).toFixed(3)}`).join(' | '))
 for(const h of race.entries){
  const p=s.predictions.find(x=>x.horse_id===h.horse_id)
  console.log(`-- ${h.umaban} ${h.name} ${h.sex}${h.age} ${h.jockey}${h.weight_reduction||''} ${h.sled_weight}kg rank${p?.pred_rank} sc${p?.score}`)
  const runs=[]
  for(const [rid,arr] of Object.entries(res)){
   if(rid>=race.race_id.slice(0,8)) continue
   const me=arr.find(x=>x.name===h.name); if(!me) continue
   const card=cards[rid]||past[rid]
   const ce=card?.entries?.find(x=>x.name===h.name)
   const win=arr.find(x=>x.finish===1)
   runs.push({rid, t:`${fmt(rid)} ${+rid.slice(-2)}R ${card?.class||card?.race_name||''} ${me.finish}着/${arr.length} ${me.time||''} 斤${me.sled_weight} 騎${ce?ce.jockey+(ce.weight_reduction||''):'?'} 1着${win?.name||''}`})
  }
  runs.sort((a,b)=>a.rid<b.rid?1:-1)
  for(const r of runs.slice(0,6)) console.log('     '+r.t)
 }
}
