// Audit-only: dump the 29-feature vectors exactly as production learnedPredict builds them (instrumented work_copy).
import fs from 'node:fs/promises'
import path from 'node:path'
import { createServer } from 'vite'
const [,, root, racesFile, outFile, weatherFile, v2log] = process.argv
const server = await createServer({ root, optimizeDeps: { noDiscovery: true, include: [] }, server: { middlewareMode: true }, cacheDir: path.join(root, '.vite-audit-cache') })
const memory = new Map(); globalThis.localStorage = { getItem: k => memory.get(k) ?? null, setItem: (k, v) => memory.set(k, String(v)), removeItem: k => memory.delete(k) }
try {
  const { calculateRows } = await server.ssrLoadModule('/src/calculateSnapshot.js')
  const lc = await server.ssrLoadModule('/src/learnCore.js')
  let races = JSON.parse(await fs.readFile(racesFile, 'utf8')); if (!Array.isArray(races)) races = races.races
  const raw = weatherFile && weatherFile !== '-' ? JSON.parse(await fs.readFile(weatherFile, 'utf8')) : null
  const generated = '2026-12-27T21:50:00+09:00'
  globalThis.__AUDIT__ = []
  let rows
  if (v2log && v2log !== '-') {
    const log = JSON.parse(await fs.readFile(v2log, 'utf8'))
    const { effectiveV2Map } = await server.ssrLoadModule('/src/moistureV2.js')
    rows = calculateRows(races, raw, generated, { moistureV2: effectiveV2Map(log, new Set(races.map(r => r.race_id))) })
  } else rows = calculateRows(races, raw, generated)
  const audit = globalThis.__AUDIT__
  const scores = {}
  for (const r of rows) for (const p of r.predictions || []) scores[p.horse_id] = { score: p.score, finish_score: p.finish_score, pred_rank: p.pred_rank }
  await fs.writeFile(outFile, JSON.stringify({ feature_names: lc.FEATURE_NAMES, rows: rows.map(r => ({ race_id: r.race_id, status: r.prediction_status, moisture: r.moisture, model: r.model, top3: r.selection_meta?.top3?.map(h => h.umaban), recommended: r.recommended })), audit: audit.map(a => ({ ...a, ...(scores[a.horse_id] || {}) })) }, null, 1))
  console.log('rows', rows.length, 'audit', audit.length, 'statuses', [...new Set(rows.map(r => r.prediction_status))])
} finally { await server.close() }
