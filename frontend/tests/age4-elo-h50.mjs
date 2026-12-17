// SEL_PICK ≥4歳平場 O_H50（age4-elo-r5-h50-v1）本番移植テスト（2026-12-17）
import assert from 'node:assert/strict'
import fs from 'node:fs/promises'
import { createHash } from 'node:crypto'
const sha = b => createHash('sha256').update(b).digest('hex')
const PROTECTED = {
  'learned_model.json': 'e657cd397eccf5ca5b256d5ece69422b7fe0cffd8cb595663e4bf475ee403893',
  'learned_model_y_signals_p9.json': '5194e13b06009d7527f4bde7bffa3ec7765c66ada4b689f324290566e0851ca3',
  'learned_model_rain.json': '470165d1cbf0e1b46c691ca1c75221e31ec5918b523de7555401effc8844255b',
  'learned_model_age4_elo.json': '6892d15b12fffa890e0cc639b1542646433de2c1abf2c3cff425e9916e534571',
}
for (const [f, h] of Object.entries(PROTECTED)) assert.equal(sha(await fs.readFile('src/data/' + f)), h, f + ' unchanged')
const BASE = JSON.parse(await fs.readFile('src/data/learned_model_age4_elo.json'))
const H = JSON.parse(await fs.readFile('src/data/learned_model_age4_elo_h50.json'))
assert.equal(H.version, 'age4-elo-r5-h50-v1'); assert.equal(H.effective_from_race_date, '2026-12-19')
assert.deepEqual(H.features, BASE.features); assert.deepEqual(H.elo_cols, BASE.elo_cols)
for (const s of ['winter', 'spring_summer']) { assert.equal(H.season_models[s].beta.length, 19); assert.equal(H.season_models[s].out_of_season_weight, 0.5) }
const memory = new Map(); globalThis.localStorage = { getItem: k => memory.get(k) ?? null, setItem: (k, v) => memory.set(k, String(v)), removeItem: k => memory.delete(k) }
const { createServer } = await import('vite')
const server = await createServer({ root: process.cwd(), logLevel: 'error', optimizeDeps: { noDiscovery: true, include: [] }, server: { middlewareMode: true } })
try {
  const E = await server.ssrLoadModule('/src/age4Elo.js')
  assert.equal(E.AGE4_H50_ENABLED, true)
  assert.equal(E.seasonOf('2026-12-19'), 'winter'); assert.equal(E.seasonOf('2027-02-28'), 'winter'); assert.equal(E.seasonOf('2027-03-01'), 'spring_summer'); assert.equal(E.seasonOf('2026-11-30'), 'spring_summer')
  assert.equal(E.age4ModelFor('2026-12-18').version, 'age4-elo-r5-v1', 'before effective date -> frozen production model')
  assert.equal(E.age4ModelFor('2026-12-14').version, 'age4-elo-r5-v1')
  const w = E.age4ModelFor('2026-12-19'); assert.equal(w.version, 'age4-elo-r5-h50-v1-winter'); assert.deepEqual(w.beta, H.season_models.winter.beta); assert.deepEqual(w.mu, H.mu)
  assert.equal(w.effective_from_race_date, BASE.effective_from_race_date, 'eligibility start date unchanged (2026-12-04)')
  assert.equal(E.age4ModelFor('2027-03-05').version, 'age4-elo-r5-h50-v1-spring_summer')
  assert.equal(E.age4ModelFor('2026-12-19', { enabled: false }).version, 'age4-elo-r5-v1', 'flag off -> rollback')
  // 既存の 12/4 パリティ（従来モデル）は不変
  const races = JSON.parse(await fs.readFile('src/data/races_from_pdf.json'))
  const fx = JSON.parse(await fs.readFile('tests/fixtures/age4-elo-parity.json')).races
  for (const [rid, exp] of Object.entries(fx)) {
    const out = E.eloBoxAge4(races.find(r => r.race_id === rid), { laterCards: races })
    assert.equal(out.model_version, 'age4-elo-r5-v1'); assert.deepEqual(out.box.map(h => h.umaban), exp.box, rid)
  }
  // 2026-12-19 扱いの例: 同じ出走表で H50 冬係数が使われ、効用 = Σ z·beta_winter
  const src = races.find(r => r.race_id === Object.keys(fx)[0])
  const fake = { ...src, race_date: '2026-12-19', race_id: '20261219-R99' }
  const out = E.eloBoxAge4(fake, { laterCards: [] })
  assert.equal(out.eligible, true, out.reason); assert.equal(out.model_version, 'age4-elo-r5-h50-v1-winter')
  const old = E.eloBoxAge4(fake, { laterCards: [], model: BASE })
  assert.equal(old.model_version, 'age4-elo-r5-v1')
  assert.ok(out.scores.some((s, i) => Math.abs(s.u_base - old.scores[i].u_base) > 1e-6), 'utilities differ from frozen model')
  const B = await server.ssrLoadModule('/src/boxSelection.js')
  assert.equal(typeof B.buildSelection, 'function')
  console.log('PASS age4-elo-h50: routing by date/season, rollback flag, 12/4 parity unchanged, H50 winter utilities on 2026-12-19, protected models unchanged')
} finally { await server.close() }
