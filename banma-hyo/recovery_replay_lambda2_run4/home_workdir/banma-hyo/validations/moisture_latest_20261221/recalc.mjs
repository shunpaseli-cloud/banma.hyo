import fs from 'node:fs/promises'
import { createHash } from 'node:crypto'
const ROOT = '/home/workdir/banma-hyo/validations/sel_pick_deploy_20261217/repo/frontend'
const W = '/home/workdir/banma-hyo/validations/moisture_latest_20261221'
const read = n => fs.readFile(ROOT + '/src/data/' + n, 'utf8').then(JSON.parse)
const races = await read('races_from_pdf.json')
const oldSnap = await read('prediction_snapshot.json')
const log = JSON.parse(await fs.readFile(W + '/moisture_log_copy.json'))
const raw = oldSnap.meta.weather.raw
const memory = new Map()
globalThis.localStorage = { getItem: k => memory.get(k) ?? null, setItem: (k, v) => memory.set(k, String(v)), removeItem: k => memory.delete(k) }
const { createServer } = await import(ROOT + '/node_modules/vite/dist/node/index.js')
const server = await createServer({ root: ROOT, logLevel: 'error', optimizeDeps: { noDiscovery: true, include: [] }, server: { middlewareMode: true } })
const NOW = '2026-12-21T12:15:00+09:00'
const out = {}
try {
  const { calculateRows } = await server.ssrLoadModule('/src/calculateSnapshot.js')
  const { effectiveV2Map } = await server.ssrLoadModule('/src/moistureV2.js')
  const ids = new Set(races.map(r => r.race_id))
  const v2all = effectiveV2Map(log, ids)
  const d21 = Object.fromEntries(Object.entries(v2all).filter(([k]) => k.startsWith('20261221')))
  console.log('v2 map size', Object.keys(v2all).length, 'for 12/21', JSON.stringify(Object.fromEntries(Object.entries(d21).map(([k,v])=>[k,v.value+'/'+v.stage]))))
  const v1d21 = Object.fromEntries(Object.keys(d21).map(k => [k, { value: log.races[k].predicted_moisture, stage: 'stage1_v1_ref', saved_at: log.races[k].prediction_saved_at, model_version: 'v1', fallback: false }]))
  out.base_nov2 = calculateRows(races, raw, NOW)
  out.v2_1221only = calculateRows(races, raw, NOW, { moistureV2: d21 })
  out.v2_all = calculateRows(races, raw, NOW, { moistureV2: v2all })
  out.v1_1221only = calculateRows(races, raw, NOW, { moistureV2: v1d21 })
  // what-if: band gate switched to stage1 for 12/21 (race.band_prevday override)
  const racesBand = races.map(r => r.race_date === '2026-12-21' && d21[r.race_id] ? { ...r, band_prevday: { race_date: '2026-12-21', band_source: 'prevday', yhat: d21[r.race_id].value, band: 'whatif_stage1' } } : r)
  out.v2_1221_bandstage1 = calculateRows(racesBand, raw, NOW, { moistureV2: d21 })
  out.base_bandstage1 = calculateRows(racesBand, raw, NOW)
} finally { await server.close() }
await fs.writeFile(W + '/recalc_variants.json', JSON.stringify(out))
console.log('done', Object.keys(out))
