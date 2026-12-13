// age4-classup-wet-v3-prevday-tiered（2026-12-14〜）の本番移植テスト。
// ≥4歳平場 × 前日帯 yhat: ≥2.5 は w0.5（COEF 0.3025）、1.8〜2.5 は w0.25（COEF 0.1513, v2と同一）、1.8未満は補正なし。2026-12-13 以前は従来どおり（v2 / v1）。
// 検証キット（prevday_v2/kit）の O_normal × band_prev∈{rain,heavy} 1,192R を JS の補正＋plBox で再計算し、確認期間 563R の的中 55→56（3層合計 256→257）をレース単位で再現する。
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
  const v3 = C.CLASSUP_VARIANTS.prevday_tiered, v2 = C.CLASSUP_VARIANTS.prevday, v1 = C.CLASSUP_VARIANTS.official_pre_race
  const sc = v3.scale_O_normal, sd = v3.sd_sel_z_class_up
  assert.equal(v3.version, 'age4-classup-wet-v3-prevday-tiered'); assert.equal(v3.effective_from_race_date, '2026-12-14'); assert.equal(v3.validation_variant, 'OB_PREV_t2.5_w0.5')
  assert.equal(v3.tier_threshold, 2.5); assert.equal(v3.moisture_threshold, 1.8)
  assert.ok(Math.abs(v3.tiers[0].COEF - 0.5 * sc / sd) < 1e-15); assert.ok(Math.abs(v3.tiers[0].COEF - 0.3025) < 1e-4); assert.equal(v3.tiers[0].w, 0.5)
  assert.ok(Math.abs(v3.tiers[1].COEF - 0.25 * sc / sd) < 1e-15); assert.ok(Math.abs(v3.tiers[1].COEF - 0.1513) < 1e-4); assert.equal(v3.tiers[1].COEF, v2.COEF)
  assert.deepEqual(v3.confirmation.layers, { Y: 122, O_normal: 131, O_graded: 4 }); assert.equal(v3.confirmation.total_hits, 257); assert.deepEqual(v3.confirmation.boot_d_hits_ci95, [-2, 4]); assert.equal(v3.confirmation.p_one_sided, 0.389)
  // 日付ごとの config（過去の再現性）
  assert.equal(C.CLASSUP_TIERED, true)
  assert.equal(C.classupConfigFor('2026-12-06'), v1); assert.equal(C.classupConfigFor('2026-12-12'), v1)
  assert.equal(C.classupConfigFor('2026-12-13'), v2); assert.equal(C.classupConfigFor('2026-12-14'), v3); assert.equal(C.classupConfigFor('2027-01-01'), v3)
  assert.equal(C.classupConfigFor('2026-12-14', 'prevday', false), v2); assert.equal(C.classupConfigFor('2026-12-14', 'official_pre_race'), v1)
  assert.equal(C.CLASSUP_WET, v2, 'default cfg object unchanged (v2)')
  // 帯の閾値と COEF（cfg は日付から解決）
  const U = [1, 2, 3], CU = [1, 0, 0]
  const at = (date, m) => C.applyClassUpWet(U, CU, { date, moisture: m, cfg: C.classupConfigFor(date) })
  for (const m of [null, 0, 1.79]) assert.equal(at('2026-12-14', m).applied, false)
  for (const [m, coef, w] of [[1.8, v2.COEF, 0.25], [2.0, v2.COEF, 0.25], [2.2330, v2.COEF, 0.25], [2.4999, v2.COEF, 0.25], [2.5, v3.tiers[0].COEF, 0.5], [2.6, v3.tiers[0].COEF, 0.5], [3.0, v3.tiers[0].COEF, 0.5], [3.7, v3.tiers[0].COEF, 0.5]]) {
    const a = at('2026-12-14', m); assert.equal(a.applied, true); assert.equal(a.coef, coef); assert.equal(a.w, w)
    a.z.forEach((z, i) => assert.ok(Math.abs(a.u[i] - (U[i] - coef * z)) < 1e-12))
  }
  // 12/13 は従来どおり: yhat 2.5 以上でも w0.25（v2）。12/12 以前は v1 の公式実測帯
  for (const m of [1.8, 2.233, 2.6, 3.7]) { const a = at('2026-12-13', m); assert.equal(a.coef, v2.COEF); assert.equal(a.w, 0.25); assert.deepEqual(a.u, C.applyClassUpWet(U, CU, { date: '2026-12-13', moisture: m, cfg: v2 }).u) }
  assert.equal(at('2026-12-12', 2.6).coef, v1.COEF); assert.equal(at('2026-12-12', 2.6).applied, true)
  // 前日帯の保存値（12/13 yhat 2.233）は 12/13 では v2、仮に v3 で計算しても同一（<2.5）
  const store = JSON.parse(await fs.readFile('src/data/band_prevday.json'))
  assert.ok(Math.abs(store.days['2026-12-13'].yhat - 2.232959) < 1e-5)
  assert.deepEqual(C.applyClassUpWet(U, CU, { date: '2026-12-14', moisture: store.days['2026-12-13'].yhat, cfg: v3 }).u, C.applyClassUpWet(U, CU, { date: '2026-12-13', moisture: store.days['2026-12-13'].yhat, cfg: v2 }).u)
  // 本番経路（eloBoxAge4）: 日付 2099（>= 12-14）で yhat 2.2 → v2係数、2.6 → v3 高段
  const E = await server.ssrLoadModule('/src/age4Elo.js')
  const races = JSON.parse(await fs.readFile('src/data/races_from_pdf.json'))
  const pfx = JSON.parse(await fs.readFile('tests/fixtures/age4-elo-parity.json')).races
  let n = 0
  for (const rid of Object.keys(pfx)) {
    const race = races.find(x => x.race_id === rid)
    const f = { ...race, race_date: '2099-01-01', race_id: rid.replace(/^\d{8}/, '20990101') }
    const bp = y => ({ band_source: 'prevday', race_date: '2099-01-01', yhat: y, L: 3.0, P0_mm: 0 })
    const lo = E.eloBoxAge4({ ...f, track_moisture: 0.5, band_prevday: bp(2.2) }, { laterCards: [] })
    assert.equal(lo.classup_wet.applied, true); assert.equal(lo.classup_wet.version, 'age4-classup-wet-v3-prevday-tiered'); assert.equal(lo.classup_wet.w, 0.25); assert.equal(lo.classup_wet.coef, v2.COEF)
    for (const s of lo.scores) assert.ok(Math.abs(s.u - (s.u_base - v2.COEF * s.z_class_up)) < 1e-12)
    const hi = E.eloBoxAge4({ ...f, track_moisture: 0.5, band_prevday: bp(2.5) }, { laterCards: [] })
    assert.equal(hi.classup_wet.applied, true); assert.equal(hi.classup_wet.w, 0.5); assert.equal(hi.classup_wet.coef, v3.tiers[0].COEF)
    for (const s of hi.scores) assert.ok(Math.abs(s.u - (s.u_base - v3.tiers[0].COEF * s.z_class_up)) < 1e-12)
    const dry = E.eloBoxAge4({ ...f, track_moisture: 3.5, band_prevday: bp(1.7) }, { laterCards: [] }); assert.equal(dry.classup_wet.applied, false)
    const none = E.eloBoxAge4({ ...f, track_moisture: 3.5 }, { laterCards: [] }); assert.equal(none.classup_wet.applied, false); assert.equal(none.classup_wet.reason, 'band_moisture_unavailable')
    // 12/13 の日付なら yhat が高くても v2 の w0.25
    const d13 = E.eloBoxAge4({ ...f, race_date: '2026-12-13', track_moisture: 0.5, band_prevday: { ...bp(3.0), race_date: '2026-12-13' } }, { laterCards: [] })
    assert.equal(d13.classup_wet.version, 'age4-classup-wet-v2-prevday'); assert.equal(d13.classup_wet.coef, v2.COEF)
    n++
  }
  assert.ok(n > 0)
  // harness reproduction（race-by-race, 確認期間 563R / 選定期間 629R）: v3 の2段で再計算
  const FX = JSON.parse(await fs.readFile('tests/fixtures/age4-classup-prevday-harness.json'))
  const acc = { sel: [0, 0, 0, 0, 0], con: [0, 0, 0, 0, 0] }, hiAcc = { sel: [0, 0, 0], con: [0, 0, 0] }, v2acc = { sel: 0, con: 0 }
  let zmax = 0, mism = 0
  const hitOf = (r, uu) => { const { set } = plBox(uu); const key = set.map(i => r.umaban[i]).sort((x, y) => x - y).join('-'), pay = r.pays[key] ?? 0; const t3 = r.top3.split('-').map(Number).sort((x, y) => x - y); const hit = pay > 0 || (t3.length >= 3 && key === t3.join('-')) ? 1 : 0; return [hit, hit ? pay : 0] }
  for (const r of FX.races) {
    const a = C.applyClassUpWet(r.u, r.class_up, { date: '2026-12-14', moisture: r.yhat, cfg: v3 })
    a.z.forEach((z, i) => { zmax = Math.max(zmax, Math.abs(z - r.z_kit[i])) })
    const [hit, pay] = hitOf(r, a.u)
    const A = acc[r.period]; if (!A) continue; A[0]++; A[1] += r.prod_hit; A[2] += hit; A[3] += r.prod_pay; A[4] += pay
    if (r.yhat >= 2.5) { hiAcc[r.period][0]++; hiAcc[r.period][1] += r.kit_hit; hiAcc[r.period][2] += hit }
    if (r.yhat < 2.5 && (hit !== r.kit_hit || pay !== r.kit_pay)) mism++        // 1.8〜2.5 は v2 と完全一致
    if (r.yhat < 2.5) { const [h2] = hitOf(r, C.applyClassUpWet(r.u, r.class_up, { date: '2026-12-13', moisture: r.yhat, cfg: v2 }).u); v2acc[r.period] += h2 }
  }
  assert.ok(zmax < 1e-9, 'z parity ' + zmax); assert.equal(mism, 0, 'yhat<2.5 is identical to v2')
  assert.deepEqual(acc.con.slice(0, 3), [563, 48, 56], 'confirmation >=4 flat: prod 48 -> 56 (v2 was 55)')
  const total = 122 + (130 - 55 + acc.con[2]) + 4      // ≤3歳122（age3-heavy-classup）＋ ≥4歳平場（wet 以外は変更なし, 130-55 = 75）＋ 重賞4
  assert.equal(total, 257)
  console.log('PASS age4-classup-tiered: config/flag/date gating, tier thresholds 1.8/2.5, prod path, z parity (max ' + zmax.toExponential(1) + '), con wet 563R ' + acc.con[1] + '->' + acc.con[2] + ' (v2 55), ROI wet ' + (acc.con[3] / acc.con[0] / 6).toFixed(2) + '%->' + (acc.con[4] / acc.con[0] / 6).toFixed(2) + '%, 3-layer total ' + total + ', yhat>=2.5 con ' + hiAcc.con[0] + 'R ' + hiAcc.con[1] + '->' + hiAcc.con[2] + ', sel ' + hiAcc.sel[0] + 'R ' + hiAcc.sel[1] + '->' + hiAcc.sel[2])
} finally { await server.close() }
