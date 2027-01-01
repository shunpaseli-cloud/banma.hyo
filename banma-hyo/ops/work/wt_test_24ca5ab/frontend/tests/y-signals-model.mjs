// Y層 29+信号モデル: learned_model.json 不変、発効日前は非適用、extras/apply が実験値と一致、推奨定義は不変。
import assert from 'node:assert/strict'
import fs from 'node:fs/promises'
import {createHash} from 'node:crypto'
import {createServer} from 'vite'

const sha = s => createHash('sha256').update(s).digest('hex')
const MODEL_SHA = 'e657cd397eccf5ca5b256d5ece69422b7fe0cffd8cb595663e4bf475ee403893'
assert.equal(sha(await fs.readFile('src/data/learned_model.json')), MODEL_SHA, 'learned_model.json must stay unchanged')

const fx = JSON.parse(await fs.readFile('tests/fixtures/y-signals-apply-parity.json'))
const YJSON = JSON.parse(await fs.readFile('src/data/learned_model_y_signals.json'))
assert.equal(YJSON.effective_from_race_date, '2026-12-04')
assert.equal(YJSON.last_result_date, '2026-11-07')
assert.equal(YJSON.popularity_odds, 'unused')
assert.equal(YJSON.learned_model_json, 'not read, not written')
assert.equal(YJSON.backtest.matched_locked_targets, true)
assert.equal(YJSON.backtest.full.hits, 390)
assert.equal(YJSON.backtest.full.races, 6751)
assert.equal(YJSON.backtest.confirm_2025_2026.hits, 216)
assert.equal(YJSON.backtest.confirm_2025_2026.races, 3175)
assert.equal(YJSON.backtest.confirm_2025_2026.y_hits, 112)
assert.equal(YJSON.backtest.confirm_2025_2026.y_races, 1766)
assert.ok(!YJSON.features.some(f => /pop|odds|fav|人気|オッズ/i.test(f)))

