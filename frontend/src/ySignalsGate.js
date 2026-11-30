// 適用判定だけ。履歴JSONは読み込まない（boxSelection のバンドル肥大を避ける）。
import YMODEL from './data/learned_model_y_signals.json' with { type: 'json' }
import { dateOf } from './learnCore.js'
import { isScratched } from './cardScoreAge4.js'

export { YMODEL }
export const Y_EFFECTIVE_FROM = YMODEL.effective_from_race_date
export const Y_RAIN_TH = YMODEL.moisture_threshold ?? 1.8

export function starters(race) {
  return (race.entries || []).filter(e => !isScratched(e))
}

/** 取消・除外を除く出走予定馬のうち1頭でも3歳以下。年齢欠測のレースは適用しない。 */
export function isYRace(race) {
  const st = starters(race)
  if (!st.length) return false
  if (st.some(e => e.age == null || !Number.isFinite(+e.age))) return false
  return st.some(e => +e.age <= 3)
}

export function ySignalsEligible(race, model = YMODEL, date = race.race_date || (race.race_id && dateOf(race.race_id))) {
  if (!model || !date) return false
  if (date < (model.effective_from_race_date || Y_EFFECTIVE_FROM)) return false
  return isYRace(race)
}
