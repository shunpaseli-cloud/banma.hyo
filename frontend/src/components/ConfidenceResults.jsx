import {useState} from 'react'
import {snapshotRows,predictionOf,SNAPSHOT_ERROR,useSnapshot} from '../predictionSnapshot.js'
import {resultForRace,reconcileBox} from '../raceResults.js'
import Disclosure from './Disclosure.jsx'
import SelectionComment,{markForHorse} from './SelectionComment.jsx'
import OfficialFinishes from './OfficialFinishes.jsx'
import RecentFormInline from './RecentFormInline.jsx'
import {posthocRows,posthocDay} from '../posthocPredictions.js'
import {dayInfo} from '../lib/paginate.js'
import {markOf,MARK_LEGEND} from '../marks.js'
import {MOISTURE_V2_LABEL} from '../moistureV2.js'
export {predictionOf}
export function referenceSettlement(row){const prediction=predictionOf(row);return reconcileBox(row.result,prediction?{...prediction,recommended:true}:null)}
export function summarizeRows(rows){
 const counts={races:rows.length,recommended:rows.filter(r=>r.recommended).length,settled:0,pending:0,reference:0,referenceHit:0,prestart:0,hit:0,returnYen:0,stakeYen:0,prestartReturnYen:0,prestartStakeYen:0}
 for(const row of rows){const settlement=referenceSettlement(row);if(settlement.returnYen===null){counts.pending++;continue}counts.settled++;counts.returnYen+=settlement.returnYen;counts.stakeYen+=row.stake_yen
  if(row.snapshot_timing==='prestart'&&row.recommended&&row.persistence_status!=='unavailable'){counts.prestart++;if(settlement.status==='hit')counts.hit++;counts.prestartReturnYen+=settlement.returnYen;counts.prestartStakeYen+=row.stake_yen}
  else{counts.reference++;if(settlement.status==='hit')counts.referenceHit++}
 }return counts
}
export function moistureText(moisture){
 if(!moisture||moisture.model_selection_pct==null)return null
 let text=`馬場水分: 計算時 ${moisture.model_selection_pct}%`
 if(moisture.measured_pct!=null)text+=`・公式実測 ${moisture.measured_pct}%`
 if(moisture.feature_estimate_pct!=null)text+=`・推定 ${moisture.feature_estimate_pct}%`
 if(moisture.v2)text+=`（${MOISTURE_V2_LABEL[moisture.v2.stage]||'v2'}）`
 return text
}
export function entriesForRow(row){
 try{
  const race=(dayInfo(row?.race_date).races||[]).find(r=>r.race_id===row?.race_id)
  return Array.isArray(race?.entries)&&race.entries.length?race:null
 }catch{return null}
}
function predictionFor(row,horse){
 const list=row?.predictions||[]
 return list.find(p=>horse.horse_id&&p.horse_id===horse.horse_id)||list.find(p=>p.name===horse.name)||list.find(p=>horse.umaban!=null&&String(p.horse_id||'').endsWith('-'+String(horse.umaban).padStart(2,'0')))
}
export function ResultRowDetails({row,result}){
 const moisture=moistureText(row.moisture),race=entriesForRow(row),top=row.selection_meta?.top3||[]
 const byHorse=Object.fromEntries((row.predictions||[]).map(p=>[p.horse_id,p]))
 return <>
 <h3>{row.race_no}R {row.race_name||'レース名未取得'}</h3>
 {moisture&&<p className="meta results-moisture" data-results-moisture={row.moisture.model_selection_pct}>{moisture}</p>}
 <p>自信度 {Number.isFinite(row.confidence)?row.confidence.toFixed(3):'未取得'} · {!row.recommended?'見送り・購入非推奨':'推奨'}{row.snapshot_timing==='posthoc'?' · 事後生成（レース後に作成・当日予想ではない）':row.snapshot_timing!=='prestart'?' · 事後再計算・参考':''}</p>
 <p className="results-box-marked" data-results-box={top.map(h=>h.umaban).join('-')}>3頭BOX（順不同）: {top.map((h,i)=><span key={h.umaban}>{i>0?' ／ ':''}<span className="results-mark">{markForHorse(row,h,i)}</span>{h.umaban}番 {h.name}</span>)}</p>
 <SelectionComment rec={row}/>
 {race&&<div className="results-entries" data-results-entries={race.entries.length}>
  <h4>出走馬一覧</h4>
  <div className="participants-scroll"><table className="horses"><thead><tr><th>馬番・馬名</th><th>騎手</th><th>斤量</th></tr></thead><tbody>{race.entries.map(h=>{const p=predictionFor(row,h)||byHorse[h.horse_id];return <tr key={h.horse_id||h.umaban}><td><div className="horse-id-line">{h.umaban}<span className="mark-in">{markOf(p?.pred_rank)}</span> {h.name}</div><RecentFormInline name={h.name} raceId={race.race_id} raceDate={race.race_date}/></td><td>{h.jockey}{h.weight_reduction||''}</td><td>{h.sled_weight}kg</td></tr>})}</tbody></table></div>
  <p className="meta results-mark-legend">{MARK_LEGEND}</p>
 </div>}
 <OfficialFinishes finishes={result.finishes}/>
 <div className="results-payouts">{[['trifecta','三連単'],['trio','三連複']].map(([kind,name])=><p key={kind}>{name} {result.payouts?.[kind]?.length?result.payouts[kind].map(p=>`${p.combo.join('−')} ¥${p.yen.toLocaleString('ja-JP')}`).join(' ／ '):'未確定・払戻未取得'}</p>)}</div>
 </>}
