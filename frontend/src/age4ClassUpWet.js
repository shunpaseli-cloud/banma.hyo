// 4歳以上平場 × 発走前水分≥1.8%（雨＋重馬場）だけの BOX スコア補正（age4-classup-wet-v1, 2026-12-07〜）。
// オーナー指示（2026-12-06 22:53/22:54 JST）: 採用ゲートを ROI>120% → ROI>110% に変更し、単独＋2-way 総当たりの1案だけを本番採用。
//   候補: layer=O_normal(≥4歳平場), unit=wet(band_pre≥1.8), features=z_class_up, sign=−1, w=0.5
//   出典: /workspace/banma_band_winner_profiles/shard_1_2way/candidates.csv（O_normal,wet,1,z_class_up,-1,0.5）
//   確認期間 2025-01-01〜2026-11-07: 576R 的中 51→56、ROI 86.09%→115.92%（CI 60.8–198.6%）、raw p=0.246（Holm/BH 非有意）
// 補正: u_i ← u_i − 0.5 × scale(O_normal) / sd_sel(z_class_up) × z_class_up_i
//   class_up = 前走と同系統クラス(ctype一致)で今回クラス値が小さい(=昇級)なら1、同じか降級なら0、前走なし/系統違いは欠損
//   z_class_up = レース内（出走予定馬）で標準化。欠損は平均・SDの計算から除き z=0。有効2頭未満またはSD=0なら全頭0。
//   scale・sd は評価キット（選定期間 2023-01-02〜2024-12-31）の値で固定（下の COEF）。
// ゲート水分は本番の雨モデル切替と同じ値（race.track_moisture > track_moisture_v2(stage1/stage2) > 気象推定 > 1.6）。
// ≤3歳・重賞・水分<1.8 の≥4歳平場には一切触れない。人気・オッズ・当日馬体重は使わない。learned_model*.json は読まない。
import { estimateMoisture } from './moisture.js'

export const CLASSUP_WET = Object.freeze({
  version: 'age4-classup-wet-v1',
  effective_from_race_date: '2026-12-07',
  layer: 'O_normal (非重賞・全頭4歳以上)',
  moisture_threshold: 1.8,
  feature: 'z_class_up', sign: -1, w: 0.5,
  scale_O_normal: 0.5385503793875575,      // 選定期間 O_normal の本番スコア(レース内SD)の中央値
  sd_sel_z_class_up: 0.8900578872832026,   // 選定期間 O_normal 全頭の z_class_up の SD
  COEF: 0.3025367153542223,                // = 0.5 × scale / sd
  adoption_gate: 'confirmation ROI > 110% (600円/R) かつ 的中 ≥ 本番（オーナー訂正 2026-12-06, 120%→110%）',
  confirmation: { races: 576, prod_hits: 51, hits: 56, prod_roi: 0.8609085648148148, roi: 1.159230324074074, roi_ci: [0.6081638423445673, 1.9858350585012154], p_raw_one_sided: 0.24575424575424576 },
})

export function gateMoisture(race) {
  const v = race?.track_moisture != null ? +race.track_moisture : race?.track_moisture_v2 != null ? +race.track_moisture_v2 : null
  if (v != null && Number.isFinite(v)) return v
  const date = race?.race_date
  return (date && estimateMoisture(date)) ?? 1.6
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
  if (!(Number.isFinite(+moisture) && +moisture >= cfg.moisture_threshold)) return { applied: false, reason: 'moisture_below_1.8', u, moisture }
  const z = withinRaceZ(classUps)
  return { applied: true, reason: 'age4_wet_classup', moisture: +moisture, z, u: u.map((x, i) => x + cfg.sign * cfg.COEF * z[i]) }
}
