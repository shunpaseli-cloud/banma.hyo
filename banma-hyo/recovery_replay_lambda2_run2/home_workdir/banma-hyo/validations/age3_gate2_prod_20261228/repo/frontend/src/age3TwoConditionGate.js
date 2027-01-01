// age3-two-condition-gate-v1（2026-12-28〜）: ≤3歳（非重賞で3歳以下を含むレース）だけ、
// 推奨/見送りを 2条件ゲートで判定する。≥4歳平場・重賞は従来の past_form ゲートのまま一切変えない。
//   購入（推奨）: top3_mass > 0.6583 かつ gap12_sd < 1.0448
//   見送り      : top3_mass <= 0.6583 または gap12_sd >= 1.0448
// 計算式は validations/miss_deep_dive_20261228/build_dataset2.py と同一:
//   sd        = 出走馬スコアの母標準偏差（ddof=0）。sd==0 のときは 1e-9
//   gap12_sd  = (1位スコア − 2位スコア) / sd
//   top3_mass = Σ_{上位3頭} exp((s−max)/sd) / Σ_{全馬} exp((s−max)/sd)   （温度=sd のソフトマックス占有率）
// スコアは ≤3歳の BOX 決定スコア（保存予想の predictions[].score）。オッズ・人気・発走後情報は使わない。
// learned_model*.json は読まない・変更しない。




export const AGE3_TWO_CONDITION_GATE = Object.freeze({
  version: 'age3-two-condition-gate-v1',
  effective_from_race_date: '2026-12-28',
  layer: '≤3歳',
  top3_mass_gt: 0.6583,
  gap12_sd_lt: 1.0448,
  rule: '≤3歳のみ: top3_mass > 0.6583 かつ gap12_sd < 1.0448 なら推奨、それ以外は見送り（past_form ゲートの代わり）',
})

/** レース内スコアから sd / gap12_sd / top3_mass を計算（build_dataset2.py と同一式）。 */
export function gateMetrics(scores) {
  const s = (scores || []).map(Number).filter(Number.isFinite)
  const n = s.length
  if (n < 3) return null
  const mean = s.reduce((a, b) => a + b, 0) / n
  let sd = Math.sqrt(s.reduce((a, b) => a + (b - mean) ** 2, 0) / n)
  if (!sd) sd = 1e-9
  const ss = [...s].sort((a, b) => b - a)
  const mx = ss[0]
  const gap12_sd = (ss[0] - ss[1]) / sd
  let denom = 0
  for (const v of s) denom += Math.exp((v - mx) / sd)
  let num = 0
  for (let i = 0; i < 3; i++) num += Math.exp((ss[i] - mx) / sd)
  return { n, sd, gap12_sd, top3_mass: num / denom }
}

/** 購入（ゲート通過）判定。極性: top3_mass > 0.6583 かつ gap12_sd < 1.0448。 */
export function gatePasses(m, cfg = AGE3_TWO_CONDITION_GATE) {
  if (!m) return false
  return m.top3_mass > cfg.top3_mass_gt && m.gap12_sd < cfg.gap12_sd_lt
}

export function gateApplies(race, cfg = AGE3_TWO_CONDITION_GATE) {
  const date = race?.race_date || (race?.race_id ? `${race.race_id.slice(0, 4)}-${race.race_id.slice(4, 6)}-${race.race_id.slice(6, 8)}` : null)
  if (!date || date < cfg.effective_from_race_date) return false
  return isAge3Layer(race)
}

/** 出走予定馬（取消・除外を除く）の保存スコア。 */
export function starterScores(race, preds) {
  const byId = new Map((race?.entries || []).map(e => [e.horse_id, e]))
  const byUm = new Map((race?.entries || []).map(e => [Number(e.umaban), e]))
  return (preds || []).filter(p => {
    const e = byId.get(p.horse_id) || byUm.get(Number(String(p.horse_id || '').split('-').pop()))
    return !(e && isScratched(e))
  }).map(p => p.score).filter(v => v != null && Number.isFinite(+v)).map(Number)
}

const fmt = (v, d = 4) => (v == null || !Number.isFinite(+v) ? '不明' : (+v).toFixed(d))
function confLabel(c) {
  if (c >= 0.75) return '高'
  if (c >= 0.55) return '中'
  if (c >= 0.40) return 'やや低'
  return '低'
}

