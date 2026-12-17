// BOX 3頭の選定だけを切り替える層（t269u / t279u）。
// - 重賞かつ4歳以上のみ（effective_from 以降）: card-score と graded5 を等重み合成
// - 非重賞の4歳以上のみ（2026-12-04以降）: age4-elo-r5（出走表17特徴＋Elo相対）。2026-12-07以降は発走前水分≥1.8%で class_up 補正（age4-classup-wet-v1）。履歴ギャップ等で使えなければ card-score-age4 → 29特徴
// - 非重賞の4歳以上のみ（2026-12-03以前）: card-score-age4
// - 3歳以下を含むレース（2026-12-04以降）: y_signals（29+信号）。それ以前・年齢欠測は29特徴
// 点数(6点)・購入/見送りゲート・自信度は常に29特徴の軸（confidence_axis）で従来どおり。
import { buildRaceRecommendation } from './selectionReason.js'
import { cardBoxAge4, CARD } from './cardScoreAge4.js'
import { gradedCombineBox, isGradedRace, GRADED } from './gradedScoreAge4.js'
import { ySignalsEligible, YMODEL } from './ySignalsGate.js'
import { eloBoxAge4, AGE4_ELO, age4ModelFor } from './age4Elo.js'
import { AGE3_CLASSUP_HEAVY } from './age3ClassUpHeavy.js'

const r4 = v => (v == null || !Number.isFinite(+v) ? null : +(+v).toFixed(4))

function applyBox(rec, race, preds, boxHorsesMeta, method, extra = {}) {
  const meta = rec.selection_meta
  const byUmaban = new Map(), um = p => Number((race.entries || []).find(e => e.horse_id === p.horse_id)?.umaban)
  for (const p of preds || []) byUmaban.set(um(p), p)
  const top3 = boxHorsesMeta.map(h => { const p = byUmaban.get(h.umaban); return { umaban: h.umaban, name: h.name, score: r4(p?.score), past_form: r4(p?.past_form) } })
  const lead = byUmaban.get(boxHorsesMeta[0].umaban), lh = boxHorsesMeta[0]
  const axis = { horse_id: lead?.horse_id ?? lh.horse_id, umaban: lh.umaban, name: lh.name, score: r4(lead?.score), finish_score: r4(lead?.finish_score), past_form: r4(lead?.past_form), past_form_ok: meta.axis?.past_form_ok ?? null, horse_streak: lead?.horse_streak ?? 0, jockey_streak: lead?.jockey_streak ?? null, top_contribs: (lead?.top_contribs || []).slice(0, 5) }
  const boxHorses = boxHorsesMeta.map(h => `${h.umaban}番${h.name}`)
  const ax = meta.axis
  const label = method === 'graded5_card_combined'
    ? `重賞×4歳以上の出走表スコアと直近5走モデルの合成（${GRADED?.version || 'graded5'}）`
    : method === 'age4_elo'
      ? `4歳以上平場の出走表評価＋Elo相対（${extra.age4_elo_version ?? AGE4_ELO.version}）`
      : `4歳以上限定の出走表評価（${CARD.version}）`
  const comment = rec.selection_comment.replace(/主買い目は三連単三頭ボックス6点（[^）]*）。/, `主買い目は三連単三頭ボックス6点（${boxHorses.join('−')}の全順列）。`) +
    ` 買い目の3頭は${label}で選定。自信度と推奨/見送りは29特徴の軸${ax ? ` ${ax.umaban}番${ax.name}` : ''}で従来どおり判定。`
  return {
    ...rec, selection_comment: comment,
    selection_meta: {
      ...meta, ...extra.meta,
      top3, axis, box_horses: boxHorses,
      card_score_version: CARD?.version ?? null,
      card_history_through: extra.card_history_through ?? null,
      graded5_version: GRADED?.version ?? null,
      ...(method === 'age4_elo' ? { age4_elo_version: extra.age4_elo_version ?? AGE4_ELO.version } : {}),
      graded_history_through: extra.graded_history_through ?? null,
      is_graded_race: !!extra.is_graded_race,
      card_box: extra.meta?.card_box || { ranks: boxHorsesMeta.map(h => h.umaban), model29_top3: meta.top3.map(h => h.umaban), ...(extra.card_box || {}) },
      confidence_axis: ax, box_method: method,
      box_method_reason: extra.meta?.box_method_reason ?? null,
    },
  }
}

