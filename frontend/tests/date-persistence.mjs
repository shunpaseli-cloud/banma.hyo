import assert from 'node:assert/strict'
import {createElement} from 'react'
import {renderToStaticMarkup} from 'react-dom/server'
import {createServer} from 'vite'
// 公開予想のある日（出走表未同梱でも）が初期表示され、再取得・ブラウザ再計算・端末保存版の採用で消えないこと。
const memory=new Map();globalThis.localStorage={getItem:k=>memory.get(k)??null,setItem:(k,v)=>memory.set(k,String(v)),removeItem:k=>memory.delete(k),get length(){return memory.size},key:i=>[...memory.keys()][i]??null}
const server=await createServer({optimizeDeps:{noDiscovery:true,include:[]},server:{middlewareMode:true,hmr:false}})
try{
 const {pickDefaultDate,SNAPSHOT_DATES,DATES}=await server.ssrLoadModule('/src/lib/paginate.js')
 const store=await server.ssrLoadModule('/src/predictionSnapshot.js')
 const {default:Results}=await server.ssrLoadModule('/src/components/ConfidenceResults.jsx')
 const races=(await server.ssrLoadModule('/src/data/races_from_pdf.json')).default
 // 1) 初期表示日の選び方
 assert.equal(pickDefaultDate({dates:['2026-12-21','2026-12-28'],snapshotDates:['2026-12-28','2027-01-02'],today:'2027-01-01',upcoming:'2026-12-28'}),'2027-01-02','公開予想日(出走表未同梱)を初期表示')
 assert.equal(pickDefaultDate({dates:['2026-12-28'],snapshotDates:['2026-12-28','2027-01-02'],today:'2027-01-02'}),'2027-01-02','当日')
 assert.equal(pickDefaultDate({dates:['2026-12-28'],snapshotDates:['2026-12-28','2027-01-02'],today:'2027-01-05'}),'2027-01-02','以降に無ければ最新の公開予想日')
 assert.equal(pickDefaultDate({dates:['2026-12-28','2027-01-03'],snapshotDates:['2027-01-02','2027-01-03'],today:'2027-01-03'}),'2027-01-03')
 const latest=SNAPSHOT_DATES[SNAPSHOT_DATES.length-1]
 assert.ok(SNAPSHOT_DATES.includes('2027-01-02'))
 const rowsOf=d=>store.snapshotRows(d).map(r=>r.race_id+':'+r.selection_meta.top3.map(h=>h.umaban).join('-')).sort()
 const before=rowsOf(latest),missingCards=store.getSnapshotState().snapshot.races.filter(r=>!races.some(x=>x.race_id===r.race_id)).map(r=>r.race_id)
 assert.ok(before.length>0)
 // 2) 再取得でブラウザ再計算（同梱出走表に無いレースは作れない）が走っても、公開行はそのまま残る
 const base=store.getSnapshotState().snapshot,raw=structuredClone(base.meta.weather.raw)
 const i=raw.daily.time.indexOf(latest);if(i>=0)raw.daily.precipitation_sum[i]=(raw.daily.precipitation_sum[i]||0)+3;else raw.daily.precipitation_sum[raw.daily.time.length-1]+=3
 const json=b=>({ok:true,json:async()=>b,text:async()=>JSON.stringify(b)})
 const fetcher=async url=>url.includes('prediction-version.json')?json({version:base.meta.version,snapshot_sha256:'x'}):url.includes('moisture_prediction_log')?{ok:false}:json(raw)
 let calls=0
 const calculate=async()=>{calls++;return base.races.filter(r=>races.some(x=>x.race_id===r.race_id))}
 for(let n=0;n<3;n++){const s=await store.refreshSnapshot({force:true,fetcher,calculate});assert.notEqual(s.status,'stale',String(s.error))}
 assert.ok(calls>=1,'ブラウザ再計算経路を通った')
 assert.deepEqual(rowsOf(latest),before,'再取得後も公開予想日の行・BOXが同じ')
 for(const id of missingCards)assert.ok(store.getSnapshotState().snapshot.races.some(r=>r.race_id===id),'公開行が残る '+id)
 const html=renderToStaticMarkup(createElement(Results,{date:latest}))
 assert.equal((html.match(/<tbody /g)||[]).length,before.length,'結果画面に公開予想日の全Rが出る')
 // 3) 公開行を欠く端末保存版（旧ブラウザ再計算版）は採用しない
 const cur=store.getSnapshotState().snapshot
 const bad={...cur,meta:{...cur.meta,version:'live-test-drop',generated_at_asia_tokyo:'2099-01-01T00:00:00+09:00'},races:cur.races.filter(r=>r.race_date!==latest).map(r=>({...r,snapshot_version:'live-test-drop'}))}
 localStorage.setItem('banma.snapshot.latestVersion','live-test-drop');localStorage.setItem('banma.snapshot.history.live-test-drop',JSON.stringify(bad))
 assert.equal(store.adoptLocalSnapshot(),false)
 assert.deepEqual(rowsOf(latest),before)
 console.log('date-persistence ok',latest,before.length,'rows; missing cards kept',missingCards.length,'; DATES last',DATES[DATES.length-1])
}finally{await server.close()}
