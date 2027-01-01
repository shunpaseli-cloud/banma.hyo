// Assemble app data: append 12/20-21 prestart rows, posthoc 12/19, verified 12/19. Writes to assembled/ only.
import fs from 'node:fs/promises'
import path from 'node:path'
import {createHash} from 'node:crypto'
const W='/home/workdir/banma-hyo/validations/predictions_20261219_21'
const R='/home/workdir/banma-hyo/validations/sel_pick_deploy_20261217/repo/frontend'
const OUT=W+'/assembled'
const {resultProjection}=await import(R+'/scripts/generate_prediction_snapshot.mjs')
const sha=v=>createHash('sha256').update(v).digest('hex')
const dump1=o=>Buffer.from(JSON.stringify(o,null,1)+'\n'), dump2=o=>Buffer.from(JSON.stringify(o,null,2)+'\n')
const rd=async p=>JSON.parse(await fs.readFile(p))
const gen=await rd(W+'/gen/rows_prevday19.json'), rows=gen.rows, now=gen.now
if(rows.length!==36||rows.some(r=>r.prediction_status!=='available')) throw new Error('rows')
const old=await rd(R+'/src/data/prediction_snapshot.json'), ptr=await rd(R+'/src/data/prediction_version.json')
if(old.races.some(r=>r.race_date>='2026-12-19')) throw new Error('already')
const base=await rd(R+'/src/data/races_from_pdf.json'); const add=[]
for(const d of ['2026-12-19','2026-12-20','2026-12-21']) add.push(...await rd(`${W}/cards/races_entries_${d}.json`))
const racesBytes=dump2([...base,...add])
const raw=await rd(W+'/gen/weather_1219_prevday.json')
const weather={...old.meta.weather, retrieved_at:now, raw, raw_sha256:sha(dump1(raw)),
 note:(old.meta.weather.note||'')+' 12/20-21 予想用に Open-Meteo forecast（2026-12-20 04:21 JST 取得、past_days=8, forecast_days=3）の 12/16 以降を追加。12/19 は前日発行予報（previous-runs previous_day1）に置換。12/15 以前は旧保存版の値を保持。'}
const bands=await rd(W+'/band/bands_final.json')
const version='pred-'+now.replace(/[-:]/g,'').replace('+0900','JST')+'-'+sha(dump1({now,rows:rows.filter(r=>r.race_date>='2026-12-20').map(r=>[r.race_id,r.tickets])})).slice(0,12)
const new20=rows.filter(r=>r.race_date==='2026-12-20'||r.race_date==='2026-12-21')
if(new20.length!==24||new20.some(r=>r.snapshot_timing!=='prestart')) throw new Error('not prestart')
const allrows=[...old.races,...new20].map(r=>({...r,snapshot_version:version}))
const meta={...old.meta, version, generated_at_asia_tokyo:now, snapshot_saved_at:now, previous_snapshot_version:old.meta.version, source_races_sha256:sha(racesBytes), weather,
 append_note:(old.meta.append_note||'')+` ${now} 12/20-21 発走前予想 24R を追加（現行本番 SEL_PICK）。12/19 は発走前保存が無いため事後生成として posthoc/posthoc_2026-12-19.json に別保存。既存 ${old.races.length} 行は再生成せず不変（snapshot_version のみ更新）。`,
 band_prevday_1219_21:Object.fromEntries(Object.entries(bands).map(([d,b])=>[d,Object.fromEntries(['L','L_date','P0_mm','yhat','band','status','reason'].filter(k=>b[k]!==undefined).map(k=>[k,b[k]]))]))}
