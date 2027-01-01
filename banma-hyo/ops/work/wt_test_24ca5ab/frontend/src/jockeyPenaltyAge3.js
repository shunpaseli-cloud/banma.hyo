// jockey-penalty-age3-v1（2026-12-28〜）: ≤3歳（非重賞で3歳以下を含むレース）だけ、
// 予測BOX内3着内率が低かった3騎手（中山直樹・松本秀克・村上章）の騎乗馬の最終スコアから
// 0.05 × レース内スコアSD（出走予定馬、ddof=0）を引く。
// メムロボブサップは memrobo.js 規約どおり全ペナルティ免除。≥4歳平場・重賞には適用しない。
// 検証: 2023〜2025 train / 2026-01-01〜12-21 test。≤3歳のみ -0.05SD で test 139→140、通算 462→463（≤3歳 210→211）。
// オッズ・人気・発走後情報は使わない。learned_model*.json は読まない。
import { isMemrobo } from './memrobo.js'
import { isGradedRace } from './gradedScoreAge4.js'
import { isScratched } from './cardScoreAge4.js'

export const JOCKEY_PENALTY_AGE3 = Object.freeze({
  version: 'jockey-penalty-age3-v1', effective_from_race_date: '2026-12-28',
  jockeys: Object.freeze(['中山直樹', '松本秀克', '村上章']), penalty_sd: 0.05, layer: '≤3歳',
})

const nk = s => String(s ?? '').normalize('NFKC').replace(/[\s\u3000]/g, '')

/** ≤3歳レイヤー（非重賞かつ出走予定馬に3歳以下がいる）か。 */
export function isAge3Layer(race) {
  if (!race || isGradedRace(race)) return false
  const st = (race.entries || []).filter(e => !isScratched(e))
  return st.some(e => e.age != null && Number.isFinite(+e.age) && +e.age <= 3)
}

/** rows: [{ entry, score }]（score は連勝ペナルティ・class_up 補正後）。戻り値: 各行の減点量（≤0）。 */
export function jockeyPenaltyAge3(race, rows, { date = race?.race_date, cfg = JOCKEY_PENALTY_AGE3 } = {}) {
  const zeros = (rows || []).map(() => 0)
  if (!date || date < cfg.effective_from_race_date) return { applied: false, reason: 'before_effective_date', adj: zeros }
  if (!isAge3Layer(race)) return { applied: false, reason: 'not_age3_layer', adj: zeros }
  const active = rows.map(r => !isScratched(r.entry || {}))
  const xs = rows.filter((_, i) => active[i]).map(r => +r.score).filter(Number.isFinite)
  if (xs.length < 2) return { applied: false, reason: 'too_few_starters', adj: zeros }
  const mean = xs.reduce((a, b) => a + b, 0) / xs.length
  const sd = Math.sqrt(xs.reduce((a, b) => a + (b - mean) ** 2, 0) / xs.length)
  if (!(sd > 0)) return { applied: false, reason: 'zero_sd', adj: zeros }
  const targets = new Set(cfg.jockeys.map(nk))
  const adj = rows.map((r, i) => {
    const e = r.entry || {}
    if (!active[i] || isMemrobo(e) || isMemrobo(e.name)) return 0
    return targets.has(nk(e.jockey)) ? -cfg.penalty_sd * sd : 0
  })
  return { applied: adj.some(v => v !== 0), reason: 'jockey_penalty_age3', sd, adj }
}
