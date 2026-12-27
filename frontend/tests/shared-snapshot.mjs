import assert from 'node:assert/strict'
import {readFile} from 'node:fs/promises'
import {createHash} from 'node:crypto'
import {createElement} from 'react'
import {renderToStaticMarkup} from 'react-dom/server'
import {createServer} from 'vite'
const memory=new Map();globalThis.localStorage={getItem:k=>memory.get(k)??null,setItem:(k,v)=>memory.set(k,String(v)),removeItem:k=>memory.delete(k)}
const server=await createServer({optimizeDeps:{noDiscovery:true,include:[]},server:{middlewareMode:true}})
const render=(C,p)=>renderToStaticMarkup(createElement(C,p))
const articles=html=>[...html.matchAll(/<(?:article|tr)[^>]*data-confidence="([^"]+)"[^>]*data-snapshot-version="([^"]+)"[^>]*data-top3="([^"]+)"[^>]*>/g)]
try{
 const store=await server.ssrLoadModule('/src/predictionSnapshot.js'),policy=await server.ssrLoadModule('/src/snapshotPolicy.js'),{calculateRows}=await server.ssrLoadModule('/src/calculateSnapshot.js')
 const {default:Normal}=await server.ssrLoadModule('/src/components/RaceCard.jsx'),{default:Rank}=await server.ssrLoadModule('/src/components/ConfidenceRank.jsx'),{default:Results}=await server.ssrLoadModule('/src/components/ConfidenceResults.jsx'),{default:Detail}=await server.ssrLoadModule('/src/components/RaceDetail.jsx'),{default:Info}=await server.ssrLoadModule('/src/components/SnapshotInfo.jsx')
 const original=store.getSnapshotState().snapshot,rawRaces=JSON.parse(await readFile('src/data/races_from_pdf.json')),rawSnapshot=await readFile('public/prediction-snapshot.json','utf8')
 const {lookupConfidence}=await server.ssrLoadModule('/src/selectionReason.js')
 const preserved=original.races.filter(r=>r.race_date<='2026-11-08'),mid=original.races.filter(r=>r.race_date>='2026-11-15'&&r.race_date<='2026-11-16'),added=original.races.filter(r=>r.race_date>='2026-11-21'&&r.race_date<='2026-11-22'),nov23=original.races.filter(r=>r.race_date==='2026-11-23'),nov28=original.races.filter(r=>r.race_date==='2026-11-28'),nov29=original.races.filter(r=>r.race_date==='2026-11-29'),nov30=original.races.filter(r=>r.race_date==='2026-11-30')
 const dec4=original.races.filter(r=>r.race_date==='2026-12-04');const dec5=original.races.filter(r=>r.race_date==='2026-12-05');const dec6=original.races.filter(r=>r.race_date==='2026-12-06');const dec1314=original.races.filter(r=>r.race_date==='2026-12-13'||r.race_date==='2026-12-14');const dec2021=original.races.filter(r=>r.race_date==='2026-12-20'||r.race_date==='2026-12-21');assert.equal(dec2021.length,24);assert.equal(dec2021.filter(r=>r.snapshot_timing==='prestart').length,24);assert.equal(original.races.filter(r=>r.race_date==='2026-12-19').length,0);assert.equal(original.races.filter(r=>r.race_date==='2026-12-28').length,12);assert.equal(original.races.filter(r=>r.race_date==='2026-12-28'&&r.snapshot_timing==='prestart').length,12);assert.equal(original.races.length,228);assert.equal(dec1314.length,24);assert.equal(dec1314.filter(r=>r.snapshot_timing==='prestart').length,24);assert.equal(dec6.length,12);assert.equal(dec6.filter(r=>r.snapshot_timing==='prestart').length,12);assert.equal(dec4.length,12);assert.equal(dec5.length,12);assert.equal(dec5.filter(r=>r.snapshot_timing==='prestart').length,12);assert.equal(dec4.filter(r=>r.snapshot_timing==='prestart').length,12);assert.equal(preserved.length,36);assert.equal(mid.length,24);assert.equal(added.length,24);assert.equal(nov23.length,12);assert.equal(nov28.length,12);assert.equal(nov29.length,12);assert.equal(nov30.length,12)
 assert.equal(preserved.filter(r=>r.snapshot_timing==='postrace').length,24);assert.equal(preserved.filter(r=>r.snapshot_timing==='prestart').length,12)
 assert.equal(mid.filter(r=>r.snapshot_timing==='prestart').length,24);assert.equal(added.filter(r=>r.snapshot_timing==='prestart').length,24);assert.equal(nov23.filter(r=>r.snapshot_timing==='prestart').length,12);assert.equal(nov28.filter(r=>r.snapshot_timing==='prestart').length,12);assert.equal(nov29.filter(r=>r.snapshot_timing==='prestart').length,12);assert.equal(nov30.filter(r=>r.snapshot_timing==='prestart').length,12)
 const archived=JSON.parse(await readFile('public/prediction-history/card4-20261109T195011JST-f488b7eea55e/prediction-snapshot.json'))
 const replayOld=calculateRows(rawRaces.filter(r=>r.race_date<='2026-11-08'),archived.meta.weather.raw,archived.meta.snapshot_saved_at)
 for(const row of preserved){const r=replayOld.find(r=>r.race_id===row.race_id);for(const key of ['selection_meta','predictions','confidence','tickets','recommended'])assert.deepEqual(r[key],row[key],'preserved calculator replay '+row.race_id+' '+key)}
 const archivedMid=JSON.parse(await readFile('public/prediction-history/pred-20261115T095331JST-52d7d4cd93c4/prediction-snapshot.json'))
 const replayMid=calculateRows(rawRaces.filter(r=>r.race_date>='2026-11-15'&&r.race_date<='2026-11-16'),archivedMid.meta.weather.raw,archivedMid.meta.snapshot_saved_at)
 for(const row of mid){const r=replayMid.find(r=>r.race_id===row.race_id);for(const key of ['selection_meta','predictions','confidence','tickets','recommended'])assert.deepEqual(r[key],row[key],'nov15-16 calculator replay '+row.race_id+' '+key)}
 // history_gap 判定用に 11/14 公式出走表も後続カードとして渡す（11/21・22 予想時と同じ入力）
 const card14=JSON.parse(await readFile('src/data/racecards/racecard_2026-11-14.json')).races.map(r=>({race_id:r.race_id,race_date:r.race_date,race_no:r.race_no,name:r.race_name||'',post_time:r.post_time,track_moisture:null,entries:r.entries.map(e=>({...e,race_id:r.race_id,horse_id:r.race_id+'-'+String(e.umaban).padStart(2,'0'),recent_form:0.3}))}))
 const replayNew=calculateRows([...card14,...rawRaces.filter(r=>r.race_date>='2026-11-15'&&r.race_date<='2026-11-22')],original.meta.weather.raw,added[0].snapshot_saved_at)
 for(const row of added){const r=replayNew.find(r=>r.race_id===row.race_id);for(const key of ['selection_meta','predictions','confidence','tickets','recommended'])assert.deepEqual(r[key],row[key],'new calculator replay '+row.race_id+' '+key)}
 const replay23=calculateRows(rawRaces,original.meta.weather.raw,nov23[0].snapshot_saved_at)
 for(const row of nov23){const r=replay23.find(r=>r.race_id===row.race_id);for(const key of ['selection_meta','predictions','confidence','tickets','recommended'])assert.deepEqual(r[key],row[key],'nov23 calculator replay '+row.race_id+' '+key)}
 const replay23only=calculateRows(rawRaces.filter(r=>r.race_date<='2026-11-23'),original.meta.weather.raw,nov23[0].snapshot_saved_at)
 for(const row of nov23){const r=replay23only.find(r=>r.race_id===row.race_id);for(const key of ['selection_meta','predictions','confidence','tickets','recommended'])assert.deepEqual(r[key],row[key],'nov23-only calculator replay '+row.race_id+' '+key)}
 const replay28=calculateRows(rawRaces,original.meta.weather.raw,nov28[0].snapshot_saved_at)
 for(const row of nov28){const r=replay28.find(r=>r.race_id===row.race_id);for(const key of ['selection_meta','predictions','confidence','tickets','recommended'])assert.deepEqual(r[key],row[key],'nov28 calculator replay '+row.race_id+' '+key)}
 const log=JSON.parse(await readFile('public/moisture_prediction_log.json'))
 const {effectiveV2Map}=await server.ssrLoadModule('/src/moistureV2.js')
 const v2=effectiveV2Map(log,new Set(rawRaces.map(r=>r.race_id)))
 const replay29=calculateRows(rawRaces,original.meta.weather.raw,nov29[0].snapshot_saved_at,{moistureV2:v2})
 for(const row of [...nov29,...nov30]){const r=replay29.find(r=>r.race_id===row.race_id);for(const key of ['selection_meta','predictions','confidence','tickets','recommended'])assert.deepEqual(r[key],row[key],'nov29-30 calculator replay '+row.race_id+' '+key)}
 // 12/4: +9案・Elo相対（2026-12-04〜）を同じ入力で再計算して保存行と一致
 // v2 は保存行に記録された発走前 stage1 値（gh-pages 664e267 の水分ログ由来）をそのまま渡す
 const v2dec4={...v2};for(const row of dec4){const v=row.moisture?.v2;if(v&&v.value!=null)v2dec4[row.race_id]={value:+v.value,stage:v.stage,saved_at:v.saved_at,model_version:v.model_version,fallback:!!v.fallback}}
 const replay124=calculateRows(rawRaces,original.meta.weather.raw,dec4[0].snapshot_saved_at,{moistureV2:v2dec4})
 for(const row of dec5){const v=row.moisture?.v2;if(v&&v.value!=null)v2dec4[row.race_id]={value:+v.value,stage:v.stage,saved_at:v.saved_at,model_version:v.model_version,fallback:!!v.fallback}}
 const replay125=calculateRows(rawRaces,original.meta.weather.raw,dec5[0].snapshot_saved_at,{moistureV2:v2dec4})
 for(const row of dec5){const r=replay125.find(r=>r.race_id===row.race_id);for(const key of ['selection_meta','predictions','confidence','tickets','recommended'])assert.deepEqual(r[key],row[key],'dec5 calculator replay '+row.race_id+' '+key)}
 for(const row of dec6){const v=row.moisture?.v2;if(v&&v.value!=null)v2dec4[row.race_id]={value:+v.value,stage:v.stage,saved_at:v.saved_at,model_version:v.model_version,fallback:!!v.fallback}}
 const replay126=calculateRows(rawRaces,original.meta.weather.raw,dec6[0].snapshot_saved_at,{moistureV2:v2dec4})
 for(const row of dec6){const r=replay126.find(r=>r.race_id===row.race_id);for(const key of ['selection_meta','predictions','confidence','tickets','recommended'])assert.deepEqual(r[key],row[key],'dec6 calculator replay '+row.race_id+' '+key)}
 const v2d1314={};for(const row of dec1314){const v=row.moisture?.v2;if(v&&v.value!=null)v2d1314[row.race_id]={value:+v.value,stage:v.stage,saved_at:v.saved_at,model_version:v.model_version,fallback:!!v.fallback}}
 const replay1314=calculateRows(rawRaces,original.meta.weather.raw,dec1314[0].snapshot_saved_at,{moistureV2:v2d1314})
 // 2026-12-14 以降の保存行（v3 発効前に v2 コードで保存）は classup メタの version 文字列だけが v3 に変わる（帯未保存で補正なし, w/COEF 同一）。それ以外は完全一致。22:00 の再予想で v3 保存行に置き換わった後は不要（保存値が v3 なら条件に当たらない）。
const V2N='age4-classup-wet-v2-prevday',V3N='age4-classup-wet-v3-prevday-tiered'
for(const row of dec1314){const r=replay1314.find(r=>r.race_id===row.race_id);for(const key of ['selection_meta','predictions','confidence','tickets','recommended']){let got=r[key]
  if(key==='selection_meta'&&row.race_date>='2026-12-14'&&row.selection_meta?.age4_classup_wet?.version===V2N&&got?.age4_classup_wet?.version===V3N){assert.equal(got.age4_classup_wet.applied,false,'v3 label-only difference requires not-applied row');got={...got,age4_classup_wet:{...got.age4_classup_wet,version:V2N}}}
  assert.deepEqual(got,row[key],'dec13-14 calculator replay '+row.race_id+' '+key)}}
 for(const row of dec4){const r=replay124.find(r=>r.race_id===row.race_id);for(const key of ['selection_meta','predictions','confidence','tickets','recommended'])assert.deepEqual(r[key],row[key],'dec4 calculator replay '+row.race_id+' '+key)}
 assert.equal(nov29.find(r=>r.race_id==='20261129-R11').selection_meta.is_graded_race,true)
 assert.equal(nov29.find(r=>r.race_id==='20261129-R11').selection_meta.box_method,'model29')
 assert.equal(nov30.find(r=>r.race_id==='20261130-R11').selection_meta.box_method,'card_score_age4')
 // 重賞×4歳以上（11/22 11R ドリームエイジカップ BG3）はブラウザ再計算（races_from_pdf のみ）でも重賞方式の同じBOX
 const dream=added.find(r=>r.race_id==='20261122-R11');assert.equal(dream.selection_meta.box_method,'graded5_card_combined');assert.deepEqual(dream.selection_meta.top3.map(h=>h.umaban),[6,5,8]);assert.equal(dream.selection_meta.graded_history_through,'2026-11-16')
 const browserLike=calculateRows(rawRaces,original.meta.weather.raw,dream.snapshot_saved_at).find(r=>r.race_id===dream.race_id)
 for(const key of ['selection_meta','predictions','confidence','tickets','recommended'])assert.deepEqual(browserLike[key],dream[key],'graded browser replay '+key)
 assert.equal(added.filter(r=>r.selection_meta.box_method==='graded5_card_combined').length,1)
 function allViews(snapshot){
  for(const date of ['2026-11-06','2026-11-07','2026-11-08','2026-11-15','2026-11-16','2026-11-21','2026-11-22','2026-11-23','2026-11-28','2026-11-29','2026-11-30']){
   const rows=snapshot.races.filter(r=>r.race_date===date)
   for(const View of [Rank,Results]){
    const html=render(View,{date});for(const a of articles(html)){const row=rows.find(r=>r.selection_meta.top3.map(h=>h.umaban).join('-')===a[3]&&r.confidence===+a[1]);assert.ok(row);assert.equal(a[2],snapshot.meta.version)}
   }
   for(const row of rows){const race=rawRaces.find(r=>r.race_id===row.race_id),html=render(Normal,{race}),found=articles(html);assert.equal(found.length,1);assert.equal(found[0][2],snapshot.meta.version);assert.equal(found[0][3],row.selection_meta.top3.map(h=>h.umaban).join('-'));assert.equal(+found[0][1],row.confidence)
    assert.ok(render(Detail,{rec:row}).includes(snapshot.meta.version));assert.equal(new Set(row.tickets.map(t=>t.join('-'))).size,6)
   }
  }
 }
 allViews(original)
 const race4=original.races.find(r=>r.race_id==='20261108-R04');assert.deepEqual(race4.selection_meta.top3.map(h=>h.umaban),[4,10,8]);assert.equal(race4.confidence,.744);assert.equal(race4.selection_meta.confidence_source,'065_070|ge10|wet|normal');assert.equal(race4.selection_meta.confidence_stats.N,62)
 for(const View of [Normal,Rank,Results]){const html=render(View,View===Normal?{race:rawRaces.find(r=>r.race_id===race4.race_id)}:{date:'2026-11-08'});assert.ok(html.includes('data-top3="4-10-8"')&&html.includes(`data-confidence="${race4.confidence}"`))}
 const weather=structuredClone(original.meta.weather.raw);weather.daily.precipitation_sum[weather.daily.time.indexOf('2026-11-15')]+=10
 let calculations=0,weatherCalls=0
 const pointer={version:original.meta.version,snapshot_sha256:createHash('sha256').update(rawSnapshot).digest('hex')}
 const fetcher=async url=>{if(url.includes('moisture_prediction_log.json'))return {ok:false,status:404};if(url.includes('prediction-version.json'))return {ok:true,json:async()=>pointer};if(url.includes('prediction-snapshot.json'))return {ok:true,text:async()=>rawSnapshot};weatherCalls++;return {ok:true,json:async()=>weather}}
 const calculate=async(...args)=>{calculations++;return calculateRows(...args)}
 await Promise.all([store.refreshSnapshot({force:true,fetcher,calculate}),store.refreshSnapshot({force:true,fetcher,calculate})]);assert.equal(calculations,1);assert.equal(weatherCalls,1)
 const updated=store.getSnapshotState().snapshot;assert.notEqual(updated.meta.version,original.meta.version);allViews(updated)
 const immutableHistory=[...memory].filter(([key])=>key.startsWith('banma.snapshot.history.'))
 assert.equal(immutableHistory.length,1)
 store.acceptSnapshot(original);assert.equal(store.adoptLocalSnapshot(),false,'compact proof is not misused as a complete runtime snapshot');assert.equal(store.getSnapshotState().snapshot.meta.version,original.meta.version)
 await store.refreshSnapshot({force:true,fetcher,calculate});assert.equal(calculations,2,'cold reconstruction uses one shared calculator, not a per-view calculation');assert.equal(store.getSnapshotState().snapshot.meta.version,updated.meta.version);assert.deepEqual([...memory].filter(([key])=>key.startsWith('banma.snapshot.history.')),immutableHistory)
 await store.refreshSnapshot({force:true,fetcher:async()=>{throw new Error('offline')}});assert.equal(store.getSnapshotState().status,'stale');assert.equal(store.getSnapshotState().snapshot.meta.version,updated.meta.version);assert.ok(render(Info,{date:'2026-11-08',view:'confidence'}).includes('最新確認できず'))
 const mismatchFetcher=async url=>url.includes('prediction-version.json')?{ok:true,json:async()=>({...pointer,version:'wrong'})}:{ok:true,text:async()=>rawSnapshot}
 await store.refreshSnapshot({force:true,fetcher:mismatchFetcher});assert.equal(store.getSnapshotState().status,'stale');assert.equal(store.getSnapshotState().snapshot.meta.version,updated.meta.version,'reject cross-version response')
 const missing=calculateRows([rawRaces[0]],null,original.meta.snapshot_saved_at)[0];assert.equal(missing.prediction_status,'weather_missing');assert.equal(missing.confidence,null);assert.equal(missing.tickets.length,0)
 assert.equal(policy.timingOf('2026-11-08T13:00:00+09:00','2026-11-08T14:00:00+09:00'),'prestart');assert.equal(policy.timingOf('2026-11-08T05:00:00Z','2026-11-08T14:00:00+09:00'),'postrace')
 const bad=structuredClone(original);bad.races[0].snapshot_version='wrong';assert.throws(()=>policy.validateSnapshot(bad));const dup=structuredClone(original);dup.races[0].tickets.fill(dup.races[0].tickets[0]);assert.throws(()=>policy.validateSnapshot(dup))
 assert.ok(render(Rank,{date:'2099-01-01'}).includes('ライブ再計算は行いません'));assert.ok(render(Results,{date:'2099-01-01'}).includes('ライブ再計算は行いません'))
 const priorHistory=[...memory].filter(([key])=>key.startsWith('banma.snapshot.history.'))
 const moreWeather=structuredClone(weather);moreWeather.daily.precipitation_sum[moreWeather.daily.time.indexOf('2026-11-15')]+=10
 const quotaFetcher=async url=>url.includes('moisture_prediction_log.json')?{ok:false,status:404}:url.includes('prediction-version.json')?{ok:true,json:async()=>pointer}:{ok:true,json:async()=>moreWeather}
 const savedSet=localStorage.setItem;localStorage.setItem=()=>{throw new Error('quota')}
 await store.refreshSnapshot({force:true,fetcher:quotaFetcher,calculate});localStorage.setItem=savedSet
 assert.equal(store.getSnapshotState().persistence,'unavailable');assert.deepEqual([...memory].filter(([key])=>key.startsWith('banma.snapshot.history.')),priorHistory,'never overwrite/delete prior histories on quota failure')
 assert.ok(render(Info,{date:'2026-11-08',view:'races'}).includes('精度検証用記録としては扱えません'))
 assert.equal(memory.has('banma.feedback'),false,'no automatic learning')
 store.acceptSnapshot(original,{status:'current'})
 console.log('PASS shared snapshot: 192R (36 preserved + 24 Nov15-16 + 24 Nov21-22 + 12 Nov23 + 12 Nov28 + 12 Nov29 + 12 Nov30 + 12 Dec4 + 12 Dec5 + 12 Dec6 + 24 Dec13-14 new models) exact CLI replay; normal/confidence/results/detail same version/top3/score/confidence/6 tickets; Nov8 R4 4-10-8/.744 original table; one concurrent calculation; stable load order; latest-input refresh; immutable history; stale/version mismatch/missing weather; strict prestart boundary; no auto learning.')
}finally{await server.close()}
