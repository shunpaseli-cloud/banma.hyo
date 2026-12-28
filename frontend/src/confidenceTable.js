// Confidence-only application of the exact original recommendation/table implementation.
import {buildSelection} from './boxSelection.js'
import {applyAge3GateToRecommendation} from './age3TwoConditionGate.js'
import METHOD from './data/confidence_table_meta.json'
export {METHOD}
export function replaceConfidence(row,race,{at=new Date().toISOString(),laterCards=[]}={}){
 if(row.prediction_status!=='available')return row
 // Keep the saved effective moisture and saved horse scores: never regenerate a past prediction.
 const legacy=buildSelection({...race,track_moisture:row.selection_meta.track_moisture},row.predictions,{laterCards,legacyGate:true})
 // 保存行が ≤3歳2条件ゲートで生成されていれば、ゲート適用後の推奨/見送りと照合する（従来判定の保存行は従来どおり照合）。
 const savedGate=!!row.selection_meta?.age3_two_condition_gate?.applied
 if(!savedGate){
  const recommendation=legacy
  if(recommendation.recommended!==row.recommended||JSON.stringify(recommendation.selection_meta.top3)!==JSON.stringify(row.selection_meta.top3)||recommendation.selection_meta.axis?.horse_id!==row.selection_meta.axis?.horse_id)throw new Error('Confidence-only migration attempted to change horse selection: '+row.race_id)
  const {confidence_status,...saved}=row
  return {...saved,...recommendation,confidence_saved_at:at,confidence_timing:row.scheduled_start_at?(Date.parse(at)<Date.parse(row.scheduled_start_at)?'prestart':'postrace'):'unknown'}
 }
 const recommendation=applyAge3GateToRecommendation({...race,track_moisture:row.selection_meta.track_moisture},row.predictions,legacy)
 if(recommendation.recommended!==row.recommended||JSON.stringify(recommendation.selection_meta.top3)!==JSON.stringify(row.selection_meta.top3)||recommendation.selection_meta.axis?.horse_id!==row.selection_meta.axis?.horse_id)throw new Error('Confidence-only migration attempted to change horse selection: '+row.race_id)
 const {confidence_status,...saved}=row
 // ゲート生成行: 推奨/見送り・選定理由・ゲート情報は保存値を保持（自信度だけ更新）。
 const merged={...saved,...recommendation,recommended:saved.recommended,selection_comment:saved.selection_comment,confidence_saved_at:at,confidence_timing:row.scheduled_start_at?(Date.parse(at)<Date.parse(row.scheduled_start_at)?'prestart':'postrace'):'unknown'}
 merged.selection_meta={...merged.selection_meta,recommended:saved.selection_meta?.recommended,gate_skip:saved.selection_meta?.gate_skip,gate_reason:saved.selection_meta?.gate_reason,confidence:merged.confidence,age3_two_condition_gate:saved.selection_meta.age3_two_condition_gate}
 return merged
}
