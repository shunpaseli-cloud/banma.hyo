import fs from 'node:fs/promises'
import { createServer } from 'vite'
const [,, root, racesFile, weatherFile, v2log, outFile] = process.argv
globalThis.__FEATURE_AUDIT__ = []
const server = await createServer({ root, optimizeDeps: { noDiscovery: true, include: [] }, server: { middlewareMode: true } })
const memory = new Map(); globalThis.localStorage = { getItem: k => memory.get(k) ?? null, setItem: (k, v) => memory.set(k, String(v)), removeItem: k => memory.delete(k) }
try {
  const { calculateRows } = await server.ssrLoadModule('/src/calculateSnapshot.js')
  const races = JSON.parse(await fs.readFile(racesFile, 'utf8'))
  const raw = JSON.parse(await fs.readFile(weatherFile, 'utf8'))
  const generated = '2026-12-28T05:45:00+09:00'
  const log = JSON.parse(await fs.readFile(v2log, 'utf8'))
  const { effectiveV2Map } = await server.ssrLoadModule('/src/moistureV2.js')
  const m = effectiveV2Map(log, new Set(races.map(r => r.race_id)))
  const rows = calculateRows(races, raw, generated, { moistureV2: m })
  await fs.writeFile(outFile, JSON.stringify({ rows: rows.map(r => ({ race_id: r.race_id, race_no: r.race_no, box_method: r.selection_meta?.box_method, predictions: r.predictions.map(p => ({ horse_id: p.horse_id, name: p.name, body_weight_used: p.body_weight_used, body_weight_source: p.body_weight_source, jockey_win_rate_100: p.jockey_win_rate_100, jockey_streak: p.jockey_streak, features: p.features })) })), audit: globalThis.__FEATURE_AUDIT__ }, null, 1))
  console.log('audit', globalThis.__FEATURE_AUDIT__.length, 'rows', rows.length)
} finally { await server.close() }
