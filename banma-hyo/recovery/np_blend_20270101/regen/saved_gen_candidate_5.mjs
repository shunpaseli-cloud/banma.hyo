// Read-only dump of production box scores for saved races (Nov-Dec 2026) and card-score recomputation.
import fs from 'node:fs/promises'
import { createServer } from 'vite'
const FE = '/home/workdir/banma-hyo/validations/pred_20261228_draft/work/frontend'
const SNAP = '/home/workdir/banma-hyo/validations/pred_20261228_draft/prod_snapshot/frontend'
const OUT = '/home/workdir/banma-hyo/validations/jockey_penalty_prod_20261227/saved_box_scores_20261108_1221.json'
const server = await createServer({ root: FE, optimizeDeps: { noDiscovery: true, include: [] }, server: { middlewareMode: true, fs: { allow: ['/home/workdir'] } } })
const memory = new Map(); globalThis.localStorage = { getItem: k => memory.get(k) ?? null, setItem: (k, v) => memory.set(k, String(v)), removeItem: k => memory.delete(k) }
try {
  const card = await server.ssrLoadModule('/src/cardScoreAge4.js')
  const prod = {}
  for (const x of JSON.parse(await fs.readFile(SNAP + '/src/data/prediction_snapshot.json', 'utf8')).races) prod[x.race_id] = { x, kind: 'production_snapshot' }
  for (const f of ['posthoc_2026-11-14.json', 'posthoc_2026-12-12.json', 'posthoc_2026-12-19.json']) {
    for (const x of JSON.parse(await fs.readFile(SNAP + '/src/data/posthoc/' + f, 'utf8')).races) if (!prod[x.race_id]) prod[x.race_id] = { x, kind: 'posthoc' }
  }
  const cards = {}
  for (const f of await fs.readdir(SNAP + '/src/data/racecards')) {
    if (!f.startsWith('racecard_')) continue
    const rc = JSON.parse(await fs.readFile(SNAP + '/src/data/racecards/' + f, 'utf8'))
    for (const r of rc.races) cards[r.race_id] = r
  }
  for (const f of await fs.readdir(SNAP + '/src/data/past')) {
    if (!f.startsWith('races_')) continue
    for (const r of JSON.parse(await fs.readFile(SNAP + '/src/data/past/' + f, 'utf8'))) if (!cards[r.race_id]) cards[r.race_id] = { ...r, race_name: r.name }
  }
  const out = []
  for (const rid of Object.keys(prod).sort()) {
    const { x, kind } = prod[rid]
    const m = x.selection_meta || {}
    const rc = cards[rid]
    const rec = { race_id: rid, date: x.race_date, race_no: x.race_no, kind, box_method: m.box_method ?? null, saved_box: (m.top3 || []).map(h => h.umaban), recommended: x.recommended, confidence: x.confidence,
      entries: rc ? rc.entries.map(e => ({ umaban: e.umaban, name: e.name, jockey: e.jockey, age: e.age, status: e.status })) : null, race_name: rc?.race_name ?? x.race_name }
    const predScore = {}
    for (const p of x.predictions || []) predScore[Number(String(p.horse_id).split('-').pop())] = p.score
    rec.pred_score = predScore
    if (m.age4_elo_box) rec.box_score = Object.fromEntries(m.age4_elo_box.scores.map(s => [s.umaban, s.u]))
    else if (m.graded_box) rec.box_score = Object.fromEntries(m.graded_box.scores.map(s => [s.umaban, s.combined]))
    else if (m.box_method === 'card_score_age4' && rc) {
      const race = { ...rc, name: x.race_name || rc.race_name }
      const c = card.cardBoxAge4(race, { laterCards: [] })
5.4.21
src/racecardData.js:2:const FILES = import.meta.glob('./data/racecards/racecard_*.json', { eager: true, import: 'default' })
src/racecards.js:4:const KEYS = Object.keys(import.meta.glob('./data/racecards/racecard_*.json'))
src/posthocPredictions.js:3:const FILES = import.meta.glob('./data/posthoc/posthoc_*.json', { eager: true, import: 'default' })
src/learnScore.js:14:const cards = Object.values(import.meta.glob ? import.meta.glob('./data/past/*.json', { eager: true, import: 'default' }) : {}).flatMap(d => d.races || d)
src/learnScore.js:25:console.error('AUDIT cards', cards.length, typeof import.meta.glob)
src/resultDates.js:2:export const POSTHOC_DATES = Object.keys(import.meta.glob('./data/posthoc/posthoc_*.json')).map(k => k.match(/posthoc_(\d{4}-\d\d-\d\d)\.json$/)?.[1]).filter(Boolean).sort()
src/lib/paginate.js:4:const PAST = import.meta.glob('../data/past/*.json', { eager: true, import: 'default' })
[kept] r
[cells[44]]
</cursor_untrusted_data_redacted>