import fs from 'node:fs'
import { buildCards, savedRows } from './_inputs.mjs'
const root = process.argv[2]
const cs = await import(root + '/src/calculateSnapshot.js')
const mv2 = await import(root + '/src/moistureV2.js')
const cards = buildCards()
const raw = JSON.parse(fs.readFileSync('/home/workdir/banma-hyo/validations/feature29_leak_audit_20261227/weather_snapshot_raw.json','utf8'))
const log = JSON.parse(fs.readFileSync('/workspace/banma-moisture-state/moisture_prediction_log.json','utf8'))
const v2 = mv2.effectiveV2Map(log, new Set(cards.map(r => r.race_id)))
const rows = cs.calculateRows(cards, raw, '2026-12-28T04:00:00+09:00', { moistureV2: v2 })
const saved = Object.fromEntries(savedRows().map(r => [r.race_id, r]))
let same = 0, diff = [], moistDiff = 0, recDiff = 0
for (const r of rows) {
  const s = saved[r.race_id]
  const a = r.selection_meta?.top3?.map(h => h.umaban).join('-'), b = s.selection_meta?.top3?.map(h => h.umaban).join('-')
  if (a === b) same++; else diff.push([r.race_id, a, b, r.selection_meta?.box_method, s.selection_meta?.box_method])
  if (r.moisture?.model_selection_pct !== s.moisture?.model_selection_pct || r.moisture?.feature_estimate_pct !== s.moisture?.feature_estimate_pct) moistDiff++
  if (r.recommended !== s.recommended) recDiff++
}
console.log('rows', rows.length, 'status', [...new Set(rows.map(r => r.prediction_status))], 'same box', same, 'moist diff', moistDiff, 'rec diff', recDiff)
console.log(diff.slice(0, 40))
