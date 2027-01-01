const memory = new Map(); globalThis.localStorage = { getItem: k => memory.get(k) ?? null, setItem: (k, v) => memory.set(k, String(v)), removeItem: k => memory.delete(k) }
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
  if (!s) { diff.push([r.race_id, 'nosaved']); continue }
  const a = r.selection_meta?.top3?.map(h => h.umaban).join('-'), b = s.selection_meta?.top3?.map(h => h.umaban).join('-')
  if (a === b) same++; else diff.push([r.race_id, a, b, r.selection_meta?.box_method, s.selection_meta?.box_method])
  if (r.moisture?.model_selection_pct !== s.moisture?.model_selection_pct || r.moisture?.feature_estimate_pct !== s.moisture?.feature_estimate_pct) moistDiff++
  if (r.recommended !== s.recommended) recDiff++
}
console.log('cards', cards.length, 'rows', rows.length, 'saved', Object.keys(saved).length, 'status', JSON.stringify([...new Set(rows.map(r => r.prediction_status))]), 'same box', same, 'moist diff', moistDiff, 'rec diff', recDiff)
console.log(JSON.stringify(diff.slice(0, 40)))
const r0 = rows[0]
console.log(JSON.stringify({keys: Object.keys(r0), sm: r0.selection_meta, conf: r0.confidence, rec: r0.recommended, moist: r0.moisture}, null, 0).slice(0, 3000))
const st = {}
for (const r of rows) { const d = r.race_date; st[d] ||= { n: 0, wm: 0, cardMeasured: 0, savedMeasured: 0, savedSrc: {}, v2: 0 }; st[d].n++; if (r.prediction_status !== 'available') st[d].wm++; const c = cards.find(x => x.race_id === r.race_id); if (c.track_moisture != null) st[d].cardMeasured++; const s = saved[r.race_id]; if (s?.moisture?.measured_pct != null) st[d].savedMeasured++; st[d].savedSrc[s?.moisture?.source] = (st[d].savedSrc[s?.moisture?.source] || 0) + 1; if (v2[r.race_id]) st[d].v2++ }
console.log(JSON.stringify(st))
console.log('v2 keys', Object.keys(v2).length, JSON.stringify(Object.entries(v2).slice(0,2)))
