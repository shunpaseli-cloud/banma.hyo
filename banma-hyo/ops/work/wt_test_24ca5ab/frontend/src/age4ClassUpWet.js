// 4歳以上平場 × 帯水分≥1.8%（雨＋重馬場）だけの BOX スコア補正。
// v3（2026-12-14〜, 本番既定）: age4-classup-wet-v3-prevday-tiered — 前日帯 yhat を2段に分ける（4帯案の検証 OB_PREV_t2.5_w0.5）。
//   yhat ≥2.5: 重み0.5（COEF 0.3025）／ 1.8 ≤ yhat < 2.5: 重み0.25（COEF 0.1513, v2と同一）／ yhat < 1.8: 補正なし。帯の入力（L・P0・yhat式）は v2 と同一。
//   オーナー採用ルール（2026-12-13）: 確認期間の3層合計が本番256を1本でも上回れば即採用 → 257（≤3歳122 / ≥4歳平場131 / 重賞4, ROI 93.3%）。
//     ブートストラップ（1000回・開催日ブロック）差 +1本, 95%CI −2〜+4, 片側p 0.389。選定期間（2023–24）は本番と同一の188本（同点の中から列挙順で選定）。
//     （/workspace/banma_moisture_4band/report.md, outputs/confirmation_chosen.csv）。2026-12-14 より前のレース日は従来どおり（12/13 は v2 のまま）。
//   config フラグ CLASSUP_TIERED=false で v2（全域 w0.25）に戻せる。
// v2（2026-12-13〜12-13）: age4-classup-wet-v2-prevday — 前日帯（band_source='prevday'）、重み0.25（COEF 0.1513）。
//   オーナー指示（2026-12-13）: 採用ルール「確認期間の3層合計が本番252を1本でも上回れば即採用」で前日帯版（255）を本番採用。
//   前日帯: yhat = 0.777 + 0.485·L + 0.322·log1p(P0)（評価キット prevday_v2/kit/band_prev_model.json と同一係数、選定期間のみで当てはめ）
//     L = 直前の開催日の最終R NAR公式実測水分、P0 = 前日発行の当日雨量予報（Open-Meteo previous-runs precipitation_previous_day1 の日合計, 帯広）
//     P0 が取れない日は yhat = L（L のみ、確認期間253）。L 未確定なら帯なし＝補正しない。
//     値はカード作成時（04:1x JST）に scripts/band_prevday.py が src/data/band_prevday.json に一度だけ保存（point-in-time・監査用）。
//   確認期間 2025-01-01〜2026-11-07（3,175R, 600円/R）: 3層合計 255 的中・ROI 92.4%（≤3歳121 / ≥4歳平場130 / 重賞4）vs 旧本番 252・96.2%（121/127/4）
//     （/workspace/banma_prod_change_20261213_prevday_classup/harness_reconfirm.json）
// v1（2026-12-07〜12-12）: age4-classup-wet-v1 — 公式実測帯（official_pre_race）、重み0.5（COEF 0.3025）。
//   config フラグ CLASSUP_BAND_SOURCE='official_pre_race' で v1 に戻せる。2026-12-13 より前のレース日は常に v1 の挙動（過去分の再現性）。
// 補正: u_i ← u_i − w × scale(O_normal) / sd_sel(z_class_up) × z_class_up_i
//   class_up = 前走と同系統クラス(ctype一致)で今回クラス値が小さい(=昇級)なら1、同じか降級なら0、前走なし/系統違いは欠損
//   z_class_up = レース内（出走予定馬）で標準化。欠損は平均・SDの計算から除き z=0。有効2頭未満またはSD=0なら全頭0。
// S2（当日1R補正）・気象推定・既定値1.6・当日の発走後情報は使わない。≤3歳・重賞には一切触れない。人気・オッズ・当日馬体重は使わない。learned_model*.json は読まない。
import BAND_PREVDAY from './data/band_prevday.json' with { type: 'json' }

// ---- config flag: 'prevday'（本番既定, v2）| 'official_pre_race'（v1 に戻す）
export const CLASSUP_BAND_SOURCE = 'prevday'
// ---- config flag: true（本番既定, v3 を 2026-12-14 から使う）| false（v2 のまま）
export const CLASSUP_TIERED = true

