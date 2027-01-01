// prev-big-loss-boost-age4-v1（2026-12-28〜）: ≥4歳平場（非重賞・出走予定馬が全員4歳以上）だけ、
// 直前走が6着以下または完走せず（中止・失格など着順なし）の馬の BOX 決定スコア（age4-elo 効用 u、
// フォールバック時は card-score u / 29特徴スコア）へ +0.15 × レース内スコアSD（出走予定馬、ddof=0）を足す。
// メムロボブサップは memrobo.js 規約どおり加点しない。≤3歳・重賞には適用しない。
// 直前走 = 当該 race_id より前の最新の出走（取消・除外は出走に数えない）。
//   〜2026-11-28: official_recent_form.json（公式成績、中止・失格を含む）
//   2026-11-29〜: verified_results.json（NAR公式確定結果、中止・失格を含む）
// 検証: 全外し改善案バックテスト 案1「≥4歳平場のみ +0.15SD」。2026 test 140→141、通算 463→464。
// オッズ・人気・発走後情報は使わない。learned_model*.json は読まない。
import FORM from './data/official_recent_form.json' with { type: 'json' }
import VERIFIED from './data/verified_results.json' with { type: 'json' }
import { isMemrobo } from './memrobo.js'
import { isGradedRace } from './gradedScoreAge4.js'
import { isScratched, ageType } from './cardScoreAge4.js'

export const PREV_BIG_LOSS_BOOST_AGE4 = Object.freeze({
  version: 'prev-big-loss-boost-age4-v1', effective_from_race_date: '2026-12-28',
  boost_sd: 0.15, prev_finish_min: 6, layer: '≥4歳平場',
})

const nk = s => String(s ?? '').normalize('NFKC').replace(/[\s\u3000]/g, '')
const NOT_A_START = new Set(['withdrawn', 'excluded', 'cancelled'])

// name -> [[rid, finish|null, status]] （rid 昇順）
let INDEX = null
function index() {
  if (INDEX) return INDEX
  const idx = {}
  const formRaces = FORM?.races || {}
  let formMax = ''
  for (const [rid, race] of Object.entries(formRaces)) {
    if (rid > formMax) formMax = rid
    for (const run of race?.[4] || []) {
      const status = run.length > 2 ? String(run[2] ?? 'finished') : 'finished'
      if (NOT_A_START.has(status)) continue
      ;(idx[nk(run[0])] ||= []).push([rid, run[1] == null ? null : +run[1], status])
    }
  }
  for (const [rid, v] of Object.entries(VERIFIED?.races || {})) {
    if (rid <= formMax) continue
    if (v?.status && v.status !== 'final') continue
    for (const f of v?.finishes || []) {
      const status = String(f?.status ?? 'finished')
      if (NOT_A_START.has(status)) continue
      ;(idx[nk(f.name)] ||= []).push([rid, f.finish == null ? null : +f.finish, status])
    }
  }
  for (const k in idx) idx[k].sort((a, b) => (a[0] < b[0] ? -1 : a[0] > b[0] ? 1 : 0))
  INDEX = idx
  return idx
}

/** 直前走の情報。無ければ null。 */
export function previousStart(name, raceId) {
  const l = index()[nk(name)]
  if (!l || !raceId) return null
  let prev = null
  for (const x of l) { if (x[0] < raceId) prev = x; else break }
  return prev ? { rid: prev[0], finish: prev[1], status: prev[2] } : null
}

/** 直前走が6着以下、または完走せず（着順なし・finished 以外）か。直前走なしは false。 */
export function isPrevBigLoss(name, raceId, cfg = PREV_BIG_LOSS_BOOST_AGE4) {
  const p = previousStart(name, raceId)
  if (!p) return false
  if (p.finish == null || !Number.isFinite(p.finish)) return true
  if (p.status && p.status !== 'finished') return true
  return p.finish >= cfg.prev_finish_min
}

/** ≥4歳平場レイヤー（非重賞かつ出走予定馬が全員4歳以上）か。 */
export function isAge4FlatLayer(race) {
  if (!race || isGradedRace(race)) return false
  return ageType(race) === 'pure_O'
}

/**
 * rows: [{ umaban, name, score, scratched? }]（score は BOX 決定スコア、補正前）
 * 戻り値: 各行の加点量（≥0）
 */
export function prevBigLossBoostAge4(race, rows, { date = race?.race_date, cfg = PREV_BIG_LOSS_BOOST_AGE4 } = {}) {
  const zeros = (rows || []).map(() => 0)
  if (!date || date < cfg.effective_from_race_date) return { applied: false, reason: 'before_effective_date', adj: zeros }
  if (isGradedRace(race)) return { applied: false, reason: 'graded', adj: zeros }
  if (!isAge4FlatLayer(race)) return { applied: false, reason: 'not_age4_flat_layer', adj: zeros }
  const active = rows.map(r => !r.scratched)
  const xs = rows.filter((_, i) => active[i]).map(r => +r.score).filter(Number.isFinite)
  if (xs.length < 2) return { applied: false, reason: 'too_few_starters', adj: zeros }
  const mean = xs.reduce((a, b) => a + b, 0) / xs.length
  const sd = Math.sqrt(xs.reduce((a, b) => a + (b - mean) ** 2, 0) / xs.length)
  if (!(sd > 0)) return { applied: false, reason: 'zero_sd', adj: zeros }
  const rid = race.race_id
  const flags = rows.map((r, i) => active[i] && !isMemrobo(r.name) && isPrevBigLoss(r.name, rid, cfg))
  const adj = flags.map(f => (f ? cfg.boost_sd * sd : 0))
  return { applied: adj.some(v => v !== 0), reason: 'prev_big_loss_boost_age4', sd, adj, flags,
    prev: rows.map(r => previousStart(r.name, rid)) }
}
