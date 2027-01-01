import fs from 'fs'
process.chdir('/home/workdir/banma-hyo/validations/age3_gate2_prod_20261228/repo/frontend')
const memory = new Map(); globalThis.localStorage = { getItem: k => memory.get(k) ?? null, setItem: (k, v) => memory.set(k, String(v)), removeItem: k => memory.delete(k) }
import { createServer } from 'vite'
const server = await createServer({ optimizeDeps: { noDiscovery: true, include: [] }, server: { middlewareMode: true }, logLevel: 'error' })
const { buildSelection } = await server.ssrLoadModule('/src/boxSelection.js')
const { isGradedRace } = await server.ssrLoadModule('/src/gradedScoreAge4.js')
const { isAge3Layer } = await server.ssrLoadModule('/src/jockeyPenaltyAge3.js')
const races = JSON.parse(fs.readFileSync('src/data/races_from_pdf.json'))
const snap = JSON.parse(fs.readFileSync('public/prediction-snapshot.json'))
const raceById = new Map(races.map(r => [r.race_id, r]))
let cnt = 0
for (const saved of snap.races) {
  const race = raceById.get(saved.race_id); if (!race || saved.prediction_status !== 'available') continue
  if (!isGradedRace(race)) continue
  const ages = race.entries.map(e => e.age)
  const fut = { ...race, race_date: '2026-12-29' }
  const a = buildSelection(fut, saved.predictions, { laterCards: races })
  const l = buildSelection(fut, saved.predictions, { laterCards: races, legacyGate: true })
  console.log(saved.race_id, saved.race_name, 'ages', ages.join(','), 'graded', isGradedRace(fut), 'age3layer', isAge3Layer(fut), 'as12/29 rec', a.recommended, 'legacy rec', l.recommended, 'gate meta', !!a.selection_meta.age3_two_condition_gate, 'identical', JSON.stringify(a) === JSON.stringify(l))
  cnt++
}
console.log('graded rows checked', cnt)
await server.close()
