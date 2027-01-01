// age3-heavy-classup-v1-prevday（2026-12-13〜）の本番移植テスト。
// ≤3歳を含むレース × 前日帯 yhat≥2.7 で、最終スコアに +COEF×z_class_up（レース内z）を足し、メムロ先頭→スコア降順→馬番昇順でBOX3頭を選ぶ。
// 評価ハーネス（確認期間 3層合計 256 / ≤3歳 122 vs 121）の yhat∈[2.5,4.5) の Y レース 330R（選定+確認）を JS の補正で再計算し、BOXと的中が一致することを確認する。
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
  const M = await server.ssrLoadModule('/src/age3ClassUpHeavy.js')
  const C = M.AGE3_CLASSUP_HEAVY
  assert.equal(C.w, 0.5); assert.equal(C.moisture_threshold, 2.7); assert.equal(C.sign, 1); assert.equal(C.band_source, 'prevday')
  assert.ok(Math.abs(C.COEF - C.w * C.scale_Y / C.sd_sel_z_class_up) < 1e-15)
  const fx = JSON.parse(await fs.readFile('tests/fixtures/age3-heavy-classup-harness.json'))
  assert.ok(Math.abs(fx.coef - C.COEF) < 1e-15)
  const mk = (yhat, date = '2099-01-01') => ({ race_date: date, band_prevday: { band_source: 'prevday', race_date: date, yhat } })
  const pick = (um, sc, mem) => { const o = um.map((u, i) => ({ u, s: sc[i], m: mem[i] === 1 })); o.sort((a, b) => (b.m - a.m) || (b.s - a.s) || (a.u - b.u)); return o.slice(0, 3).map(x => x.u).sort((a, b) => a - b) }
  const H = { sel: [0, 0, 0, 0], con: [0, 0, 0, 0] }; let applied = 0, changed = 0
  for (const r of fx.races) {
    const res = M.age3ClassUpAdj(mk(r.yhat), r.class_up)
    assert.equal(res.applied, r.yhat >= 2.7, r.rid)
    const sc = r.base.map((b, i) => b + res.adj[i])
    const box = pick(r.umaban, sc, r.mem)
    assert.deepEqual(pick(r.umaban, r.base, r.mem), r.box_prod, 'base box ' + r.rid)
    assert.deepEqual(box, r.box_new, 'new box ' + r.rid)
    if (res.applied) { applied++; if (JSON.stringify(box) !== JSON.stringify(r.box_prod)) changed++ }
    const h = H[r.period]; h[0] += r.hit_prod * (r.yhat >= 2.7); h[1] += r.hit_new * (r.yhat >= 2.7); h[2] += r.pay_prod * (r.yhat >= 2.7); h[3] += r.pay_new * (r.yhat >= 2.7)
  }
  console.log('applied races', applied, 'boxes changed', changed, 'hits(prod→new) sel', H.sel.slice(0, 2), 'con', H.con.slice(0, 2), 'pay con', H.con.slice(2))
  assert.deepEqual(H.con.slice(0, 2), [5, 6]); assert.deepEqual(H.sel.slice(0, 2), [5, 6])
  // 境界・欠損
  assert.equal(M.age3ClassUpAdj(mk(2.69), [1, 0, 0]).applied, false); assert.equal(M.age3ClassUpAdj(mk(2.7), [1, 0, 0]).applied, true)
  assert.equal(M.age3ClassUpAdj(mk(3.5, '2026-12-12'), [1, 0, 0]).reason, 'before_effective_date')
  assert.equal(M.age3ClassUpAdj({ race_date: '2099-01-01' }, [1, 0, 0]).reason, 'band_moisture_unavailable', 'no saved band -> no overlay (official/S2 ignored)')
  assert.equal(M.age3ClassUpAdj({ race_date: '2099-01-01', track_moisture: 4, track_moisture_v2: 4, track_moisture_v2_stage: 's2' }, [1, 0, 0]).applied, false)
  assert.deepEqual(M.age3ClassUpAdj(mk(3), [null, null, 1]).adj, [0, 0, 0], 'fewer than 2 valid class_up -> z=0')
  // 本番経路: 実在の Y レースを 2099 年に写し、前日帯を持たせた/持たせない場合を predict() で比較
  const F = await server.ssrLoadModule('/src/feedback.js'); const S = await server.ssrLoadModule('/src/boxSelection.js')
  const races = JSON.parse(await fs.readFile('src/data/races_from_pdf.json'))
  const ys = races.filter(x => (x.entries || []).some(e => +e.age <= 3) && x.race_date >= '2026-12-13').slice(0, 6)
  assert.ok(ys.length >= 3)
  let n = 0
  for (const race of ys) {
    const f = { ...race, race_date: '2099-01-01', race_id: race.race_id.replace(/^\d{8}/, '20990101') }
    const base = F.predict({ ...f, band_prevday: { band_source: 'prevday', race_date: '2099-01-01', yhat: 2.0 } })
    const heavy = F.predict({ ...f, band_prevday: { band_source: 'prevday', race_date: '2099-01-01', yhat: 3.3, L: 3.5, P0_mm: 1 } })
    const none = F.predict(f)
    assert.deepEqual(JSON.stringify(base), JSON.stringify(none), 'yhat<2.7 and no band: predictions unchanged')
    assert.ok(heavy.every(p => p.age3_classup_heavy), 'applied flag'); assert.ok(base.every(p => !p.age3_classup_heavy))
    for (const p of heavy) { const q = base.find(b => b.horse_id === p.horse_id); assert.ok(Math.abs(p.score - (q.score + p.age3_classup_heavy.adj)) < 2e-4, 'score = base + adj'); assert.ok(Math.abs(p.age3_classup_heavy.adj - C.COEF * p.age3_classup_heavy.z) < 2e-5) }
    const sel = S.buildSelection({ ...f, band_prevday: { band_source: 'prevday', race_date: '2099-01-01', yhat: 3.3 } }, heavy)
    assert.equal(sel.selection_meta.age3_classup_heavy?.applied, true); assert.equal(sel.selection_meta.box_method, 'y_signals')
    assert.equal(S.buildSelection(f, base).selection_meta.age3_classup_heavy, undefined)
    n++
  }
  console.log('end-to-end predict() races', n)
} finally { await server.close() }
console.log('age3-heavy-classup OK')
