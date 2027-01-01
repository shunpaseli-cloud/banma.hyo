import assert from 'node:assert/strict'
import {createElement} from 'react'
import {renderToStaticMarkup} from 'react-dom/server'
import {createServer} from 'vite'
import {renderResolved} from './render-resolved.mjs'

const server=await createServer({optimizeDeps:{noDiscovery:true,include:[]},server:{middlewareMode:true,hmr:false}})
try{
 const {default:App,VIEWS,viewSearch}=await server.ssrLoadModule('/src/App.jsx')
 const {ResultRowDetails,entriesForRow}=await server.ssrLoadModule('/src/components/ConfidenceResults.jsx')
 const {default:ConfidenceResults}=await server.ssrLoadModule('/src/components/ConfidenceResults.jsx')
 const {snapshotRows}=await server.ssrLoadModule('/src/predictionSnapshot.js')
 const {DEFAULT_DATE}=await server.ssrLoadModule('/src/lib/paginate.js')
 const renderApp=async search=>{globalThis.location={search,href:'https://example.test/'+search};return renderResolved(createElement(App))}
 const navLabels=html=>{const nav=html.match(/<nav class="nav">([\s\S]*?)<\/nav>/)[1];return [...nav.matchAll(/<button[^>]*>([^<]*)<\/button>/g)].map(m=>m[1])}
 const isResults=html=>html.includes('class="confidence-results results-page"')&&html.includes('results-table')
 const isConfidence=html=>html.includes('confidence-rank')

 // 1) クエリ無し・不正値・旧 view=races / view=racecard は「予想・結果」
 for(const search of ['', `?date=${DEFAULT_DATE}`, '?view=races&date=2026-12-28', '?view=racecard&date=2026-12-28', '?view=summary&date=2026-12-28', '?view=bogus&date=2026-12-28', '?view=results&date=2026-12-28', '?view=confidence-results&date=2026-12-28']){
  const html=await renderApp(search)
  assert.ok(isResults(html), `default results for "${search}"`)
  assert.deepEqual(navLabels(html),['予想・結果','自信度順'], `nav labels for "${search}"`)
  assert.ok(!html.includes('出走表・予想</button>')&&!html.includes('>出走表</button>'))
  assert.ok(/<button class="on"[^>]*>予想・結果<\/button>/.test(html), `results tab active for "${search}"`)
 }
 const dec28=await renderApp('')
 assert.equal((dec28.match(/<tbody /g)||[]).length>=12,true,'12R rows on default page')
 // 2) 自信度順は引き続き動作
 const conf=await renderApp('?view=confidence&date=2026-12-28')
 assert.ok(isConfidence(conf)&&!isResults(conf),'confidence view works')
 assert.deepEqual(navLabels(conf),['予想・結果','自信度順'])
 assert.ok(/<button class="on"[^>]*>自信度順<\/button>/.test(conf))
 // 3) URL 生成: results は view を省略、confidence は view=confidence
 assert.equal(viewSearch('2026-12-28','results'),'?date=2026-12-28')
 assert.equal(viewSearch('2026-12-28','confidence'),'?date=2026-12-28&view=confidence')
 assert.deepEqual([...VIEWS],['results','confidence'])

 // 4) 未確定レース（発走前・結果未確定）でも 3頭BOX・出走馬一覧・印・馬場水分が詳細に出る
 const date='2026-12-28'
 const rows=snapshotRows(date)
 assert.equal(rows.length,12)
 let checked=0
 for(const row of rows){
  for(const status of ['missing','scheduled','pending']){
   const pendingResult={status,finishes:[]}
   const html=renderToStaticMarkup(createElement(ResultRowDetails,{row,result:pendingResult}))
   const top=row.selection_meta.top3
   assert.ok(html.includes(`data-results-box="${top.map(h=>h.umaban).join('-')}"`), `${row.race_id} ${status}: BOX`)
   for(const h of top)assert.ok(html.includes(`${h.umaban}番 ${h.name}`), `${row.race_id}: BOX horse ${h.name}`)
   assert.ok(/results-mark">[◎◯▲]/.test(html), `${row.race_id} ${status}: BOX marks`)
   const race=entriesForRow(row)
   assert.ok(race&&race.entries.length>0, `${row.race_id}: entries available`)
   assert.ok(html.includes('出走馬一覧')&&html.includes(`data-results-entries="${race.entries.length}"`), `${row.race_id} ${status}: 出走馬一覧`)
   for(const e of race.entries)assert.ok(html.includes(e.name), `${row.race_id}: entry ${e.name}`)
   const marks=[...html.matchAll(/class="mark-in">([^<]*)</g)].map(m=>m[1]).filter(Boolean)
   for(const m of ['◎','◯','▲','△','☆'])assert.ok(marks.includes(m), `${row.race_id} ${status}: mark ${m} in entries (got ${marks.join('')})`)
   if(row.moisture&&row.moisture.model_selection_pct!=null)assert.ok(html.includes('results-moisture')&&html.includes('馬場水分: 計算時'), `${row.race_id} ${status}: moisture`)
   assert.ok(html.includes('未確定・払戻未取得'))
   checked++
  }
 }
 // 一覧側: 未確定でも 3頭BOX 列は表示される（描画全体を detailsOpen で確認）
 const full=renderToStaticMarkup(createElement(ConfidenceResults,{date,detailsOpen:true}))
 assert.equal((full.match(/data-results-entries=/g)||[]).length,12)
 assert.equal((full.match(/class="meta results-moisture"/g)||[]).length,12)
 console.log(`PASS default results view: no-query/invalid/legacy races+racecard URLs open 予想・結果, nav = [予想・結果, 自信度順], confidence tab works, pending details keep BOX/出走馬一覧/印/馬場水分 (${checked} row-status checks).`)
}finally{await server.close()}
