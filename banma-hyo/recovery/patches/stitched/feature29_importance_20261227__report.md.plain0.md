}

export function moistBand(m) {
  if (m == null || Number.isNaN(+m)) return 'unk'
  const v = +m
  if (v < 1.5) return 'dry'
  if (v < 1.8) return 'mid'
  if (v < 3.0) return 'wet'
  return 'heavy'
}

export function gradeBand(isGrade) {
  return isGrade ? 'grade' : 'normal'
====
6:- **再現あり（的中・回収率の両方でtrain/testとも正）**: last5_fin_mean（1位）、body_weight（3位）、jockey_win_rate_100（4位）、last5_fin_std（6位）、sled_change_vs_last3mean（9位）、sled_change_prev（10位）、same_moist_bucket_fin_mean（13位）、moist_x
7:- **片軸再現**: gate（2位）、umaban（5位）、same_jockey_fin_mean（7位）、sex_male（8位）、horse_starts（11位）、jockey_win_streak（12位）、body_x_sled（17位）、jockey_count（20位）、moist_x_body（27位）、same_jockey_n（28位）／回収率のみ: なし
8:- **寄与ほぼゼロ**: est_moist（23位）、field（24位）、race_no（25位）、is_grade（26位）、sex_gelding（29位）
49:| 13 | same_moist_bucket_fin_mean | 1. 再現あり（的中・回収率とも） | 2 | 5 | 1.40 (3.93) | 4.57 (2.50) | 2.83 | 10.06 | 1.17 (1.90) | 3.87 (4.41) | 6/-1 | 5.60/-3.00 | 0.0009 | 0.0172 |
50:| 14 | moist_x_sled | 1. 再現あり（的中・回収率とも） | 5 | 2 | 5.63 (2.37) | 1.90 (0.99) | 2.09 | 5.16 | 2.16 (1.50) | 0.86 (6.98) | -5/1 | -1.80/0.57 | 0.1074 | -0.0176 |
55:| 19 | same_moist_bucket_n | 1. 再現あり（的中・回収率とも） | 1 | 3 | 3.47 (2.27) | 3.63 (1.63) | 0.71 | 2.31 | 1.79 (1.25) | 3.91 (2.44) | -2/0 | 1.37/-0.30 | -0.0002 | 0.0019 |
59:| 23 | est_moist | 3. 寄与ほぼゼロ | 0 | 0 | 0.00 (0.00) | 0.00 (0.00) | 0.00 | 0.00 | 0.00 (0.00) | 0.00 (0.00) | 0/0 | 0.00/0.00 | 0.0366 | -0.0159 |
63:| 27 | moist_x_body | 2. 片軸再現（的中のみ） | 4 | 3 | 6.60 (3.42) | 0.90 (2.01) | -1.20 | -15.06 | 1.29 (2.21) | -14.43 (10.94) | 7/1 | 1.93/-0.83 | -0.1429 | 0.0182 |
79:- est_moist・field・race_no・is_grade は同一レース内で全馬同値のため、寄与を除いてもレース内の順位が変わらず、Δは厳密に0。モデル係数が0という意味ではない。
==== extra
=== data
band_summary.csv
binary_splits.csv
cancelled_races.csv
per_race.csv
skipped_extension.csv
study.json
node_modules
package-lock.json
package.json