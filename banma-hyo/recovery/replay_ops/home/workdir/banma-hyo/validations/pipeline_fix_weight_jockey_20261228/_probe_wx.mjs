const memory = new Map(); globalThis.localStorage = { getItem: k => memory.get(k) ?? null, setItem: (k, v) => memory.set(k, String(v)), removeItem: k => memory.delete(k) }
import fs from 'node:fs'
import { buildCards, savedRows } from './_inputs.mjs'
const root = process.argv[2]
const cs = await import(root + '/src/calculateSnapshot.js')
const mv2 = await import(root + '/src/moistureV2.js')
const cards = buildCards()
const saved = Object.fromEntries(savedRows().map(r => [r.race_id, r]))
const log = JSON.parse(fs.readFileSync('/workspace/banma-moisture-state/moisture_prediction_log.json','utf8'))
const v2 = mv2.effectiveV2Map(log, new Set(cards.map(r => r.race_id)))
const cands = {}
const add = (name, raw) => { if (raw?.daily?.time) cands[name] = raw }
add('leak_audit', JSON.parse(fs.readFileSync('/home/workdir/banma-hyo/validations/feature29_leak_audit_20261227/weather_snapshot_raw.json','utf8')))
for (const f of ['posthoc_2026-11-14', 'posthoc_2026-12-12', 'posthoc_2026-12-19']) { const m = JSON.parse(fs.readFileSync('/home/workdir/banma-hyo/validations/pipeline_fix_weight_jockey_20261228/repo/frontend/src/data/posthoc/' + f + '.json')); add(f, m.meta?.weather?.raw || m.meta?.weather) }
for (const [k, f] of Object.entries(log.forecasts)) add('log_' + k.slice(0, 6) + '_' + (f.fetched_at || ''), f.raw || f)
// per-day inputs from moisture log races
const byDate = {}
for (const r of Object.values(log.races)) if (r.inputs) byDate[r.date] = r.inputs
const days = {}
for (const inp of Object.values(byDate)) for (const [d, v] of Object.entries(inp)) days[d] = v
const ks = Object.keys(days).sort()
add('log_inputs_union', { daily: { time: ks, precipitation_sum: ks.map(d => days[d].precipitation_sum), relative_humidity_2m_mean: ks.map(d => days[d].relative_humidity_2m_mean), et0_fao_evapotranspiration: ks.map(d => days[d].et0_fao_evapotranspiration) } })
const dates = [...new Set(cards.map(r => r.race_date))].sort()
const table = {}
for (const [name, raw] of Object.entries(cands)) {
  const rows = cs.calculateRows(cards, raw, '2026-12-28T04:00:00+09:00', { moistureV2: v2 })
  for (const r of rows) {
    const s = saved[r.race_id]
    const ok = r.prediction_status === 'available' && r.moisture?.model_selection_pct === s.moisture?.model_selection_pct && r.moisture?.feature_estimate_pct === s.moisture?.feature_estimate_pct
    const box = r.selection_meta?.top3?.map(h => h.umaban).join('-') === s.selection_meta?.top3?.map(h => h.umaban).join('-')
    table[r.race_date] ||= {}
    table[r.race_date][name] ||= { m: 0, b: 0, n: 0 }
    table[r.race_date][name].n++
    if (ok) table[r.race_date][name].m++
    if (box) table[r.race_date][name].b++
  }
}
for (const d of dates) {
  const best = Object.entries(table[d]).map(([n, v]) => `${n}:m${v.m}/b${v.b}`).filter(s => !/:m0\/b0$/.test(s))
  console.log(d, best.join('  '))
}