const COMMON = {
  layer: 'O_normal (非重賞・全頭4歳以上)', moisture_threshold: 1.8, feature: 'z_class_up', sign: -1,
  scale_O_normal: 0.5385503793875575,      // 選定期間 O_normal の本番スコア(レース内SD)の中央値
  sd_sel_z_class_up: 0.8900578872832026,   // 選定期間 O_normal 全頭の z_class_up の SD
}
export const CLASSUP_VARIANTS = Object.freeze({
  prevday: Object.freeze({
    ...COMMON, version: 'age4-classup-wet-v2-prevday', effective_from_race_date: '2026-12-13', band_source: 'prevday', w: 0.25,
    COEF: 0.15126835767711114,             // = 0.25 × scale / sd
    band_model: { version: 'band-prev-v2-20261206', coef: [0.7770628077596384, 0.48529863341640816, 0.3223385080660951], formula: 'yhat = c0 + c1*L + c2*log1p(P0); P0 missing -> yhat = L; L missing -> no band' },
    adoption_rule: '確認期間の3層合計的中が本番252を1本でも上回れば即採用（オーナー 2026-12-13）。ROI・有意差は参考。',
    confirmation: { period: '2025-01-01..2026-11-07', races: 3175, total_hits: 255, total_roi: 0.9240472440944881, layers: { Y: [121, 1.0868912797281993], O_normal: [130, 0.7296296296296296], O_graded: [4, 0.303125] },
      baseline_252: { total_hits: 252, total_roi: 0.9620314960629922, layers: { Y: [121, 1.0868912797281993], O_normal: [127, 0.8172113289760349], O_graded: [4, 0.303125] } },
      L_only_fallback_total_hits: 253, boot_d_hits_ci95: [-8.0, 13.9], p_one_sided: 0.3157 },
  }),
  prevday_tiered: Object.freeze({
    ...COMMON, version: 'age4-classup-wet-v3-prevday-tiered', effective_from_race_date: '2026-12-14', band_source: 'prevday',
    // 2段: yhat>=tier_threshold で重み0.5、それ未満（かつ >=1.8）は 0.25。w / COEF は低段（v2と同一）。
    w: 0.25, COEF: 0.15126835767711114,
    tiers: Object.freeze([
      Object.freeze({ min_yhat: 2.5, w: 0.5, COEF: 0.3025367153542223 }),    // = 0.5 × scale / sd
      Object.freeze({ min_yhat: 1.8, w: 0.25, COEF: 0.15126835767711114 }),  // = 0.25 × scale / sd
    ]),
    tier_threshold: 2.5,
    band_model: { version: 'band-prev-v2-20261206', coef: [0.7770628077596384, 0.48529863341640816, 0.3223385080660951], formula: 'yhat = c0 + c1*L + c2*log1p(P0); P0 missing -> yhat = L; L missing -> no band' },
    validation_variant: 'OB_PREV_t2.5_w0.5',
    adoption_rule: '確認期間の3層合計的中が本番256を1本でも上回れば即採用（オーナー 2026-12-13）。ROI・有意差は参考。',
    confirmation: { period: '2025-01-01..2026-11-07', races: 3175, total_hits: 257, total_roi: 0.933, layers: { Y: 122, O_normal: 131, O_graded: 4 }, hit_rate: 257 / 3175,
      baseline_256: { total_hits: 256, total_roi: 0.936, layers: { Y: 122, O_normal: 130, O_graded: 4 } },
      boot_d_hits_ci95: [-2.0, 4.0], p_one_sided: 0.389, selection_period_hits: 188, selection_baseline_hits: 188,
      note: '選定期間（2023–24）では本番と同一結果（変更レース0）。確認期間で結果が変わったのは3R（2勝1敗）。' },
  }),
  official_pre_race: Object.freeze({
    ...COMMON, version: 'age4-classup-wet-v1', effective_from_race_date: '2026-12-07', band_source: 'official_pre_race', w: 0.5,
    COEF: 0.3025367153542223,              // = 0.5 × scale / sd
    confirmation: { band_source: 'official_pre_race', races: 624, days: 126, prod_hits: 55, hits: 59, prod_roi: 0.873477564102564, roi: 1.1278044871794872, roi_ci: [0.5946239167067887, 1.9589915325836853], boxes_changed: 42 },
  }),
})
/** レース日に使う設定。2026-12-14 以降は v3（前日帯2段, CLASSUP_TIERED）、12-13 は v2、それより前は v1（公式実測帯 w0.5）。 */
export function classupConfigFor(date, source = CLASSUP_BAND_SOURCE, tiered = CLASSUP_TIERED) {
  if (source === 'prevday' && tiered && date >= CLASSUP_VARIANTS.prevday_tiered.effective_from_race_date) return CLASSUP_VARIANTS.prevday_tiered
  if (source === 'prevday' && !(date >= CLASSUP_VARIANTS.prevday.effective_from_race_date)) return CLASSUP_VARIANTS.official_pre_race
  return CLASSUP_VARIANTS[source === 'prevday' ? 'prevday' : 'official_pre_race']
}
export const CLASSUP_WET = CLASSUP_VARIANTS[CLASSUP_BAND_SOURCE === 'prevday' ? 'prevday' : 'official_pre_race']

