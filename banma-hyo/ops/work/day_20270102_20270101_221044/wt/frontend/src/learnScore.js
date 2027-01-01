// 本番の学習スコア: learned_model.json(オフライン学習)を起動時に読み込み、レース日 D に対し
//   D に開催結果がある日 → snapshots[D]（D より前の日だけで学習したモデル）
//   D が最終結果日より後 → final（同梱結果の全日で学習）
//   それ以外(ウォームアップ期間) → null（従来スコアにフォールバック）
// plus_hjz: horse/jockey win streak・rate と is_grade を特徴に含む（29列）
import MODEL from './data/learned_model.json' with { type: 'json' }
import RAIN from './data/learned_model_rain.json' with { type: 'json' }
import GRADE from './data/grade_races.json' with { type: 'json' }
import { estimateMoisture } from './moisture.js'
import { featureVec, applyModel, featureContribs, dateOf, finScore, histEntry, isGradeRace, winStreak, winRate } from './learnCore.js'
import { priorFinishes } from './prevFinish.js'
import RESULTS_PDF from './data/results_from_pdf.json' with { type: 'json' }
import BW_SUPPLEMENT from './data/body_weight_history_supplement.json' with { type: 'json' }
import { ySignalsEligible, applyYSignals } from './ySignalsScore.js'
import YMODEL from './data/learned_model_y_signals.json' with { type: 'json' }
import JH from './data/jockey_history.json' with { type: 'json' }
// 騎手履歴（pipeline-fix 2026-12-28）: 旧実装は import.meta.glob ガードでビルド後も cards が常に空になり、
// さらに past/*.json に着順が無いため騎手系5特徴が定数化していた。確定済み過去結果から作った
// jockey_history.json（scripts/build_jockey_history.py）を静的 import し、Vite バンドルでも Node でも同じ履歴を使う。
const JH_RACES = Object.keys(JH.races).sort().map(rid => {
  const [field, rows] = JH.races[rid]
  return { rid, date: dateOf(rid), field, rows: rows.map(([hi, ji, fin]) => ({ horse: JH.horses[hi], jockey: ji >= 0 ? JH.jockeys[ji] : null, finish: fin >= 1 ? fin : null })) }
})
const JH_DATES = JH_RACES.map(r => r.date)
/** date より前の開催日のレースだけ（同日先行レースは含めない＝学習時の日単位更新と同じ） */
function jockeyRacesBefore(date) {
  let lo = 0, hi = JH_DATES.length
  while (lo < hi) { const mid = (lo + hi) >> 1; if (JH_DATES[mid] < date) lo = mid + 1; else hi = mid }
  return JH_RACES.slice(0, lo)
}
const _jkCache = new Map()
/** 騎手 jk の「date より前」の騎乗（古い順）。finish は完走時のみ整数。 */
function jockeyRidesBefore(jk, date) {
  if (!jk) return []
  const key = `${jk}|${date}`
  if (_jkCache.has(key)) return _jkCache.get(key)
  const out = []
  for (const r of jockeyRacesBefore(date)) for (const q of r.rows) if (q.jockey === jk) out.push({ rid: r.rid, horse: q.horse, finish: q.finish, field: r.field })
  _jkCache.set(key, out)
  return out
}
const _horseCache = new Map()
/** 馬 horse の「date より前」の出走（古い順）。same_jockey_* 用。完走のみ。 */
function horseRidesBefore(horse, date) {
  const key = `${horse}|${date}`
  if (_horseCache.has(key)) return _horseCache.get(key)
  const out = []
  for (const r of jockeyRacesBefore(date)) for (const q of r.rows) if (q.horse === horse && q.finish != null) out.push({ y: finScore(q.finish, r.field), jk: q.jockey })
  _horseCache.set(key, out)
  return out
}
/** 過去走の騎手（race_id|馬名 → 騎手）。results_from_pdf.json に騎手列が無いため履歴から補う。 */
const JK_HIST = {}
for (const r of JH_RACES) for (const q of r.rows) if (q.jockey) JK_HIST[`${r.rid}|${q.horse}`] = q.jockey
export const JOCKEY_HISTORY_INFO = { through: JH.through, races: JH_RACES.length, rides: JH_RACES.reduce((s, r) => s + r.rows.length, 0) }

