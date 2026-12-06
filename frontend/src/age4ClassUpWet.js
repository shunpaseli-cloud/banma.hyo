// 4歳以上平場 × 発走前水分≥1.8%（雨＋重馬場）だけの BOX スコア補正（age4-classup-wet-v1, 2026-12-07〜）。
// オーナー指示（2026-12-06 22:53/22:54 JST）: 採用ゲートを ROI>120% → ROI>110% に変更し、単独＋2-way 総当たりの1案だけを本番採用。
//   候補: layer=O_normal(≥4歳平場), unit=wet(band_pre≥1.8), features=z_class_up, sign=−1, w=0.5
//   出典: /workspace/banma_band_winner_profiles/shard_1_2way/candidates.csv（O_normal,wet,1,z_class_up,-1,0.5）
//   確認期間 2025-01-01〜2026-11-07: 576R 的中 51→56、ROI 86.09%→115.92%（CI 60.8–198.6%）、raw p=0.246（Holm/BH 非有意）
// 帯ソース別の再評価（同じ係数・再選定なし, 確認期間 ≥4歳平場, ROI>110%かつ的中≥本番）:
//   S2(禁止・元の選定) 51→56 115.9% / 公式実測(当該R) 55→59 112.8% 通過 / 前回公式値 54→59 110.9% 通過 /
//   stage1(前日予報) 57→59 86.8% 不通過 / 前開催日最終R 51→52 77.9% 不通過（/workspace/banma_prod_change_20261206_classup/bandsource_eval.json）
// 補正: u_i ← u_i − 0.5 × scale(O_normal) / sd_sel(z_class_up) × z_class_up_i
//   class_up = 前走と同系統クラス(ctype一致)で今回クラス値が小さい(=昇級)なら1、同じか降級なら0、前走なし/系統違いは欠損
//   z_class_up = レース内（出走予定馬）で標準化。欠損は平均・SDの計算から除き z=0。有効2頭未満またはSD=0なら全頭0。
//   scale・sd は評価キット（選定期間 2023-01-02〜2024-12-31）の値で固定（下の COEF）。
// ゲート水分は band_source で選ぶ（下記 gateMoisture）。S2・気象推定・既定値1.6 は使わない。
// ≤3歳・重賞・水分<1.8 の≥4歳平場には一切触れない。人気・オッズ・当日馬体重は使わない。learned_model*.json は読まない。

export const CLASSUP_WET = Object.freeze({
  version: 'age4-classup-wet-v1',
  effective_from_race_date: '2026-12-07',
  band_source: 'official_pre_race',        // 本番既定: NAR公式実測のみ。S2・気象推定・既定1.6は不使用。無ければ補正しない
  layer: 'O_normal (非重賞・全頭4歳以上)',
  moisture_threshold: 1.8,
  feature: 'z_class_up', sign: -1, w: 0.5,
  scale_O_normal: 0.5385503793875575,      // 選定期間 O_normal の本番スコア(レース内SD)の中央値
  sd_sel_z_class_up: 0.8900578872832026,   // 選定期間 O_normal 全頭の z_class_up の SD
  COEF: 0.3025367153542223,                // = 0.5 × scale / sd
  adoption_gate: 'confirmation ROI > 110% (600円/R) かつ 的中 ≥ 本番（オーナー訂正 2026-12-06, 120%→110%）',
  confirmation_s2_historical: { races: 576, prod_hits: 51, hits: 56, prod_roi: 0.8609085648148148, roi: 1.159230324074074, roi_ci: [0.6081638423445673, 1.9858350585012154], p_raw_one_sided: 0.24575424575424576, note: 'S2 band used only for original selection; not used in production' },
  confirmation: { band_source: 'official_pre_race', races: 624, days: 126, prod_hits: 55, hits: 59, prod_roi: 0.873477564102564, roi: 1.1278044871794872, roi_ci: [0.5946239167067887, 1.9589915325836853], p_raw_one_sided: 0.2677322677322677, boxes_changed: 42 },
})

// 帯の水分ソース（差し替え可能）。S2（当日1R補正後）と発走後の情報は使わない（オーナー裁定 2026-12-06 23:0x）。
//   'official_pre_race'     : NAR 公式実測（race.track_moisture。発走前に公表された値のみをカードに入れること）。無ければ補正しない。
//   'stage1_prevday'        : v2 stage1（前開催日最終R公式水分＋前日発表予報。race.track_moisture_v2_stage が stage1* のときだけ）。無ければ補正しない。
//   'official_then_stage1'  : 公式実測があればそれ、無ければ stage1。
export const BAND_SOURCES = ['official_pre_race', 'stage1_prevday', 'official_then_stage1']
export function gateMoisture(race, source = CLASSUP_WET.band_source) {
  if (!BAND_SOURCES.includes(source)) throw new Error('unknown band source ' + source)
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
  return { applied: true, reason: 'age4_wet_classup', moisture: +moisture, z, u: u.map((x, i) => x + cfg.sign * cfg.COEF * z[i]) }
}