export function buildSelection(race, preds, { laterCards = [] } = {}) {
  const rec = buildRaceRecommendation(race, preds)
  const gradedFlag = isGradedRace(race)

  // 重賞×pure_O: 合成を優先
  if (gradedFlag) {
    const g = gradedCombineBox(race, { laterCards })
    if (g.reason === 'before_effective_date') return rec
    if (g.eligible) {
      return applyBox(rec, race, preds, g.box, 'graded5_card_combined', {
        is_graded_race: true,
        card_history_through: g.card_history_through,
        graded_history_through: g.history_through,
        meta: {
          box_method_reason: g.memrobo_forced ? 'graded_pure_O_memrobo_forced' : 'graded_pure_O',
          graded_box: { scores: g.scores, memrobo_forced: g.memrobo_forced, history_gap_horses: g.history_gap_horses },
        },
      })
    }
    // 重賞でも合成不可なら card / 29特徴へフォールバック
  }

  // 非重賞×pure_O（2026-12-04以降）: Elo相対モデルを優先。使えないときは理由を残して従来の card-score-age4 / 29特徴へ
  let eloFallback = null
  if (!gradedFlag) {
    const el = eloBoxAge4(race, { laterCards })
    if (el.eligible) {
      return applyBox(rec, race, preds, el.box, 'age4_elo', {
        is_graded_race: false,
        age4_elo_version: el.model_version,
        card_history_through: el.history_through,
        meta: {
          box_method_reason: el.memrobo_forced ? 'pure_O_memrobo_forced' : 'pure_O',
          card_box: { mass: +el.box_mass.toFixed(6), ranks: el.box.map(h => h.card_rank), model29_top3: rec.selection_meta.top3.map(h => h.umaban) },
          age4_elo_box: { scores: el.scores.map(s => ({ umaban: s.umaban, u: +s.u.toFixed(6), elo: s.elo, elo_found: s.elo_found, ...(el.classup_wet?.applied ? { u_base: +s.u_base.toFixed(6), class_up: s.class_up, z_class_up: +s.z_class_up.toFixed(6) } : {}) })) },
          ...(el.classup_wet && el.classup_wet.reason !== 'before_effective_date' ? { age4_classup_wet: el.classup_wet } : {}),
        },
      })
    }
    if (el.reason !== 'before_effective_date' && !['pure_Y', 'mixed', 'age_or_sled_missing'].includes(el.reason)) eloFallback = { reason: el.reason, history_gap_horses: el.history_gap_horses ?? null, history_through: el.history_through ?? null }
  }

  const card = cardBoxAge4(race, { laterCards })
  if (card.reason === 'before_effective_date') return rec
  const meta = rec.selection_meta
  const fb = eloFallback ? { age4_elo_fallback: eloFallback, age4_elo_version: age4ModelFor(race.race_date).version } : {}
  if (!card.eligible) {
    const y = ySignalsEligible(race, YMODEL, race.race_date)
    return {
      ...rec,
      selection_meta: {
        ...meta,
        box_method: y ? 'y_signals' : 'model29',
        box_method_reason: y ? 'y_layer_signals' : card.reason,
        ...(y && preds?.some(p => p.age3_classup_heavy) ? { age3_classup_heavy: { version: AGE3_CLASSUP_HEAVY.version, applied: true, yhat: preds.find(p => p.age3_classup_heavy).age3_classup_heavy.yhat, w: AGE3_CLASSUP_HEAVY.w, coef: AGE3_CLASSUP_HEAVY.COEF, threshold: AGE3_CLASSUP_HEAVY.moisture_threshold } } : {}),
        card_score_version: CARD?.version ?? null,
        graded5_version: GRADED?.version ?? null,
        is_graded_race: gradedFlag,
        ...fb,
      },
    }
  }
  return applyBox(rec, race, preds, card.box, 'card_score_age4', {
    is_graded_race: gradedFlag,
    card_history_through: card.history_through,
    meta: {
      ...fb,
      box_method_reason: card.memrobo_forced ? 'pure_O_memrobo_forced' : 'pure_O',
      card_box: { mass: +card.box_mass.toFixed(6), ranks: card.box.map(h => h.card_rank), model29_top3: meta.top3.map(h => h.umaban) },
    },
  })
}
