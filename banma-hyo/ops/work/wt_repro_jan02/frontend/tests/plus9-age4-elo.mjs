// +9案（y-signals-p9-v1）と 4歳以上平場 Elo相対（age4-elo-r5-v1）の本番移植テスト（t399u）
import assert from 'node:assert/strict'
import fs from 'node:fs/promises'
import { createHash } from 'node:crypto'
const sha = b => createHash('sha256').update(b).digest('hex')
const LM = 'e657cd397eccf5ca5b256d5ece69422b7fe0cffd8cb595663e4bf475ee403893'
assert.equal(sha(await fs.readFile('src/data/learned_model.json')), LM, 'learned_model.json unchanged')
const Y = JSON.parse(await fs.readFile('src/data/learned_model_y_signals.json'))
const P9 = JSON.parse(await fs.readFile('src/data/learned_model_y_signals_p9.json'))
assert.equal(P9.effective_from_race_date, '2026-12-04')
assert.deepEqual(P9.final.finish.b, Y.final.finish.b, 'p9 normal model identical to production y_signals final')
assert.equal(P9.heavy_threshold, 3.0); assert.equal(P9.moisture_threshold, 1.8)
assert.equal(P9.heavy_int.finish.b.length, 2 * P9.features.length + 1)
const memory = new Map(); globalThis.localStorage = { getItem: k => memory.get(k) ?? null, setItem: (k, v) => memory.set(k, String(v)), removeItem: k => memory.delete(k) }
const { createServer } = await import('vite')
const server = await createServer({ root: process.cwd(), logLevel: 'error', optimizeDeps: { noDiscovery: true, include: [] }, server: { middlewareMode: true } })
try {
  const S = await server.ssrLoadModule('/src/ySignalsScore.js')
  assert.equal(S.ySignalsP9Pack(3.1).kind, 'y_signals_p9_heavy')
  assert.equal(S.ySignalsP9Pack(3.0).kind, 'y_signals_p9_heavy')
  assert.equal(S.ySignalsP9Pack(2.9).kind, 'y_signals_p9_rain')
  assert.equal(S.ySignalsP9Pack(1.8).kind, 'y_signals_p9_rain')
  assert.equal(S.ySignalsP9Pack(1.7).kind, 'y_signals_p9')
  assert.equal(S.ySignalsP9Pack(null).kind, 'y_signals_p9')
  const E = await server.ssrLoadModule('/src/age4Elo.js')
  const rel = E.eloRelative([1600, 1500, 1400, 1300])
  assert.ok(Math.abs(rel[0][0] - (1600 - 1400) / 100) < 1e-12 && Math.abs(rel[0][1] - (1600 - 1400) / 100) < 1e-12)
  assert.ok(Math.abs(rel[3][1] - (1300 - 1500) / 100) < 1e-12)
  const races = JSON.parse(await fs.readFile('src/data/races_from_pdf.json'))
  const fx = JSON.parse(await fs.readFile('tests/fixtures/age4-elo-parity.json')).races
  let n = 0
  for (const [rid, exp] of Object.entries(fx)) {
    const race = races.find(r => r.race_id === rid); assert.ok(race, rid)
    const out = E.eloBoxAge4(race, { laterCards: races })
    assert.equal(out.eligible, true, rid + ' ' + out.reason)
    assert.deepEqual(out.box.map(h => h.umaban), exp.box, rid)
    for (const s of out.scores) assert.ok(Math.abs(s.u - exp.u[String(s.umaban)]) < 1e-6, rid + ' u ' + s.umaban)
    n++
  }
  // 発効日前は適用しない / 履歴ギャップは理由付きで不適用
  const r0 = races.find(r => r.race_date === '2026-11-30' && r.race_no === 11)
  assert.equal(E.eloBoxAge4(r0, { laterCards: races }).reason, 'before_effective_date')
  const fake = { ...races.find(r => r.race_id === Object.keys(fx)[0]), race_date: '2026-12-06', race_id: '20261206-R09' }
  const gap = E.eloBoxAge4(fake, { laterCards: [{ race_date: '2026-12-05', entries: [{ name: fake.entries[0].name, status: null }] }] })
  assert.equal(gap.eligible, false); assert.equal(gap.reason, 'age4_elo_history_gap')
  console.log(`PASS plus9/age4-elo: p9 gate paths, Elo relative, ${n} 12/4 races JS == Python shadow AGE4_ELO, effective-date and history_gap fallbacks, learned_model.json unchanged`)
} finally { await server.close() }