// 前走馬体重（prev-body-weight 2026-12-28）: 過去の公式レース結果の計量馬体重だけを使う。
// results_from_pdf.json（2026-04-17〜2026-12-20）＋ body_weight_history_supplement.json（2026-12-21 公式計量値）。
// 同じ馬の「レース日より前の開催日」のうち、正の公式馬体重がある最新の出走の値。無ければ null（学習平均で補完）。
// 当日計量馬体重（出馬表の body_weight）は参照しない。
const BW_HIST = {}
const addBw = (rid, rows) => { for (const q of rows || []) { const n = +q.body_weight; if (q.name && Number.isFinite(n) && n > 0) (BW_HIST[q.name] ||= []).push({ rid, bw: n }) } }
for (const [rid, rows] of Object.entries(RESULTS_PDF.races || {})) addBw(rid, rows)
for (const [rid, rows] of Object.entries(BW_SUPPLEMENT.races || {})) addBw(rid, rows)
for (const k in BW_HIST) BW_HIST[k].sort((a, b) => (a.rid < b.rid ? 1 : -1))
/** 前走公式馬体重。raceId の開催日より前の最新の正の公式馬体重。欠損・初出走は null。 */
export function prevBodyWeight(name, raceId) {
  const day = String(raceId || '').slice(0, 8)
  const l = BW_HIST[name]
  if (!l || !/^\d{8}$/.test(day)) return { body_weight: null, body_weight_source: 'prev_missing', prev_race_id: null }
  const hit = l.find(x => x.rid.slice(0, 8) < day)
  if (!hit) return { body_weight: null, body_weight_source: 'prev_missing', prev_race_id: null }
  return { body_weight: hit.bw, body_weight_source: 'prev_official', prev_race_id: hit.rid }
}
/** 互換名。当日計量値は使わず、前走公式馬体重を返す。 */
export function dayBodyWeight(e, raceId) {
  return prevBodyWeight(e?.name, raceId || e?.race_id)
}
export { MODEL, RAIN, GRADE }
export const RAIN_TH = RAIN.moisture_threshold
export function modelFor(date, moist) {
  const mo = moist ?? estimateMoisture(date) ?? 1.6
  if (mo >= RAIN_TH) { if (RAIN.snapshots[date]) return { m: RAIN.snapshots[date], asOf: date, kind: 'snapshot', model: 'rain', moist: mo }
    if (date > RAIN.last_result_date) return { m: RAIN.final, asOf: RAIN.last_result_date, kind: 'final', model: 'rain', moist: mo } }
  if (MODEL.snapshots[date]) return { m: MODEL.snapshots[date], asOf: date, kind: 'snapshot', model: 'normal', moist: mo }
  if (date > MODEL.last_result_date) return { m: MODEL.final, asOf: MODEL.last_result_date, kind: 'final', model: 'normal', moist: mo }
  return null
}
export function learnedPredict(race) {
  const date = race.race_date || dateOf(race.race_id), mm = modelFor(date, race.track_moisture != null ? +race.track_moisture : race.track_moisture_v2 != null ? +race.track_moisture_v2 : undefined); if (!mm) return null
  const n = race.entries.length, out = {}
  const g = isGradeRace(race.race_id, race.name || race.race_name, GRADE)
  const yOk = ySignalsEligible(race, YMODEL, date)
  for (const e of race.entries) {
    const hist = priorFinishes(e.name, race.race_id, 1e9).map(x => histEntry(finScore(x.finish, x.field), yOk ? JK_HIST[`${x.rid}|${e.name}`] : null, x.rid, x.sled_weight)).reverse()
    // 馬体重: 前走公式馬体重（レース日より前の最新の公式計量値）。欠損・初出走は null → モデルの学習平均で補完。当日計量値は使わない。
    const bw = prevBodyWeight(e.name, race.race_id)
    const ee = { ...e, body_weight: bw.body_weight }
    const rides = jockeyRidesBefore(e.jockey, date)
    const finished = rides.filter(q => q.finish != null)
    const jw = finished.map(q => q.finish === 1 ? 1 : 0)
    const x = yOk ? featureVec(ee, race.race_id, n, { jockeyCount: finished.length, jockey: e.jockey, hist, sameJockeyHist: horseRidesBefore(e.name, date), jockeyWins: jw, isGrade: g }) : featureVec(ee, race.race_id, n, { jockeyCount: 0, jockey: e.jockey, hist, jockeyWins: [], isGrade: g })
    if (globalThis.__FEATURE_AUDIT__) globalThis.__FEATURE_AUDIT__.push({ race_id: race.race_id, horse_id: e.horse_id, umaban: e.umaban, name: e.name, jockey: e.jockey, card_bw: e.body_weight ?? null, used_bw: bw.body_weight, body_weight_source: bw.body_weight_source, prev_body_weight_race_id: bw.prev_race_id, x: x.map(v => Number.isNaN(v) ? null : v), jockey_finished_rides: finished.length, model: mm.model })
    const hw = hist.map(q => q.y === 1)
    let finish = applyModel(mm.m.finish, x)
    let top = featureContribs(mm.m.finish, x).filter(c => c.contrib > 0).slice(0, 5)
      .map(c => ({ name: c.name, contrib: +c.contrib.toFixed(4), value: +(+c.value).toFixed(4) }))
    let scoreModel = null, classUpY = null
    if (yOk) {
      const ys = applyYSignals(x, e, race, { date, moist: mm.moist })
      if (ys) { finish = ys.finish_score; top = ys.top_contribs; scoreModel = ys.kind; classUpY = Number.isFinite(ys.extras?.[3]) ? ys.extras[3] : null }
    }
    out[e.horse_id] = {
      finish_score: finish,
      pred_time_sec: applyModel(mm.m.time, x),
      past_form: hist.length ? x[12] : null,
      horse_streak: winStreak(hw),
      horse_win_rate_10: winRate(hw, 10),
      jockey_streak: winStreak(jw),
      jockey_win_rate_100: winRate(jw, 100),
      is_grade: g,
      body_weight_used: bw.body_weight,
      body_weight_source: bw.body_weight_source,
      top_contribs: top,
      score_model: scoreModel,
      class_up_y: classUpY,
    }
  }
  return { byHorse: out, asOf: mm.asOf, kind: mm.kind, model: mm.model, moist: mm.moist, is_grade: g, y_signals: yOk }
}
export const fmtTime = s => s == null || !isFinite(s) ? '—' : `${Math.floor(s / 60)}:${(s % 60).toFixed(1).padStart(4, '0')}`
