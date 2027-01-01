// 4歳以上平場（非重賞・全頭4歳以上）の三連単3頭BOX: 出走表17特徴 + Elo相対(R5) の PL モデル（age4-elo-r5-v1, t399u, 2026-12-04〜）。
// 並行保存 AGE4_ELO（/workspace/banma_shadow）と同じ凍結モデル（2026-11 月次、学習は 2026-11-01 より前の pure_O）。
// 履歴は同梱の公式確定成績（history_through 以前の開催日のみ）。当日・同日先行レースの結果、人気・オッズ、馬体重は使わない。
// 点数(6点)・購入/見送り・自信度は従来どおり29特徴の軸（呼び出し側 boxSelection.js が BOX の3頭だけ差し替える）。
import MODEL from './data/learned_model_age4_elo.json' with { type: 'json' }
// 同梱履歴(〜2026-11-30)は過去日付の再現テスト用に不変のまま保持し、12/01〜12/19確定84Rを反映した更新版を 2026-12-20 以降で使う（gradedScoreAge4.js と同形式）。
import HISTORY_BUNDLED from './data/card_history_age4_elo.json' with { type: 'json' }
import ELO_BUNDLED from './data/elo_age4.json' with { type: 'json' }
import HISTORY_R from './data/card_history_age4_elo_r20261219.json' with { type: 'json' }
import ELO_R from './data/elo_age4_r20261219.json' with { type: 'json' }
const HISTORY = HISTORY_BUNDLED
const ELO = ELO_BUNDLED
import HISTORY_R20 from './data/card_history_age4_elo_r20261220.json' with { type: 'json' }
import ELO_R20 from './data/elo_age4_r20261220.json' with { type: 'json' }
// 12/20確定12Rを反映した更新版（history_through 2026-12-20）は 2026-12-21 以降で使う。2026-12-20 は r20261219 版のまま（保存済み予想の再現を変えない）。
export const AGE4_ELO_HISTORY_REFRESH = { card: HISTORY_R, elo: ELO_R }
export const AGE4_ELO_HISTORY_REFRESH_R20 = { card: HISTORY_R20, elo: ELO_R20 }
export const eloHistoriesFor = date => date && date > HISTORY_R20.history_through && date > ELO_R20.history_through
  ? { hist: HISTORY_R20, elo: ELO_R20 }
  : date && date > HISTORY_R.history_through && date > ELO_R.history_through
  ? { hist: HISTORY_R, elo: ELO_R }
  : { hist: HISTORY_BUNDLED, elo: ELO_BUNDLED }
// SEL_PICK（2026-12-19〜）: 同じ19特徴・Elo・履歴のまま、PL 係数だけを季節別 O_H50（季節内レース重み1・季節外0.5、2026-12 月次 walk-forward）に差し替える。
import MODEL_H50 from './data/learned_model_age4_elo_h50.json' with { type: 'json' }
import { ageType, parseClass, cardFeatures, plBox, isScratched } from './cardScoreAge4.js'
import { isMemrobo } from './memrobo.js'
import { applyClassUpWet, classUp, gateMoisture, classupConfigFor } from './age4ClassUpWet.js'

export const AGE4_ELO = MODEL
export const AGE4_ELO_H50 = MODEL_H50
/** SEL_PICK O_H50 を使うか。false にすると全日付で age4-elo-r5-v1（凍結 2026-11 モデル）に戻る。 */
export const AGE4_H50_ENABLED = true
/** レース日付の月で季節を決める（冬=12〜2月、春夏=3〜11月）。 */
export function seasonOf(date) { const m = +String(date ?? '').slice(5, 7); return m === 12 || m === 1 || m === 2 ? 'winter' : 'spring_summer' }
/** レース日に使う ≥4歳平場 PL モデル。effective_from_race_date（2026-12-19）以降は季節別 O_H50 の係数、それより前は従来モデル。適用可否の判定日（2026-12-04〜）は従来モデルのまま。 */
export function age4ModelFor(date, { h50 = MODEL_H50, base = MODEL, enabled = AGE4_H50_ENABLED } = {}) {
  if (!enabled || !h50 || !date || date < h50.effective_from_race_date) return base
  const season = seasonOf(date), sm = h50.season_models?.[season]
  if (!sm || sm.beta?.length !== h50.features.length || h50.features.join() !== base.features.join()) return base
  return { ...base, version: h50.version + '-' + season, features: h50.features, mu: h50.mu, sd: h50.sd, beta: sm.beta, elo_cols: h50.elo_cols, season, base_version: base.version, h50_effective_from_race_date: h50.effective_from_race_date }
}
const nk = s => String(s ?? '').normalize('NFKC')
const ek = s => nk(s).replace(/[\s\u3000]/g, '')

/** 発走日 D 時点の Elo（history_through 以前の開催日だけで更新済み）。同名は生年=D年-年齢で照合、複数なら生年の早い方、該当なし→初期値。 */
export function eloOf(name, age, date, elo = ELO) {
  const c = elo.horses[ek(name)]
  if (!c || age == null || !Number.isFinite(+age)) return { r: elo.r0, found: false }
  const y = +date.slice(0, 4) - +age
  const m = c.filter(([b]) => b && b !== 'None' && +b.slice(0, 4) === y).sort((a, b) => (a[0] < b[0] ? -1 : 1))
  return m.length ? { r: m[0][1], found: true } : { r: elo.r0, found: false }
}

