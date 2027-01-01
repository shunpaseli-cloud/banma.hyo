// 3歳以下を含むレース向けの 29+信号モデル。learned_model.json は読まない。
// 発効日より前、全頭4歳以上、年齢欠測は適用しない。単勝人気・オッズは使わない。
// 履歴はカレンダー日単位（同日の先行レースは見ない）。係数の学習期間は 2026-11-07 まで。
import HIST from './data/y_signals_history.json' with { type: 'json' }
import P9 from './data/learned_model_y_signals_p9.json' with { type: 'json' }
import { applyModel, featureContribs, dateOf } from './learnCore.js'
import { parseClass } from './cardScoreAge4.js'
import { YMODEL, Y_EFFECTIVE_FROM, Y_RAIN_TH, starters, isYRace, ySignalsEligible } from './ySignalsGate.js'

export { YMODEL, HIST, Y_EFFECTIVE_FROM, Y_RAIN_TH, starters, isYRace, ySignalsEligible }
export const Y_SIGNAL_EXTRAS = YMODEL.extra_features
export const Y_FEATURES = YMODEL.features
export { P9 as YMODEL_P9 }

/** +9案（y-signals-p9-v1, 2026-12-04〜, t399u）: 発走前の水分ゲート ≥3.0% で重馬場交互作用モデル([x,x])、
 *  ≥1.8% で自レース公式水分ラベルの雨モデル、それ以外は通常モデル（係数は本番 y_signals final と同一）。
 *  ゲートの水分は本番と同じ値（公式実測 > v2保存値 > v1推定）。並行保存 +9 の採点フックと同じ分岐。 */
export function ySignalsP9Pack(moist, model = P9) {
  const g = moist == null ? NaN : +moist
  if (Number.isFinite(g) && g >= model.heavy_threshold && model.heavy_int?.finish) return { m: model.heavy_int.finish, kind: 'y_signals_p9_heavy', rain: true, heavy: true, names: model.heavy_int_features }
  if (Number.isFinite(g) && g >= model.moisture_threshold && model.rain_final?.finish) return { m: model.rain_final.finish, kind: 'y_signals_p9_rain', rain: true, heavy: false, names: model.features }
  if (model.final?.finish) return { m: model.final.finish, kind: 'y_signals_p9', rain: false, heavy: false, names: model.features }
  return null
}

export function ySignalsPack(moist, model = YMODEL) {
  const rain = moist != null && Number.isFinite(+moist) && +moist >= (model.moisture_threshold ?? Y_RAIN_TH)
  if (rain && model.rain_final?.finish) return { m: model.rain_final.finish, kind: 'y_signals_rain', rain: true }
  if (model.final?.finish) return { m: model.final.finish, kind: 'y_signals', rain: false }
  return null
}

function priorStarts(name, date) {
  const rows = HIST.starts[name]
  if (!rows) return []
  return rows.filter(r => dateOf(r[0]) < date)
}

/** 現行レースのクラス。カード名、class欄、保存履歴の順で読む。 */
export function classOfRace(race) {
  if (race?.ctype) return { ctype: race.ctype, cval: race.cval ?? null }
  for (const n of [race?.name, race?.race_name, race?.class, race?.pdf_heading, race?.subtitle]) {
    if (!n) continue
    const p = parseClass(n)
    if (p.ctype) return p
  }
  const saved = race?.race_id && HIST.races[race.race_id]
  if (saved && saved[0]) return { ctype: saved[0], cval: saved[1] }
  return { ctype: null, cval: null }
}

export function yExtraVec(entry, race, { date, moist, last5, curClass, bandMeans } = {}) {
  const d = date || race.race_date || dateOf(race.race_id)
  const hist = priorStarts(entry.name, d)
  let form_last1 = NaN
  if (hist.length) {
    const [, fin, n] = hist[hist.length - 1]
    if (fin >= 1) form_last1 = n > 1 ? (n - fin) / (n - 1) : 1
  }
  let top3_streak = 0
  for (let i = hist.length - 1; i >= 0; i--) {
    const fin = hist[i][1]
    if (fin >= 1 && fin <= 3) top3_streak++
    else break
  }
  let class_up = NaN, class_down = NaN
  const cur = curClass || classOfRace(race)
  if (hist.length) {
    const prev = HIST.races[hist[hist.length - 1][0]]
    if (prev && cur?.ctype && prev[0] && prev[0] === cur.ctype && prev[1] != null && cur.cval != null) {
      if (cur.cval < prev[1]) { class_up = 1; class_down = 0 }
      else if (cur.cval > prev[1]) { class_up = 0; class_down = 1 }
      else { class_up = 0; class_down = 0 }
    }
  }
  const wet = moist != null && Number.isFinite(+moist) && +moist >= Y_RAIN_TH
  const wet_x = Number.isNaN(class_up) ? NaN : (wet && class_up === 1 ? 1 : 0)
  const form_slope = Number.isNaN(form_last1) || last5 == null || !Number.isFinite(+last5) ? NaN : form_last1 - +last5
  const age = entry.age == null ? NaN : +entry.age
  const sled = entry.sled_weight == null || entry.sled_weight === '' ? NaN : +entry.sled_weight
  const band = Number.isNaN(age) ? 'unk' : (age <= 3 ? 'Y' : 'O')
  const means = bandMeans || sledBandMeans(race)
  const sled_rel = means[band] != null && !Number.isNaN(sled) ? sled - means[band] : NaN
  return [form_last1, form_slope, top3_streak, class_up, class_down, wet_x, sled_rel]
}

export function sledBandMeans(race) {
  const bands = { Y: [], O: [] }
  for (const e of starters(race)) {
    if (e.age == null || !Number.isFinite(+e.age)) continue
    if (e.sled_weight == null || e.sled_weight === '' || !Number.isFinite(+e.sled_weight)) continue
    bands[+e.age <= 3 ? 'Y' : 'O'].push(+e.sled_weight)
  }
  const means = {}
  for (const [b, vs] of Object.entries(bands)) if (vs.length) means[b] = vs.reduce((a, c) => a + c, 0) / vs.length
  return means
}

/** 29特徴ベクトル x に信号7列を足してスコア化する。past_form は触らない。 */
export function applyYSignals(x29, entry, race, { date, moist } = {}) {
  const d = date || race.race_date || dateOf(race.race_id)
  const p9 = d && d >= (P9.effective_from_race_date || '9999') ? ySignalsP9Pack(moist) : null
  const pack = p9 || ySignalsPack(moist)
  if (!pack) return null
  const curClass = classOfRace(race)
  const bandMeans = sledBandMeans(race)
  const last5 = x29?.[17]
  const ex = yExtraVec(entry, race, { date, moist, last5, curClass, bandMeans })
  const x = [...x29, ...ex]
  const xx = pack.heavy ? [...x, ...x] : x
  const finish = applyModel(pack.m, xx)
  const top = featureContribs(pack.m, xx, pack.names || Y_FEATURES).filter(c => c.contrib > 0).slice(0, 5)
    .map(c => ({ name: c.name, contrib: +c.contrib.toFixed(4), value: +(+c.value).toFixed(4) }))
  return { finish_score: finish, extras: ex, kind: pack.kind, rain: pack.rain, top_contribs: top }
}