function NumberTriplet({numbers,label}){return <span className="results-number-triplet" aria-label={label}>{numbers.map((n,i)=><b key={i}>{n}</b>)}</span>}
function formatKindPayout(name,entries){return entries?.length?entries.map(p=>`${name} ${p.combo.join('-')} ${p.yen.toLocaleString('ja-JP')}円`).join(' ／ '):`${name} 未確定`}
export function visiblePayouts(result){
 const trio=result.payouts?.trio,trifecta=result.payouts?.trifecta
 if(result.status!=='final'||(!trio?.length&&!trifecta?.length))return {status:'pending',text:'配当 未確定'}
 return {status:'final',text:`${formatKindPayout('三連複',trio)} / ${formatKindPayout('三連単',trifecta)}`}
}
function isInteractiveTarget(target){return !!target?.closest?.('a,button,input,select,textarea,label')}
function ResultRaceRows({row,detailsOpen}){
 const [open,setOpen]=useState(!!detailsOpen)
 const toggle=()=>setOpen(v=>!v)
 const onRowClick=event=>{if(isInteractiveTarget(event.target))return;if(typeof window!=='undefined'&&window.getSelection?.()?.toString())return;toggle()}
 const result=row.result,settlement=referenceSettlement(row),payout=visiblePayouts(result),top=row.selection_meta?.top3||[],pending=result.status!=='final',finishes=[...(result.finishes||[])].filter(f=>f.finish>=1&&f.finish<=3).sort((a,b)=>a.finish-b.finish),actual=finishes.map(f=>f.umaban),label=pending?(['cancelled','not_held'].includes(result.status)?'取止':'未確定'):settlement.returnYen===null?'照合保留':settlement.status==='hit'?'的中':'不的中'
 return <tbody data-detail-open={open?'true':'false'}><tr data-results-tap onClick={onRowClick} data-confidence={row.confidence} data-snapshot-version={row.snapshot_version} data-top3={top.map(h=>h.umaban).join('-')} data-race-id={row.race_id}>
  <th scope="row" className="results-race-number">{row.race_no}R</th>
  <td data-box-numbers={top.map(h=>h.umaban).join('-')}>{row.prediction_status==='available'?<NumberTriplet numbers={top.map(h=>h.umaban)} label="3頭BOX・順不同"/>:<span>未取得</span>}</td>
  <td data-finish-numbers={pending?'':actual.join('-')}>{pending?<span>未確定</span>:actual.length?<NumberTriplet numbers={actual} label={finishes.map(f=>`${f.finish}着 ${f.umaban}番`).join('、')}/>:<span>未取得</span>}</td>
  <td><strong className={`results-hit ${settlement.status==='hit'?'is-hit':''}`}>{label}</strong>{settlement.status==='hit'&&settlement.returnYen!=null&&<span className="results-hit-payout">{settlement.returnYen.toLocaleString('ja-JP')}円</span>}</td>
 </tr><tr className="results-payout-row" data-results-tap onClick={onRowClick}><td colSpan={4}><p className={`results-payout-line${settlement.status==='hit'?' is-hit':''}`} data-payout-status={payout.status}>{payout.text}</p></td>
 </tr><tr className="results-detail-row"><td colSpan={4}><Disclosure label={<><span className="results-race-name">{row.race_name||'レース名未取得'}</span><span className="results-detail-label"> 詳細</span>{!row.recommended&&<small> · 見送り</small>}{row.snapshot_timing==='posthoc'?<small> · 事後生成</small>:row.snapshot_timing!=='prestart'&&<small> · 事後参考</small>}</>} open={open} onOpenChange={setOpen}><ResultRowDetails row={row} result={result}/>{!pending&&settlement.returnYen===null&&<p>{settlement.reason}</p>}</Disclosure></td></tr></tbody>
}
export default function ConfidenceResults({date,detailsOpen=false}){
 const current=useSnapshot(),saved=snapshotRows(date,current.snapshot),posthoc=saved.length?null:posthocDay(date),rows=(saved.length?saved:posthocRows(date)).map(row=>({...row,result:resultForRace(row)})).sort((a,b)=>a.race_no-b.race_no),counts=summarizeRows(rows)
 const ph=posthoc&&rows.length?(()=>{let hits=0,ret=0,settled=0,rec=0,recHits=0,recRet=0;for(const row of rows){const st=referenceSettlement(row);if(st.returnYen===null)continue;settled++;ret+=st.returnYen;if(st.status==='hit')hits++;if(row.recommended){rec++;if(st.status==='hit')recHits++;recRet+=st.returnYen}}return {hits,ret,settled,rec,recHits,recRet}})():null
 return <div className="confidence-results results-page">
  <div className="view-heading"><h2>結果 <span>{date}</span></h2><p>全レースをR番号順に、共通の最新版予想と照合します。</p></div>
  <p className="view-status">全 {counts.races}R · 確定照合 {counts.settled}R · 未確定・保留 {counts.pending}R</p>
  {ph&&<div className="posthoc-note" data-posthoc-version={posthoc.meta.version}><p><strong className="posthoc-badge">事後生成</strong> この日は当日に保存した予想がありません。BOXはレース後に、レース前のデータ（出走表・{posthoc.meta.inputs_as_of.includes('09:05')?'9:05保存の水分予測2.0%と気象':'気象'}）だけで現行本番方式により作成した参考予想です。当日予想の成績には含めません。</p><p data-posthoc-summary>事後生成の参考判定: 確定{ph.settled}R中 的中{ph.hits}R · 投資 ¥{(ph.settled*600).toLocaleString('ja-JP')} / 払戻 ¥{ph.ret.toLocaleString('ja-JP')}（回収{ph.settled?Math.round(ph.ret/(ph.settled*6)):0}%） · うち推奨{ph.rec}R 的中{ph.recHits}R 払戻 ¥{ph.recRet.toLocaleString('ja-JP')}</p></div>}
  <p className="muted">各RのBOX6券を購入した仮定の参考判定です（1券100円・計600円）。見送りは購入推奨ではありません。事後再計算は当時の成績に含めず、旧保存版の事前実績とは分けます。</p>
  {!rows.length?<p className="end">{SNAPSHOT_ERROR||'この日の保存予想はありません。ライブ再計算は行いません。'}</p>:<div className="results-table-wrap"><table className="results-table"><caption>{date} 全レース · BOXは順不同／結果は1→2→3着</caption><colgroup><col className="results-col-r"/><col/><col/><col className="results-col-verdict"/></colgroup><thead><tr><th scope="col">R</th><th scope="col">3頭BOX{ph&&<small>事後生成</small>}</th><th scope="col">結果<small>1→2→3着</small></th><th scope="col">判定<small>参考</small></th></tr></thead>
   {rows.map(row=><ResultRaceRows key={row.race_id} row={row} detailsOpen={detailsOpen}/>)}
  </table></div>}
 </div>
}