const snap={schema_version:old.schema_version, meta, races:allrows}
const snapBytes=dump1(snap)
const recs={meta, races:allrows.map(({predictions,...r})=>r)}
const ver=await rd(W+'/results/verified_results_after.json')
const oldconf=await rd(R+'/public/confidence-results.json'), oldver=await rd(R+'/src/data/verified_results.json')
const chk=resultProjection(old, oldver)
let mism=0; chk.races.forEach((a,i)=>{const b=oldconf.races[i]; for(const k of ['result','hit','reference_box_hit','evaluation_status']) if(JSON.stringify(a[k])!==JSON.stringify(b[k])) mism++})
console.log('projection check mismatches', mism, 'rows', chk.races.length, oldconf.races.length)
const conf=resultProjection(snap, ver)
const pointer={...ptr, version, generated_at_asia_tokyo:now, previous_snapshot_version:old.meta.version, snapshot_sha256:sha(snapBytes)}
// posthoc 12/19
const ph=rows.filter(r=>r.race_date==='2026-12-19')
const phv='posthoc-20261219-'+sha(JSON.stringify(ph.map(r=>({id:r.race_id,top3:r.selection_meta?.top3,c:r.confidence,rec:r.recommended})))).slice(0,12)
const models={}; for(const f of ['learned_model.json','learned_model_rain.json','learned_model_y_signals_p9.json','learned_model_age4_elo.json','learned_model_age4_elo_h50.json','card_history_age4_elo.json','elo_age4.json']) models[f]=sha(await fs.readFile(R+'/src/data/'+f))
const posthoc={schema:'banma-posthoc-prediction-v1', meta:{date:'2026-12-19', kind:'posthoc', label:'事後生成', version:phv, generated_at_asia_tokyo:now,
 inputs_as_of:'出走表=公式PDF(開催ID 0000001798)＋NAR DebaTable＋スポーツナビ（2026-12-20 04時台 JST 取得、出馬表項目のみ）。気象=12/19 は Open-Meteo previous-runs の前日発行予報（previous_day1）、前日・前々日は実況。水分=エンジン内のv1推定（公式実測・v2ログは使っていない）。前日帯 yhat=2.070（L=2.6 12/14 12R 公式, P0=0.1mm, 雨帯）。',
 weather:{source:'Open-Meteo previous-runs previous_day1 for 2026-12-19 + forecast API', raw}, models,
 history:{card_history_age4_elo_through:'2026-11-30', note:'≥4歳平場は同梱履歴以降（12/04-14）の出走による age4_elo_history_gap で SEL_PICK の age4-elo ではなく 29特徴へフォールバック（本番コードの既定動作）。'},
 policy:'12/19 は発走前に予想が保存されなかったため、レース後に現行本番エンジン（SEL_PICK）で、レース前のデータだけで生成した事後生成予想。当日保存予想ではない。保存予想(prediction_snapshot)の成績とは合算しない。12/19 の結果・オッズ・人気・公式実測水分は入力に使っていない。'},
 races:ph.map(r=>({...r, snapshot_version:phv, snapshot_timing:'posthoc', prediction_origin:'posthoc'}))}
await fs.mkdir(OUT,{recursive:true})
const files={
 'prediction-snapshot.json':snapBytes,'recommendations.json':dump1(recs),'prediction-version.json':dump1(pointer),
 'confidence-results.json':Buffer.from(JSON.stringify(conf,null,2)+'\n'),
 'races_from_pdf.json':racesBytes,
 'posthoc_2026-12-19.src.json':Buffer.from(JSON.stringify(posthoc)),
 'posthoc_2026-12-19.public.json':dump1(posthoc),
}
for(const [n,b] of Object.entries(files)) await fs.writeFile(path.join(OUT,n), b)
// band_prevday: append 12/19 and 12/20 (12/21 has no band)
const bp=await rd(R+'/src/data/band_prevday.json')
for(const d of ['2026-12-19','2026-12-20']){ if(bp.days[d]) throw new Error('band exists '+d); bp.days[d]={...bands[d], saved_for:'predictions_20261219_21', saved_at:now} }
bp.days=Object.fromEntries(Object.entries(bp.days).sort())
await fs.writeFile(OUT+'/band_prevday.json', dump1(bp))
console.log(JSON.stringify({version, snapshot_sha256:pointer.snapshot_sha256, rows:allrows.length, posthoc:phv}))
