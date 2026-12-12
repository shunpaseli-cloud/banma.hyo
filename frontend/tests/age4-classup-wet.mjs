// age4-classup-wet-v1（≥4歳平場 × 発走前水分≥1.8 の class_up 補正）の本番移植テスト。
// 評価キット（/workspace/banma_band_winner_profiles/shared）の O_normal×wet 1,286R を JS の補正＋plBox で再計算し、
// 確認期間 51→56 的中・ROI 115.923%、選定期間 38→46 を再現することを確認する。
import assert from 'node:assert/strict'
import fs from 'node:fs/promises'
import { createHash } from 'node:crypto'
const sha = b => createHash('sha256').update(b).digest('hex')
assert.equal(sha(await fs.readFile('src/data/learned_model.json')), 'e657cd397eccf5ca5b256d5ece69422b7fe0cffd8cb595663e4bf475ee403893')
assert.equal(sha(await fs.readFile('src/data/learned_model_y_signals_p9.json')), '5194e13b06009d7527f4bde7bffa3ec7765c66ada4b689f324290566e0851ca3')
assert.equal(sha(await fs.readFile('src/data/learned_model_rain.json')), '470165d1cbf0e1b46c691ca1c75221e31ec5918b523de7555401effc8844255b')
const memory = new Map(); globalThis.localStorage = { getItem: k => memory.get(k) ?? null, setItem: (k, v) => memory.set(k, String(v)), removeItem: k => memory.delete(k) }
const { createServer } = await import('vite')
const server = await createServer({ root: process.cwd(), logLevel: 'error', optimizeDeps: { noDiscovery: true, include: [] }, server: { middlewareMode: true } })
try {
  const C = await server.ssrLoadModule('/src/age4ClassUpWet.js')
  const { plBox } = await server.ssrLoadModule('/src/cardScoreAge4.js')
  const cfg = C.CLASSUP_VARIANTS.official_pre_race   // v1（2026-12-07〜12-12, 公式実測帯 w0.5）。v2-prevday は tests/age4-classup-prevday.mjs
  assert.ok(Math.abs(cfg.COEF - 0.5 * cfg.scale_O_normal / cfg.sd_sel_z_class_up) < 1e-15)
  // gate paths
  assert.equal(C.applyClassUpWet([1, 2, 3], [1, 0, 0], { date: '2026-12-06', moisture: 2.5, cfg }).applied, false)
  assert.equal(C.applyClassUpWet([1, 2, 3], [1, 0, 0], { date: '2026-12-07', moisture: 1.7, cfg }).applied, false)
  assert.equal(C.applyClassUpWet([1, 2, 3], [1, 0, 0], { date: '2026-12-07', moisture: 1.8, cfg }).applied, true)
  assert.equal(C.applyClassUpWet([1, 2, 3], [1, 0, 0], { date: '2026-12-07', moisture: 3.6, cfg }).applied, true)
  assert.deepEqual(C.withinRaceZ([null, 1, null]), [0, 0, 0])
  assert.equal(C.classUp({ f: { class_unknown_or_switch: 0, class_change: -1 } }), 1)
  assert.equal(C.classUp({ f: { class_unknown_or_switch: 0, class_change: 0.05 } }), 0)
  assert.equal(C.classUp({ f: { class_unknown_or_switch: 1, class_change: 0 } }), null)
  // 帯ソース: S2 は常に不使用。official_pre_race は公式実測のみ、stage1_prevday は stage1 保存値のみ
  assert.deepEqual(C.gateMoisture({ track_moisture: 2.1, track_moisture_v2: 1.0, track_moisture_v2_stage: 'stage1' }, 'official_pre_race'), { value: 2.1, source: 'official' })
  assert.deepEqual(C.gateMoisture({ track_moisture_v2: 1.9, track_moisture_v2_stage: 'stage2' }, 'official_pre_race'), { value: null, source: null })
  assert.deepEqual(C.gateMoisture({ track_moisture_v2: 1.9, track_moisture_v2_stage: 'stage2' }, 'stage1_prevday'), { value: null, source: null })
  assert.deepEqual(C.gateMoisture({ track_moisture_v2: 1.9, track_moisture_v2_stage: 'stage1' }, 'stage1_prevday'), { value: 1.9, source: 'stage1' })
  assert.deepEqual(C.gateMoisture({ track_moisture_v2: 1.9, track_moisture_v2_stage: 'stage1_v1_fallback' }, 'official_then_stage1'), { value: 1.9, source: 'stage1' })
  assert.throws(() => C.gateMoisture({}, 'S2'))
  assert.equal(C.applyClassUpWet([1, 2, 3], [1, 0, 0], { date: '2026-12-07', moisture: null, cfg }).reason, 'band_moisture_unavailable')
  // 本番経路（eloBoxAge4）: 12/4–12/6 は発効日前で不変、12/7扱いの水分≥1.8 でだけ補正が掛かる
  const E = await server.ssrLoadModule('/src/age4Elo.js')
  const races = JSON.parse(await fs.readFile('src/data/races_from_pdf.json'))
  const pfx = JSON.parse(await fs.readFile('tests/fixtures/age4-elo-parity.json')).races
  let nInt = 0
  for (const [rid, exp] of Object.entries(pfx)) {
    const race = races.find(x => x.race_id === rid)
    const o0 = E.eloBoxAge4({ ...race, track_moisture: 3.5 }, { laterCards: races })
    assert.equal(o0.classup_wet.applied, false); assert.equal(o0.classup_wet.reason, 'before_effective_date'); assert.deepEqual(o0.box.map(h => h.umaban), exp.box)
    const f7 = { ...race, race_date: '2026-12-07', race_id: rid.replace(/^\d{8}/, '20261207') }
    const dry = E.eloBoxAge4({ ...f7, track_moisture: 1.7 }, { laterCards: [] })
    assert.equal(dry.classup_wet.applied, false)
    const none = E.eloBoxAge4({ ...f7, track_moisture: null, track_moisture_v2: 3.3, track_moisture_v2_stage: 'stage2' }, { laterCards: [] })
    assert.equal(none.classup_wet.applied, false, 'S2-only race must not be adjusted')
    const wet = E.eloBoxAge4({ ...f7, track_moisture: 2.4 }, { laterCards: [] })
    assert.equal(wet.classup_wet.applied, true)
    for (const s of wet.scores) assert.ok(Math.abs(s.u - (s.u_base - cfg.COEF * s.z_class_up)) < 1e-12)
    nInt++
  }
  assert.ok(nInt > 0)
  // harness reproduction
  const fx = JSON.parse(await fs.readFile('tests/fixtures/age4-classup-wet-harness.json')).races
  const acc = { sel: [0, 0, 0, 0, 0], con: [0, 0, 0, 0, 0] }   // races, prodHits, newHits, prodPay, newPay
  let zmax = 0
  for (const r of fx) {
    const a = C.applyClassUpWet(r.u, r.class_up, { date: '2026-12-07', moisture: 2.0, cfg })
    a.z.forEach((z, i) => { zmax = Math.max(zmax, Math.abs(z - r.z_kit[i])) })
    const { set } = plBox(a.u)
    const box = set.map(i => r.umaban[i]).sort((x, y) => x - y)
    const key = box.join('-'), pay = r.pays[key] ?? 0
    const t3 = r.top3.split('-').map(Number).sort((x, y) => x - y)
    const hit = pay > 0 || (t3.length >= 3 && key === t3.join('-')) ? 1 : 0
    const A = acc[r.period]; A[0]++; A[1] += r.prod_hit; A[2] += hit; A[3] += r.prod_pay; A[4] += hit ? pay : 0
  }
  assert.ok(zmax < 1e-9, 'z_class_up JS == kit (max diff ' + zmax + ')')
  const roi = (p, n) => p / (n * 600)
  assert.deepEqual(acc.con.slice(0, 3), [576, 51, 56], 'confirmation 51 -> 56')
  assert.ok(Math.abs(roi(acc.con[4], acc.con[0]) - 1.159230324074074) < 1e-12, 'confirmation ROI 115.923%')
  assert.deepEqual(acc.sel.slice(0, 3), [710, 38, 46], 'selection 38 -> 46')
  console.log(`PASS age4-classup-wet: gate paths, z parity (max ${zmax.toExponential(1)}), harness reproduction con ${acc.con[1]}->${acc.con[2]} ROI ${(100 * roi(acc.con[3], 576)).toFixed(2)}%->${(100 * roi(acc.con[4], 576)).toFixed(3)}%, sel ${acc.sel[1]}->${acc.sel[2]}; protected files unchanged`)
} finally { await server.close() }
