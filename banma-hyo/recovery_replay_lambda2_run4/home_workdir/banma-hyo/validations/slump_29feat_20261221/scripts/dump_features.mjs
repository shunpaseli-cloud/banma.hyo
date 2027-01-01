// Read-only dump of the production 29-feature vectors + learned-model scores for 10/03-12/21.
// Runs against a COPY of the frontend sources (work/engine); the production repo is never loaded for writing.

const ROOT='/home/workdir/banma-hyo/validations/slump_29feat_20261221/work/engine'
const REPO='/home/workdir/banma-hyo/validations/sel_pick_deploy_20261217/repo/frontend'
const OUT='/home/workdir/banma-hyo/validations/slump_29feat_20261221/work/features29.json'
const rd=async f=>JSON.parse(await fs.readFile(f))
const cards={}
for (const r of await rd(REPO+'/src/data/races_from_pdf.json')) cards[r.race_id]=r
for (const f of (await fs.readdir(REPO+'/src/data/past')).sort()) { const d=await rd(REPO+'/src/data/past/'+f); for (const r of (d.races||d)) cards[r.race_id]=r }
for (const d of ['2026-11-14','2026-12-12']) { const x=await rd(REPO+'/public/racecards/racecard_'+d+'.json'); for (const r of x.races) if(!cards[r.race_id]) cards[r.race_id]={...r, name:r.race_name} }
const csv=(await fs.readFile('/home/workdir/banma-hyo/data/banei_dataset_2023_20261214/entries_pre.csv','utf8')).replace(/^\uFEFF/,'').split('\n')
const hdr=csv[0].split(',')
const parse=l=>{const o=[];let c='',q=false;for(const ch of l){if(ch==='"'){q=!q}else if(ch===','&&!q){o.push(c);c=''}else c+=ch}o.push(c);return o}
const full=new Set(); for (const r of Object.values(cards)) for (const e of r.entries||[]) if(e.jockey) full.add(e.jockey)
const mapJ=j=>{ if(!j) return j; if(full.has(j)) return j; const c=[...full].filter(f=>f.startsWith(j)); return c.length===1?c[0]:j }
const ds={}
for (const l of csv.slice(1)) { if(!l.trim()) continue; const v=parse(l); const o={}; hdr.forEach((h,i)=>o[h]=v[i]); (ds[o.rid] ||= []).push(o) }
const racesPre=(await fs.readFile('/home/workdir/banma-hyo/data/banei_dataset_2023_20261214/races_pre.csv','utf8')).replace(/^\uFEFF/,'').split('\n')
const h2=racesPre[0].split(','); const names={}
for (const l of racesPre.slice(1)) { if(!l.trim()) continue; const v=parse(l); names[v[h2.indexOf('rid')]]=v[h2.indexOf('race_name_official')] }
const target=[]
for (const rid of Object.keys(ds).sort()) { if (rid>='20261003' && rid<='20261221') target.push(rid) }
for (const rid of Object.keys(cards)) if (rid>='20261003' && rid<='20261221' && !target.includes(rid)) target.push(rid)
target.sort()
const memory=new Map();globalThis.localStorage={getItem:k=>memory.get(k)??null,setItem:(k,v)=>memory.set(k,String(v)),removeItem:k=>memory.delete(k)}
const {createServer}=await import(ROOT+'/node_modules/vite/dist/node/index.js')
const server=await createServer({root:ROOT,cacheDir:'/home/workdir/banma-hyo/validations/slump_29feat_20261221/work/vite_cache',logLevel:'error',optimizeDeps:{noDiscovery:true,include:[]},server:{middlewareMode:true}})
const out={}; const srcCount={}
try{
 const LS=await server.ssrLoadModule('/src/learnScore.js')
 const PF=await server.ssrLoadModule('/src/prevFinish.js')
 const LC=await server.ssrLoadModule('/src/learnCore.js')
 const pastCards=[]; for (const f of (await fs.readdir(ROOT+'/src/data/past')).sort()) { const d=await rd(ROOT+'/src/data/past/'+f); pastCards.push(...(d.races||d)) }
 const JK={}; for(const r of pastCards) for(const e of r.entries||[]) JK[(e.race_id||r.race_id)+'|'+e.name]=e.jockey
 const jockeyCount=(jk,rid)=> jk ? pastCards.reduce((s,r)=> s + (r.race_id < rid ? (r.entries||[]).filter(e=>e.jockey===jk).length : 0),0) : 0
 const jockeyWinsBefore=(jk,rid)=>{ if(!jk) return []; const o=[]; for(const r of pastCards){ if(!r.race_id||r.race_id>=rid) continue; for(const e of r.entries||[]) if(e.jockey===jk && Number.isInteger(e.finish)) o.push(e.finish===1?1:0) } return o }
 const GRADE=(await rd(ROOT+'/src/data/grade_races.json'))
 for (const rid of target) {
  let race, s
  if (cards[rid]) { race=cards[rid]; s='card' } else {
    const es=ds[rid].filter(o=>o.name)
    race={race_id:rid, race_date:rid.slice(0,4)+'-'+rid.slice(4,6)+'-'+rid.slice(6,8), name:names[rid]||'', entries:es.map(o=>({gate:o.gate===''?null:+o.gate, umaban:+o.horse_no, name:o.name, sled_weight:o.sled_weight_kg===''?null:+o.sled_weight_kg, jockey:mapJ(o.jockey), sex:o.sex, age:o.age===''?null:+o.age, body_weight:null, horse_id:rid+'-'+String(o.horse_no).padStart(2,'0')}))}
    s='dataset'
  }
  srcCount[s]=(srcCount[s]||0)+1
  const date=race.race_date
  const mm=LS.modelFor(date, race.track_moisture!=null?+race.track_moisture:(race.track_moisture_v2!=null?+race.track_moisture_v2:undefined))
  const lp=LS.learnedPredict(race)
  const n=race.entries.length
  const g=LC.isGradeRace(rid, race.name, GRADE)
  const hs=[]
  for (const e of race.entries) {
    const hist=PF.priorFinishes(e.name, rid, 1e9).map(x=>LC.histEntry(LC.finScore(x.finish,x.field), JK[(x.rid)+'|'+e.name], x.rid, x.sled_weight)).reverse()
    const ee={...e, body_weight: e.body_weight ?? PF.prevFinish(e.name, rid)?.body_weight}
    const jw=jockeyWinsBefore(e.jockey, rid)
    const x=LC.featureVec(ee, rid, n, {jockeyCount:jockeyCount(e.jockey, rid), jockey:e.jockey, hist, jockeyWins:jw, isGrade:g})
    const L=lp?.byHorse?.[e.horse_id]
    const base = mm ? LC.applyModel(mm.m.finish, x) : null
    hs.push({u:e.umaban, name:e.name, jockey:e.jockey, age:e.age, sex:e.sex, sled:e.sled_weight, body:ee.body_weight??null, gate:e.gate,
      x29:x.map(v=>Number.isNaN(v)?null:v), base_score:base, prod_score:L?.finish_score??null, score_model:L?.score_model??null, past_form:L?.past_form??null})
  }
  out[rid]={src:s, date, name:race.name, n, is_grade:g, model:lp?.model??null, moist:lp?.moist??null, y_signals:lp?.y_signals??null, track_moisture:race.track_moisture??null, horses:hs}
 }
 out.__features=LC.FEATURE_NAMES
} finally { await server.close() }
await fs.writeFile(OUT, JSON.stringify(out))
console.log(srcCount, Object.keys(out).length-1)
