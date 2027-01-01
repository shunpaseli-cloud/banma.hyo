// ≤3歳を含むレース（Yレイヤー）× 前日帯 yhat≥2.7（重馬場寄り）だけの BOX スコア補正。
// age3-heavy-classup-v1-prevday（2026-12-13〜, 本番採用）。ばん馬表 ≤3歳 実験 A（/workspace/banma_exp_age3_heavy_prevday/）。
//   オーナー採用ルール（2026-12-13）: 確認期間の3層合計が本番255を1本でも上回れば即採用 → 256（≤3歳 121→122, ≥4歳平場130, 重賞4）。
//   帯: age4ClassUpWet.js と同じ前日帯 yhat = 0.777 + 0.485·L + 0.322·log1p(P0)（P0欠測は yhat=L）、band_prevday.json にカード作成時に保存した値。
//   補正: 最終スコア s_i（max(raw,0.001) − 0.05·min(連勝,3)、メムロは連勝免除）に s_i ← s_i + w × scale(Y) / sd_sel(z_class_up) × z_class_up_i を足す（符号 +）。
//   class_up = 前走と同系統クラス(ctype一致)で今回クラス値が小さい(=昇級)なら1、同じか降級なら0、前走なし/系統違いは欠損（ySignalsScore.yExtraVec の class_up と同一）。
//   z_class_up = レース内（出走予定馬）で標準化、欠損は統計から除き z=0、有効2頭未満またはSD=0なら全頭0（age4ClassUpWet.withinRaceZ と同一）。
// S2（当日1R補正）・当日公式実測・発走後情報・オッズ・人気は使わない。≥4歳平場・重賞には触れない。learned_model*.json は読まない。
// 前日帯が保存されていない日（L未確定）は補正しない。
import { gateMoisture, withinRaceZ } from './age4ClassUpWet.js'

export const AGE3_CLASSUP_HEAVY = Object.freeze({
  version: 'age3-heavy-classup-v1-prevday', effective_from_race_date: '2026-12-13', band_source: 'prevday',
  layer: 'Y (3歳以下を含むレース)', moisture_threshold: 2.7, feature: 'z_class_up', sign: 1, w: 0.5,
  scale_Y: 0.10303744911033072,        // 選定期間 Y の本番スコア(レース内SD)の中央値
  sd_sel_z_class_up: 0.9028185058628987, // 選定期間 Y 全頭の z_class_up の SD
  COEF: 0.05706432048147333,           // = 0.5 × scale_Y / sd_sel
  adoption_rule: '確認期間の3層合計的中が本番255を1本でも上回れば即採用（オーナー 2026-12-13）。ROI・有意差は参考。',
  confirmation: { period: '2025-01-01..2026-11-07', races: 3175, total_hits: 256, layers: { Y: 122, O_normal: 130, O_graded: 4 }, baseline_255: { Y: 121, O_normal: 130, O_graded: 4 } },
})

/** 補正量。applied=false のとき adj は全て0。classUps は出走予定馬ごとの 1/0/null/NaN（取消馬は null）。 */
export function age3ClassUpAdj(race, classUps, { date = race?.race_date, cfg = AGE3_CLASSUP_HEAVY } = {}) {
  const zeros = (classUps || []).map(() => 0)
  if (!date || date < cfg.effective_from_race_date) return { applied: false, reason: 'before_effective_date', adj: zeros }
  const g = gateMoisture(race, cfg.band_source)
  if (g.value == null || !Number.isFinite(+g.value)) return { applied: false, reason: 'band_moisture_unavailable', adj: zeros, band: g.band }
  if (+g.value < cfg.moisture_threshold) return { applied: false, reason: 'yhat_below_2.7', adj: zeros, yhat: +g.value, band: g.band }
  const z = withinRaceZ(classUps)
  return { applied: true, reason: 'age3_heavy_classup', yhat: +g.value, band: g.band, z, adj: z.map(v => cfg.sign * cfg.COEF * v) }
}