/** 保存済みの前日帯（race.band_prevday があれば優先、無ければ src/data/band_prevday.json の当日分）。 */
export function prevdayBand(race, store = BAND_PREVDAY) {
  const b = race?.band_prevday ?? store?.days?.[race?.race_date] ?? null
  if (!b || b.band_source !== 'prevday' || b.race_date !== race?.race_date) return null
  return b
}

// 帯の水分ソース。S2（当日1R補正後）と発走後の情報は使わない（オーナー裁定 2026-12-06 23:0x）。
//   'prevday'               : 前日帯 yhat（band_prevday.json, カード作成時に保存）。無ければ補正しない。
//   'official_pre_race'     : NAR 公式実測（race.track_moisture。発走前に公表された値のみをカードに入れること）。無ければ補正しない。
//   'stage1_prevday'        : v2 stage1（race.track_moisture_v2_stage が stage1* のときだけ）。無ければ補正しない。
//   'official_then_stage1'  : 公式実測があればそれ、無ければ stage1。
export const BAND_SOURCES = ['prevday', 'official_pre_race', 'stage1_prevday', 'official_then_stage1']
export function gateMoisture(race, source = classupConfigFor(race?.race_date).band_source) {
  if (!BAND_SOURCES.includes(source)) throw new Error('unknown band source ' + source)
  if (source === 'prevday') {
    const b = prevdayBand(race)
    const y = b?.yhat != null && Number.isFinite(+b.yhat) ? +b.yhat : null
    return { value: y, source: y != null ? 'prevday' : null, band: b ? { band_source: 'prevday', yhat: b.yhat, L: b.L, L_date: b.L_date, P0_mm: b.P0_mm, P0_status: b.P0_status, fallback: b.fallback ?? null, band: b.band, computed_at: b.computed_at, model_version: b.model_version } : { band_source: 'prevday', yhat: null, status: 'band_not_saved' } }
  }
  const off = race?.track_moisture != null && Number.isFinite(+race.track_moisture) ? +race.track_moisture : null
  const st = String(race?.track_moisture_v2_stage ?? '')
  const s1 = race?.track_moisture_v2 != null && Number.isFinite(+race.track_moisture_v2) && st.startsWith('stage1') ? +race.track_moisture_v2 : null
  if (source === 'official_pre_race') return { value: off, source: off != null ? 'official' : null }
  if (source === 'stage1_prevday') return { value: s1, source: s1 != null ? 'stage1' : null }
  return off != null ? { value: off, source: 'official' } : { value: s1, source: s1 != null ? 'stage1' : null }
}

/** cardFeatures の行から class_up（1/0/null）。 */
export function classUp(row) {
  if (!row?.f || row.f.class_unknown_or_switch !== 0 || !Number.isFinite(+row.f.class_change)) return null
  return +row.f.class_change < 0 ? 1 : 0
}

/** レース内 z（欠損は統計から除外して 0）。評価キット lib_frame.Frame.z と同一（母SD, ddof=0）。 */
export function withinRaceZ(vals) {
  const ok = vals.map(v => v != null && Number.isFinite(+v))
  const xs = vals.filter((_, i) => ok[i]).map(Number)
  if (xs.length < 2) return vals.map(() => 0)
  const m = xs.reduce((s, x) => s + x, 0) / xs.length
  const sd = Math.sqrt(xs.reduce((s, x) => s + (x - m) ** 2, 0) / xs.length)
  if (!(sd > 0)) return vals.map(() => 0)
  return vals.map((v, i) => (ok[i] ? (+v - m) / sd : 0))
}

/** u（効用）に補正を掛ける。applied=false のときは u をそのまま返す。 */
export function applyClassUpWet(u, classUps, { date, moisture, cfg = CLASSUP_WET } = {}) {
  if (!date || date < cfg.effective_from_race_date) return { applied: false, reason: 'before_effective_date', u }
  if (moisture == null || !Number.isFinite(+moisture)) return { applied: false, reason: 'band_moisture_unavailable', u, moisture: null }
  if (+moisture < cfg.moisture_threshold) return { applied: false, reason: 'moisture_below_1.8', u, moisture: +moisture }
  const z = withinRaceZ(classUps)
  const tier = cfg.tiers ? cfg.tiers.find(t => +moisture >= t.min_yhat) : null   // 2段（v3）: 上の段から順に判定
  const w = tier ? tier.w : cfg.w, coef = tier ? tier.COEF : cfg.COEF
  return { applied: true, reason: 'age4_wet_classup', moisture: +moisture, z, w, coef, u: u.map((x, i) => x + cfg.sign * coef * z[i]) }
}
