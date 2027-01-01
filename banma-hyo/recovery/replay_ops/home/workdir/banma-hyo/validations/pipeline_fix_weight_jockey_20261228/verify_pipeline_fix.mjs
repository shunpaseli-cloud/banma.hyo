// verify_pipeline_fix.mjs — 本番カード期間（252R / 内数228R）の修正前後 A/B 検証（読み取り専用。NARへのアクセスなし）
// 使い方: node verify_pipeline_fix.mjs
const memory = new Map(); globalThis.localStorage = { getItem: k => memory.get(k) ?? null, setItem: (k, v) => memory.set(k, String(v)), removeItem: k => memory.delete(k) }
import fs from 'node:fs'
import { buildCards, dayWeights, savedRows } from './_inputs.mjs'

const W = '/home/workdir/banma-hyo/validations/pipeline_fix_weight_jockey_20261228'
const DATA = W + '/repo/frontend/src/data'
const J = p => JSON.parse(fs.readFileSync(p, 'utf8'))
const OUT = W + '/_card_runs'
fs.mkdirSync(OUT, { recursive: true })

// ---------- 入力カード ----------
const base = buildCards()
const RES = J(DATA + '/results_from_pdf.json').races

// 当日計量値: day_weights 19日 + 12/12（保存HTMLが無いため results_from_pdf の当日結果馬体重で代替）+ 11/14 results_from_pdf
const DW = dayWeights()
const dayW = {}
for (const [k, v] of Object.entries(DW)) { dayW[k] = { bw: v.bw, name: v.name, src: 'day_weights' } }
for (const dd of ['20261114', '20261212']) {
  for (const [rid, rows] of Object.entries(RES)) if (rid.startsWith(dd)) for (const q of rows) {
    if (q.body_weight != null && +q.body_weight > 0) dayW[rid + '|' + q.umaban] = { bw: +q.body_weight, name: q.name, src: 'results_from_pdf:' + dd }
  }
}
function withDayWeights(cards) {
  const stat = { entries: 0, day: 0, missing: 0, missing_list: [], name_mismatch: [], by_src: {} }
  const out = cards.map(r => ({ ...r, entries: r.entries.map(e => {
    stat.entries++
    const d = dayW[r.race_id + '|' + e.umaban]
    if (d && d.bw != null && +d.bw > 0) {
      stat.day++
      stat.by_src[d.src] = (stat.by_src[d.src] || 0) + 1
      if (d.name && String(d.name).replace(/\s/g, '') !== String(e.name).replace(/\s/g, '')) stat.name_mismatch.push([r.race_id, e.umaban, e.name, d.name])
      return { ...e, body_weight: +d.bw, body_weight_source: 'day_official' }
    }
    stat.missing++
    stat.missing_list.push([r.race_id, e.umaban, e.name, e.status])
    return { ...e, body_weight: null, body_weight_source: 'unpublished' }
  }) }))
  return { cards: out, stat }
}
const dayApplied = withDayWeights(base)
const prenight = base.map(r => ({ ...r, entries: r.entries.map(e => ({ ...e, body_weight: null, body_weight_source: 'unpublished' })) }))

// ---------- 気象入力（全条件で同一）＋保存済み水分（全条件で同一） ----------
const raw0 = J('/home/workdir/banma-hyo/validations/feature29_leak_audit_20261227/weather_snapshot_raw.json')
const log = J('/workspace/banma-moisture-state/moisture_prediction_log.json')
const days = {}
for (const r of Object.values(log.races)) for (const [d, v] of Object.entries(r.inputs || {})) days[d] = v
const daily = { time: [...raw0.daily.time], precipitation_sum: [...raw0.daily.precipitation_sum], relative_humidity_2m_mean: [...raw0.daily.relative_humidity_2m_mean], et0_fao_evapotranspiration: [...raw0.daily.et0_fao_evapotranspiration] }
const filled = []
for (const d of Object.keys(days).sort()) if (!daily.time.includes(d)) {
  daily.time.push(d); daily.precipitation_sum.push(days[d].precipitation_sum); daily.relative_humidity_2m_mean.push(days[d].relative_humidity_2m_mean); daily.et0_fao_evapotranspiration.push(days[d].et0_fao_evapotranspiration); filled.push(d)
}
const raw = { ...raw0, daily }
const saved = Object.fromEntries(savedRows().map(r => [r.race_id, r]))
function injectSavedMoisture(cards) {
  let n = 0
  const out = cards.map(r => { const m = saved[r.race_id]?.moisture?.model_selection_pct; if (m != null) { n++; return { ...r, track_moisture: m } } return r })
  return { cards: out, n }
}

const CONDS = [
  ['before', W + '/_variants/before_audit', 'orig'],
  ['after_all', W + '/repo/frontend', 'day'],
  ['after_y_only', W + '/_variants/after_y_only', 'day'],
  ['weight_only', W + '/_variants/weight_only', 'day'],
  ['jockey_only', W + '/_variants/jockey_only', 'orig'],
  ['after_prenight_null', W + '/repo/frontend', 'null'],
]
const summary = { day_weight_application: dayApplied.stat, weather_days_filled_from_moisture_log: filled, conditions: {} }
for (const [name, root, input] of CONDS) {
  const cs = await import(root + '/src/calculateSnapshot.js')
  const cards = input === 'day' ? dayApplied.cards : input === 'null' ? prenight : base
  const inj = injectSavedMoisture(cards)
  globalThis.__FEATURE_AUDIT__ = []
  const rows = cs.calculateRows(structuredClone(inj.cards), raw, '2026-12-28T04:00:00+09:00', {})
  const audit = globalThis.__FEATURE_AUDIT__
  globalThis.__FEATURE_AUDIT__ = null
  const slim = rows.map(r => ({ race_id: r.race_id, race_date: r.race_date, status: r.prediction_status, recommended: r.recommended, confidence: r.confidence,
    confidence_label: r.selection_meta?.confidence_label ?? null, box_method: r.selection_meta?.box_method ?? null, box_method_reason: r.selection_meta?.box_method_reason ?? null,
    top3: r.selection_meta?.top3?.map(h => h.umaban) ?? null, model: r.model ?? null, moist: r.moisture?.model_selection_pct ?? null, feat_moist: r.moisture?.feature_estimate_pct ?? null,
    scores: (r.predictions || []).map(p => [p.horse_id, p.score]) }))
  fs.writeFileSync(OUT + '/' + name + '.json', JSON.stringify({ rows: slim, audit }))
  const status = {}
  for (const r of rows) status[r.prediction_status] = (status[r.prediction_status] || 0) + 1
  let sameBox = 0, moistSame = 0
  for (const r of slim) { const s = saved[r.race_id]; if (s && JSON.stringify(r.top3) === JSON.stringify(s.selection_meta?.top3?.map(h => h.umaban))) sameBox++; if (s && r.moist === s.moisture?.model_selection_pct) moistSame++ }
  summary.conditions[name] = { root: root.replace(W + '/', ''), input, injected_saved_moisture: inj.n, status, audit_rows: audit.length, same_box_as_saved: sameBox, model_moisture_same_as_saved: moistSame }
  console.log(name, JSON.stringify(summary.conditions[name]))
}
fs.writeFileSync(OUT + '/run_summary.json', JSON.stringify(summary, null, 1))
console.log(JSON.stringify({ day: { ...dayApplied.stat, missing_list: dayApplied.stat.missing_list.slice(0, 40) }, filled }))