/** R5_elo: [(自馬 − 他馬平均)/100, (自馬 − 他馬上位3頭平均)/100]（出走予定馬のみ）。 */
export function eloRelative(ratings) {
  return ratings.map((v, i) => {
    const o = ratings.filter((_, j) => j !== i)
    if (!o.length) return [0, 0]
    const top = [...o].sort((a, b) => b - a).slice(0, 3)
    return [(v - o.reduce((s, x) => s + x, 0) / o.length) / 100, (v - top.reduce((s, x) => s + x, 0) / top.length) / 100]
  })
}

export function eloUtilities(rows, model = MODEL) {
  return rows.map(r => model.features.reduce((s, k, i) => s + ((r.f[k] - model.mu[i]) / model.sd[i]) * model.beta[i], 0))
}

/** レース単位の判定と BOX。eligible=false のときは理由のみ返す（呼び出し側は従来の card_score_age4 / 29特徴へ戻す）。 */
export function eloBoxAge4(race, { model, hist, elo, laterCards = [] } = {}) {
  if (!hist || !elo) { const h = eloHistoriesFor(race?.race_date); hist = hist ?? h.hist; elo = elo ?? h.elo }
  model = model ?? age4ModelFor(race?.race_date)
  if (!model) return { eligible: false, reason: 'age4_elo_model_missing' }
  const date = race.race_date
  if (!date || date < model.effective_from_race_date) return { eligible: false, reason: 'before_effective_date' }
  if (date <= hist.history_through || date <= elo.history_through) return { eligible: false, reason: 'age4_elo_history_not_prior' }
  const type = ageType(race)
  if (type !== 'pure_O') return { eligible: false, reason: type === 'unknown' ? 'age_or_sled_missing' : type, age_type: type }
  let cls = parseClass(race.name)
  if (!cls.ctype && race.race_class_raw) cls = parseClass(race.race_class_raw)
  if (!cls.ctype) return { eligible: false, reason: 'age4_elo_class_missing', age_type: type }
  const rows = cardFeatures(race, cls, hist)
  if (rows.length < 3) return { eligible: false, reason: 'age4_elo_fewer_than_3', age_type: type }
  // 同梱履歴の後〜前日の開催に出走した候補馬がいれば、その成績・Elo更新が未反映なので適用しない（当日結果は使わない）
  const through = hist.history_through < elo.history_through ? hist.history_through : elo.history_through
  const gap = laterCards.filter(r => r.race_date > through && r.race_date < date)
  const gapHorses = new Set(gap.flatMap(r => (r.entries || []).filter(e => !isScratched(e)).map(e => nk(e.name))))
  const gapNames = rows.filter(r => gapHorses.has(nk(r.name))).map(r => r.name)
  if (gapNames.length) return { eligible: false, reason: 'age4_elo_history_gap', age_type: type, history_gap_horses: gapNames, history_through: through }
  const st = (race.entries || []).filter(e => !isScratched(e))
  const ent = new Map(st.map(e => [+e.umaban, e]))
  const er = rows.map(r => { const e = ent.get(r.umaban); return eloOf(e.name, e.age, date, elo) })
  const rel = eloRelative(er.map(x => x.r))
  rows.forEach((r, i) => { model.elo_cols.forEach((k, j) => { r.f[k] = rel[i][j] }) })
  const u0 = eloUtilities(rows, model)
  // age4-classup-wet: 帯水分≥1.8%のときだけ u −= COEF × z(class_up)。それ以外は u0 のまま。
  //   2026-12-14〜 v3-prevday-tiered（前日帯 yhat≥2.5 は w0.5、1.8〜2.5 は w0.25）、2026-12-13 v2-prevday（前日帯 yhat, w0.25）、2026-12-07〜12-12 v1（公式実測, w0.5）。classupConfigFor が日付と config フラグで選ぶ。
  const cu = rows.map(classUp)
  const ccfg = classupConfigFor(date)
  const gmv = gateMoisture(race, ccfg.band_source)
  const adj = { ...applyClassUpWet(u0, cu, { date, moisture: gmv.value, cfg: ccfg }), band_source: ccfg.band_source, band_value_source: gmv.source }
  const u = adj.u
  const mi = rows.findIndex(r => isMemrobo(r.name)), { set, mass, p } = plBox(u, mi >= 0 ? mi : null)
  const order = [...set].sort((a, b) => (mi >= 0 && a === mi ? -1 : mi >= 0 && b === mi ? 1 : u[b] - u[a] || a - b))
  const sorted = [...u].sort((a, b) => b - a)
  return {
    eligible: true, age_type: type, model_version: model.version, history_through: through, memrobo_forced: mi >= 0,
    box: order.map(i => ({ umaban: rows[i].umaban, name: rows[i].name, horse_id: rows[i].horse_id, card_rank: sorted.indexOf(u[i]) + 1 })),
    box_mass: mass,
    classup_wet: { version: ccfg.version, applied: adj.applied, reason: adj.reason, gate_moisture: adj.moisture ?? null, band_source: adj.band_source, band_value_source: adj.band_value_source, w: adj.w ?? ccfg.w, coef: adj.coef ?? ccfg.COEF, ...(gmv.band ? { band: gmv.band } : {}) },
    scores: rows.map((r, i) => ({ umaban: r.umaban, u: u[i], u_base: u0[i], class_up: cu[i], z_class_up: adj.z ? adj.z[i] : null, p: p[i], elo: +er[i].r.toFixed(3), elo_found: er[i].found, history: r.history })),
  }
}