const memory = new Map()
globalThis.localStorage = { getItem: k => memory.get(k) ?? null, setItem: (k, v) => memory.set(k, String(v)), removeItem: k => memory.delete(k) }
const server = await createServer({ optimizeDeps: { noDiscovery: true, include: [] }, server: { middlewareMode: true } })
try {
  const Y = await server.ssrLoadModule('/src/ySignalsScore.js')
  const { applyModel } = await server.ssrLoadModule('/src/learnCore.js')
  const { learnedPredict } = await server.ssrLoadModule('/src/learnScore.js')
  const { buildSelection } = await server.ssrLoadModule('/src/boxSelection.js')
  const { buildRaceRecommendation } = await server.ssrLoadModule('/src/selectionReason.js')
  const { ageType, isScratched } = await server.ssrLoadModule('/src/cardScoreAge4.js')

  const E = (age, status = null, sled = 700, name = 'x') => ({ umaban: 1, horse_id: 'h1', name, age, sled_weight: sled, status })
  assert.equal(Y.isYRace({ entries: [E(3), E(4)] }), true)
  assert.equal(Y.isYRace({ entries: [E(4), E(5)] }), false)
  assert.equal(Y.isYRace({ entries: [E(3, '取消'), E(4), E(5)] }), false)
  assert.equal(Y.isYRace({ entries: [E(null), E(3)] }), false)
  assert.equal(Y.ySignalsEligible({ race_date: '2026-11-30', entries: [E(3)] }), false, 'before effective_from')
  assert.equal(Y.ySignalsEligible({ race_date: '2026-12-03', entries: [E(3)] }), false)
  assert.equal(Y.ySignalsEligible({ race_date: '2026-12-04', entries: [E(3)] }), true)
  assert.equal(Y.ySignalsEligible({ race_date: '2026-12-04', entries: [E(4), E(5)] }), false)
  assert.equal(Y.ySignalsEligible({ race_date: '2026-12-04', entries: [E(3, '除外'), E(4)] }), false)

  let nH = 0, maxE = 0, maxS = 0
  for (const r of fx.races) {
    const race = {
      race_id: r.rid,
      race_date: r.date,
      name: r.name,
      entries: r.horses.map(h => ({
        umaban: h.umaban,
        horse_id: 'u' + h.umaban,
        name: h.name,
        age: h.age,
        sled_weight: h.sled_weight,
        status: null,
      })),
    }
    assert.equal(Y.isYRace(race), true, r.rid)
    assert.equal(Y.ySignalsEligible(race), false, 'historical date is before effective_from ' + r.rid)
    const band = Y.sledBandMeans(race)
    for (const h of r.horses) {
      const entry = race.entries.find(e => e.umaban === h.umaban)
      const ex = Y.yExtraVec(entry, race, { date: r.date, moist: h.moist, last5: h.x29[17], bandMeans: band })
      for (let k = 0; k < 7; k++) {
        const a = ex[k], b = h.extras[k]
        const an = a == null || Number.isNaN(a), bn = b == null || Number.isNaN(+b)
        if (an && bn) continue
        maxE = Math.max(maxE, Math.abs(a - b))
      }
      const pack = Y.ySignalsPack(h.moist)
      assert.equal(pack.kind, h.kind === 'rain' ? 'y_signals_rain' : 'y_signals', r.rid)
      const x = [...h.x29.map(v => (v == null ? NaN : v)), ...ex.map(v => (v == null ? NaN : v))]
      const score = applyModel(pack.m, x)
      maxS = Math.max(maxS, Math.abs(score - h.score))
      const ys = Y.applyYSignals(h.x29.map(v => (v == null ? NaN : v)), entry, race, { date: r.date, moist: h.moist })
      maxS = Math.max(maxS, Math.abs(ys.finish_score - h.score))
      nH++
    }
  }
  assert.ok(maxE < 1e-9, 'extra parity ' + maxE)
  assert.ok(maxS < 1e-9, 'apply parity ' + maxS)

  // 発効日以降の Y は box_method=y_signals。推奨・自信度は29特徴のまま。
  const yRace = {
    race_id: '20261204-R01',
    race_date: '2026-12-04',
    name: '2歳C2-1',
    entries: [
      { umaban: 1, horse_id: 'a', name: 'A', age: 2, sled_weight: 480, status: null, past_form: 0.7 },
      { umaban: 2, horse_id: 'b', name: 'B', age: 2, sled_weight: 500, status: null, past_form: 0.4 },
      { umaban: 3, horse_id: 'c', name: 'C', age: 3, sled_weight: 520, status: null, past_form: 0.5 },
    ],
  }
  const preds = yRace.entries.map((e, i) => ({
    horse_id: e.horse_id, name: e.name, score: 1 - i * 0.1, finish_score: 1 - i * 0.1,
    past_form: i === 0 ? 0.7 : 0.4, pred_rank: i + 1, horse_streak: 0,
  }))
  const base = buildRaceRecommendation(yRace, preds)
  const now = buildSelection(yRace, preds)
  assert.equal(now.selection_meta.box_method, 'y_signals')
  assert.equal(now.recommended, base.recommended)
  assert.equal(now.confidence, base.confidence)
  assert.deepEqual(now.selection_meta.top3.map(h => h.umaban), base.selection_meta.top3.map(h => h.umaban))
  assert.equal(now.selection_meta.confidence_axis?.umaban ?? now.selection_meta.axis?.umaban, base.selection_meta.axis?.umaban)

  // 保存済み開催（11/30）は発効日前なので重ねない
  const saved = JSON.parse(await fs.readFile('src/data/prediction_snapshot.json'))
  const late = saved.races.filter(r => r.race_date === '2026-11-30')
  assert.ok(late.length >= 12, 'nov 30 snapshot present')
  for (const row of late) {
    const entries = (row.predictions || []).map((p, i) => ({
      horse_id: p.horse_id, name: p.name, umaban: i + 1, age: 4, sled_weight: 700, status: null,
    }))
    // even if we mark one as 3yo, date gates it
    if (entries[0]) entries[0].age = 3
    const race = { race_id: row.race_id, race_date: row.race_date, name: row.race_name || row.name || 'C2-1', entries }
    assert.equal(Y.ySignalsEligible(race), false, row.race_id)
  }

  // 12/4 のYカードなら learnedPredict が y_signals を載せる（29特徴の past_form は残る）
  const cards = JSON.parse(await fs.readFile('src/data/racecards/racecard_2026-11-30.json'))
  const yCard = cards.races.find(r => r.entries.filter(e => !isScratched(e)).some(e => e.age <= 3))
  assert.ok(yCard, 'have a Y racecard to clone')
  const future = {
    ...yCard,
    race_date: '2026-12-04',
    race_id: '20261204' + String(yCard.race_id).slice(8),
    entries: yCard.entries.map((e, i) => ({ ...e, horse_id: e.horse_id || ('h' + (e.umaban ?? i + 1)) })),
  }
  const lp = learnedPredict(future)
  assert.ok(lp, 'learnedPredict available after last_result_date')
  assert.equal(lp.y_signals, true)
  const one = Object.values(lp.byHorse)[0]
  assert.equal(typeof one.finish_score, 'number')
  assert.ok('past_form' in one)
  assert.ok(['y_signals', 'y_signals_rain', 'y_signals_p9', 'y_signals_p9_rain', 'y_signals_p9_heavy'].includes(one.score_model), one.score_model)

  // 4歳以上のみのカードを 12/4 にずらしても y_signals は付かない
  const oCard = cards.races.find(r => {
    const st = r.entries.filter(e => !isScratched(e))
    return st.length && st.every(e => e.age >= 4)
  })
  if (oCard) {
    const ofut = {
      ...oCard,
      race_date: '2026-12-04',
      race_id: '20261204' + String(oCard.race_id).slice(8),
      entries: oCard.entries.map((e, i) => ({ ...e, horse_id: e.horse_id || ('h' + (e.umaban ?? i + 1)) })),
    }
    const olp = learnedPredict(ofut)
    if (olp) assert.equal(olp.y_signals, false)
    const osel = buildSelection(ofut, (olp ? Object.entries(olp.byHorse) : []).map(([hid, v], i) => ({
      horse_id: hid, name: ofut.entries[i]?.name, score: v.finish_score, finish_score: v.finish_score, past_form: v.past_form, pred_rank: i + 1, horse_streak: v.horse_streak || 0,
    })))
    assert.notEqual(osel.selection_meta.box_method, 'y_signals')
  }

  console.log(JSON.stringify({
    learned_model_sha: MODEL_SHA,
    extra_max_abs_diff: maxE,
    apply_max_abs_diff: maxS,
    fixture_horses: nH,
    fixture_races: fx.races.length,
    effective_from: YJSON.effective_from_race_date,
    last_result_date: YJSON.last_result_date,
    backtest_full: '390/6751',
    backtest_confirm: '216/3175',
    backtest_confirm_y: '112/1766',
  }))
} finally {
  await server.close()
}
console.log('y-signals-model ok')