function gateText(m, pass, cfg) {
  const vals = `上位3頭占有率 ${fmt(m?.top3_mass)}（>${cfg.top3_mass_gt}）・1位−2位差 ${fmt(m?.gap12_sd)}SD（<${cfg.gap12_sd_lt}）`
  if (pass) return `【推奨】3歳以下レースの2条件ゲート（${cfg.version}）を通過: ${vals}。`
  const why = []
  if (!(m && m.top3_mass > cfg.top3_mass_gt)) why.push(`上位3頭占有率 ${fmt(m?.top3_mass)} ≤ ${cfg.top3_mass_gt}`)
  if (!(m && m.gap12_sd < cfg.gap12_sd_lt)) why.push(`1位−2位差 ${fmt(m?.gap12_sd)}SD ≥ ${cfg.gap12_sd_lt}`)
  return `【見送り】3歳以下レースの2条件ゲート（${cfg.version}）不通過: ${why.join('、')}。${vals}。買い目は参考表示のみ。`
}

/**
 * 生成時: buildRaceRecommendation / buildSelection の結果に ≤3歳2条件ゲートを適用する。
 * 対象外（適用日前・≥4歳平場・重賞）は入力をそのまま返す。
 */
export function applyAge3GateToRecommendation(race, preds, rec, cfg = AGE3_TWO_CONDITION_GATE) {
  if (!rec || !gateApplies(race, cfg)) return rec
  const m = gateMetrics(starterScores(race, preds))
  if (!m) return rec
  const pass = gatePasses(m, cfg)
  const meta = rec.selection_meta || {}
  const legacy = { recommended: !!rec.recommended, gate_skip: !!meta.gate_skip, gate_reason: meta.gate_reason ?? null, confidence: rec.confidence }
  let confidence = rec.confidence
  if (pass !== !!rec.recommended) {
    const moist = meta.track_moisture ?? null
    const info = lookupConfidence({ pf: meta.axis?.past_form ?? 0.5, field: meta.field_size ?? (race.entries?.length || 0), moist, isGrade: !!meta.is_grade })
    confidence = info.confidence
    if (!pass) confidence = Math.min(confidence, 0.25)
    if (meta.memrobo_axis) confidence = Math.min(0.95, confidence + 0.05)
  }
  const reason = pass ? null : gateText(m, false, cfg).replace(/^【見送り】/, '').replace(/。買い目は参考表示のみ。$/, '')
  let comment = String(rec.selection_comment || '')
  comment = comment.replace(/^【(推奨|見送り)】.*?。(?=\s|$)/, gateText(m, pass, cfg))
  if (!/^【(推奨|見送り)】3歳以下/.test(comment)) comment = gateText(m, pass, cfg) + ' ' + comment
  if (pass !== !!rec.recommended) comment = comment.replace(/自信度 \d\.\d\d（[^）]*）/, `自信度 ${confidence.toFixed(2)}（${confLabel(confidence)}）`)
  comment = comment.replace('学習着順スコアと past_form ゲートのみ', '学習着順スコアと、3歳以下は2条件ゲート（上位3頭占有率・1位−2位差）')
  return {
    ...rec,
    recommended: pass,
    confidence,
    selection_comment: comment,
    selection_meta: {
      ...meta,
      recommended: pass,
      confidence,
      confidence_label: confLabel(confidence),
      gate_skip: !pass,
      gate_reason: reason,
      age3_two_condition_gate: {
        version: cfg.version, applied: true, top3_mass: +m.top3_mass.toFixed(6), gap12_sd: +m.gap12_sd.toFixed(6), sd: +m.sd.toFixed(6),
        top3_mass_gt: cfg.top3_mass_gt, gap12_sd_lt: cfg.gap12_sd_lt, pass, legacy_past_form_gate: legacy,
      },
    },
  }
}

/**
 * 表示時: 保存済みスナップショット行（pred-20261228T125738JST-4ea8b8324121 等）を書き換えずに、
 * ≤3歳の推奨/見送りだけを2条件ゲートで読み替える。保存行そのものは変更しない（新しいオブジェクトを返す）。
 */
export function applyAge3GateToSavedRow(row, race, cfg = AGE3_TWO_CONDITION_GATE) {
  if (!row || row.prediction_status !== 'available' || !race) return row
  if (row.selection_meta?.age3_two_condition_gate?.applied) return row
  if (!gateApplies({ ...race, race_date: row.race_date || race.race_date }, cfg)) return row
  const rec = applyAge3GateToRecommendation(race, row.predictions, { recommended: row.recommended, confidence: row.confidence, selection_comment: row.selection_comment, selection_meta: row.selection_meta }, cfg)
  if (rec.selection_meta === row.selection_meta) return row
  return { ...row, recommended: rec.recommended, confidence: rec.confidence, selection_comment: rec.selection_comment, selection_meta: rec.selection_meta, saved_recommended_before_age3_gate: row.recommended }
}
