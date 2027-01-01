// age4-classup-wet-v2-prevday（2026-12-13〜）の本番移植テスト。
// ≥4歳平場 × 前日帯 yhat≥1.8（yhat = 0.777 + 0.485·L + 0.322·log1p(P0)、P0欠測は yhat=L）で u −= 0.25×scale/sd × z_class_up。
// 評価キット prevday_v2/kit の O_normal × band_prev∈{rain,heavy} 1,192R を JS の補正＋plBox で再計算し、
// 確認期間 563R 48→55・選定期間 629R 35→42（ROIも一致）をレース単位で再現することを確認する。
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
  const v2 = C.CLASSUP_VARIANTS.prevday, v1 = C.CLASSUP_VARIANTS.official_pre_race
  assert.equal(C.CLASSUP_BAND_SOURCE, 'prevday'); assert.equal(C.CLASSUP_WET, v2)
  assert.equal(v2.w, 0.25); assert.ok(Math.abs(v2.COEF - 0.25 * v2.scale_O_normal / v2.sd_sel_z_class_up) < 1e-15); assert.ok(Math.abs(v2.COEF - 0.1513) < 1e-4)
  assert.ok(Math.abs(v1.COEF - 0.5 * v1.scale_O_normal / v1.sd_sel_z_class_up) < 1e-15)
  // config: 12/13 以降 prevday、それより前は v1。フラグで official_pre_race に戻せる
  assert.equal(C.classupConfigFor('2026-12-12'), v1); assert.equal(C.classupConfigFor('2026-12-13'), v2); assert.equal(C.classupConfigFor('2026-12-13', 'official_pre_race'), v1)
  // 前日帯の読み出し（保存済み band_prevday.json）。S2・当日公式実測は prevday 帯に影響しない
  const store = JSON.parse(await fs.readFile('src/data/band_prevday.json'))
  for (const [d, b] of Object.entries(store.days)) {
    assert.equal(b.band_source, 'prevday'); assert.equal(b.race_date, d)
    const c = store.model.coef
    if (b.L != null) {
      const exp = b.P0_status === 'ok' ? c[0] + c[1] * b.L + c[2] * Math.log1p(b.P0_mm) : b.L
      assert.ok(Math.abs(exp - b.yhat) < 1e-5, 'yhat formula ' + d)
      assert.equal(b.wet, b.yhat >= 1.8)
    }
    const g = C.gateMoisture({ race_date: d, track_moisture: 0.5, track_moisture_v2: 9, track_moisture_v2_stage: 'stage2' })
    assert.equal(g.value, b.yhat); assert.equal(g.band.L, b.L); assert.equal(g.band.P0_mm, b.P0_mm)
  }
  assert.deepEqual(C.gateMoisture({ race_date: '2099-01-01', track_moisture: 3 }, 'prevday').value, null)
  assert.equal(C.gateMoisture({ race_date: '2099-01-01', band_prevday: { band_source: 'prevday', race_date: '2099-01-01', yhat: 2.0 } }, 'prevday').value, 2.0)
  assert.equal(C.gateMoisture({ race_date: '2099-01-01', band_prevday: { band_source: 'prevday', race_date: '2098-12-31', yhat: 2.0 } }, 'prevday').value, null, 'other-day band ignored')
  assert.equal(C.applyClassUpWet([1, 2, 3], [1, 0, 0], { date: '2026-12-12', moisture: 2.5 }).applied, false)
  assert.equal(C.applyClassUpWet([1, 2, 3], [1, 0, 0], { date: '2026-12-13', moisture: 1.79 }).applied, false)
  assert.equal(C.applyClassUpWet([1, 2, 3], [1, 0, 0], { date: '2026-12-13', moisture: 1.8 }).applied, true)
  // 本番経路（eloBoxAge4）: prevday 帯の日だけ v2 係数で補正
  const E = await server.ssrLoadModule('/src/age4Elo.js')
  const races = JSON.parse(await fs.readFile('src/data/races_from_pdf.json'))
  const pfx = JSON.parse(await fs.readFile('tests/fixtures/age4-elo-parity.json')).races
  let n = 0
  for (const rid of Object.keys(pfx)) {
    const race = races.find(x => x.race_id === rid)
    const f = { ...race, race_date: '2099-01-01', race_id: rid.replace(/^\d{8}/, '20990101') }
    const wet = E.eloBoxAge4({ ...f, track_moisture: 0.5, band_prevday: { band_source: 'prevday', race_date: '2099-01-01', yhat: 2.2, L: 3.0, P0_mm: 0 } }, { laterCards: [] })
    assert.equal(wet.classup_wet.applied, true); assert.equal(wet.classup_wet.version, 'age4-classup-wet-v3-prevday-tiered')   // 2099年は v3 発効（2026-12-14）以降。yhat 2.2 は低段＝v2 と同一係数（v3 は tests/age4-classup-tiered.mjs）; assert.equal(wet.classup_wet.band.L, 3.0)
    for (const s of wet.scores) assert.ok(Math.abs(s.u - (s.u_base - v2.COEF * s.z_class_up)) < 1e-12)
    const dry = E.eloBoxAge4({ ...f, track_moisture: 3.5, band_prevday: { band_source: 'prevday', race_date: '2099-01-01', yhat: 1.7 } }, { laterCards: [] })
    assert.equal(dry.classup_wet.applied, false, 'official moisture is ignored under prevday')
    const none = E.eloBoxAge4({ ...f, track_moisture: 3.5 }, { laterCards: [] })
    assert.equal(none.classup_wet.applied, false); assert.equal(none.classup_wet.reason, 'band_moisture_unavailable')
    n++
  }
  assert.ok(n > 0)
  // harness reproduction（race-by-race）
  const FX = JSON.parse(await fs.readFile('tests/fixtures/age4-classup-prevday-harness.json'))
  const acc = { sel: [0, 0, 0, 0, 0], con: [0, 0, 0, 0, 0] }
  let zmax = 0, mism = 0
  for (const r of FX.races) {
    assert.ok(r.yhat >= 1.8)
    const a = C.applyClassUpWet(r.u, r.class_up, { date: '2026-12-13', moisture: r.yhat, cfg: v2 })
    a.z.forEach((z, i) => { zmax = Math.max(zmax, Math.abs(z - r.z_kit[i])) })
    const { set } = plBox(a.u)
    const key = set.map(i => r.umaban[i]).sort((x, y) => x - y).join('-'), pay = r.pays[key] ?? 0
    const t3 = r.top3.split('-').map(Number).sort((x, y) => x - y)
    const hit = pay > 0 || (t3.length >= 3 && key === t3.join('-')) ? 1 : 0
    if (hit !== r.kit_hit || (hit ? pay : 0) !== r.kit_pay) mism++
    const A = acc[r.period]; if (!A) continue; A[0]++; A[1] += r.prod_hit; A[2] += hit; A[3] += r.prod_pay; A[4] += hit ? pay : 0
  }
  assert.ok(zmax < 1e-9, 'z parity ' + zmax); assert.equal(mism, 0, 'race-level hit/pay parity')
  assert.deepEqual(acc.con, FX.expected.con); assert.deepEqual(acc.sel, FX.expected.sel)
  assert.deepEqual(acc.con.slice(0, 3), [563, 48, 55])
  console.log(`PASS age4-classup-prevday: config/flag, band store, gate paths, z parity (max ${zmax.toExponential(1)}), race-level parity ${FX.races.length}R, con ${acc.con[1]}->${acc.con[2]} ROI ${(acc.con[3] / acc.con[0] / 6).toFixed(2)}%->${(acc.con[4] / acc.con[0] / 6).toFixed(2)}%, sel ${acc.sel[1]}->${acc.sel[2]}; protected files unchanged`)
} finally { await server.close() }
