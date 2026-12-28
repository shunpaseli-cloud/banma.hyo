import STYLE from '../data/comment_style.json'
import EDITORIAL from '../data/editorial_comments.json'
import {markOf} from '../marks.js'

// Presentation only. Input is the shared saved selection, never a new prediction or result.
export function horseComments(rec, policy=STYLE.comment_style) {
  const meta=rec?.selection_meta||{},used=new Set()
  return (meta.top3||[]).map((horse,index)=>{
    const axis=Number(horse.umaban)===Number(meta.axis?.umaban)
    const role=axis?'axis':index===1?'partner':'cover'
    const prediction=rec?.predictions?.find(p=>p.name===horse.name)
    const contributions=prediction?.top_contribs||(axis?meta.axis?.top_contribs:[])||[]
    const supported=contributions.filter(c=>Number.isFinite(c.contrib)&&c.contrib>0&&Number.isFinite(c.value)&&policy.feature_phrases[c.name])
    const evidence=supported.find(c=>!used.has(c.name))||supported[0]
    let text
    if(evidence){
      used.add(evidence.name)
      const phrases=policy.feature_phrases[evidence.name]
      const end=rec?.recommended===false?policy.skipped[role]:axis&&meta.memrobo_axis?policy.roles.fixed_axis:policy.roles[role]
      text=phrases[index%phrases.length]+end
    }else if(axis&&meta.memrobo_axis&&rec?.recommended!==false){text=policy.roles.fixed_axis}
    else{text=(rec?.recommended===false?policy.fallback_skipped:policy.fallback)[role]}
    return {...horse,role,text,evidence_feature:evidence?.name||null,evidence_source:evidence?'saved_positive_contribution':'saved_selection_role'}
  })
}
export function qualitativeReason(rec) { return horseComments(rec).map(h=>h.text).join(' ') }
// 予想スコア順の印（◎◯▲△☆）。順位が無ければ BOX の並び順で代用。
export function markForHorse(rec, horse, index=0) {
  const p=rec?.predictions?.find(p=>p.name===horse?.name||(horse?.horse_id&&p.horse_id===horse.horse_id)||(horse?.umaban!=null&&String(p.horse_id||'').endsWith('-'+String(horse.umaban).padStart(2,'0'))))
  return markOf(p?.pred_rank)||markOf(index+1)
}
export function editorialComment(rec) {
  const text=EDITORIAL?.[rec?.race_id]
  return typeof text==='string'&&text.trim()?text:null
}
export default function SelectionComment({ rec }) {
  const notes=horseComments(rec)
  const editorial=editorialComment(rec)
  return <div className="selection-comment" data-comment-style={STYLE.comment_style.version} data-comment-model={STYLE.model_file_sha256}>
    {editorial&&<p className="editorial-comment" data-editorial-comment={rec.race_id}>{editorial}</p>}
    <h3>選定理由</h3>
    {notes.length?notes.map((h,i)=><p className="horse-comment" key={h.umaban}><strong><span className="comment-mark" data-mark={markForHorse(rec,h,i)}>{markForHorse(rec,h,i)}</span>{h.name}</strong><span>　{h.text}</span></p>):<p>保存された選定馬の情報がなく、寸評は用意できません。</p>}
  </div>
}
