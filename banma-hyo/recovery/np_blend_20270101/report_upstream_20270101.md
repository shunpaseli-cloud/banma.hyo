# NP_blend入力6ファイルの復旧：上流依存の再生（1月1日 23:50 JST 時点）

既存の report.md は上書きしていない。本ファイルは上流再生の追記。

## 今回再生成して照合できたもの

| ファイル | 出力先 | 照合 |
|---|---|---|
| horse_rides_dataset.csv | regen/rides_dec28_patched/horse_rides_dataset.csv | 26,513,141 bytes、sha256 4ec987a1aa5b8b439ae398b1db8ee49baec2e9d39c415f86ad12fbea79976df4。記録と完全一致。65,063行、6,979レース |
| saved_box_scores_20261108_1221.json | regen/saved_box/saved_box_scores_20261108_1221.le20261221.json | 469,078 bytes、sha256 52b076ff02f60a1f81192b617fd78f98f9bc0fd4d9a559523121dc4114ae3e70。記録と完全一致。252レース |
| replay_horse_scores.csv | regen/replay/replay_horse_scores.csv | 9,762,435 bytes、sha256 e16d30fee468d3ed1eb9e7687d430bfe42a4690f1f68d411213f0ba3096f29b4。記録と完全一致。65,068行、6,979レース（kit 6,751、保存予測 228）、2023-01-02〜2026-12-21 |

## 依存の木（確認できた範囲）

- 公式結果・出馬表の保存物、水分ログ、prediction_snapshot、posthoc、verified_results
  - → jockey_weekly_analysis.py（patch.py・patch2.py 適用後）→ horse_rides_dataset.csv 【再生成・一致】
- 12月28日公開リポジトリの frontend（prediction_snapshot、posthoc 3件、racecards、past、cardScoreAge4.js）
  - → 会話記録から復元した JS → saved_box_scores_20261108_1221.json 【再生成・一致。ただし下記の日付切り出しあり】
- kit（features.csv.gz、lib_frame）、o_base.npz、o_boxes.pkl、horse_rides_dataset.csv、saved_box_scores、verified_results
  - → build_replay.py → replay_horse_scores.csv 【再生成・一致】
- replay_horse_scores.csv と horse_rides_dataset.csv は dump_baseline.py（_baseline_race.csv、_baseline_horse_scores.csv）と part1_features.py（_starts_features.pkl）の入力。
- まだ生成していない上流：_race_boxes_by_condition.csv、_wf_prev_jkhist.npz、_starts.pkl、_starts_comeback_features.pkl、_wf_models.npz の原本。ディスク上の検索では、_wf_models.npz は h_pipeline_extend_20270101 の再構築版（y_rebuild）だけで、原本との一致は未確認。他の4つは見つからなかった。
- 6ファイル本体（_baseline_race.csv、_baseline_horse_scores.csv、_race_features.pkl、_horses.pkl、_starts_features.pkl、_zb_horses.pkl）は未復旧。

## 逸脱・注意

- horse_rides_dataset.csv：pandas 3.1.2 で落ちる未使用の仮置き行（499行目、結果に * 0 を掛けるだけ）をコメントアウトした。出力パスと SNAP のパスは /workspace 側に書き換えた。SNAP は /workspace/banma_results_20261228_publish/repo/frontend。
- saved_box_scores：生成スクリプトは会話記録から復元した。そのまま実行すると 264レース・477,238 bytes になり、12月28日の12レースが余分に入る。日付が2026年12月21日以前の252レースだけを残すと、記録の sha256 に完全一致した。元の prod_snapshot には12月28日分が無かったと考えられるが、切り出しは後処理なので、生成時点の入力差の推定にとどまる。
- saved_box_scores の FE は、元の node_modules が /home/workdir を指していて使えないため、12月28日 frontend の複製（regen/saved_box/fe_dec28）に recover-main の vite 5.4.21 を組み合わせた。vite のキャッシュ先も regen 側に変えた。
- 最初の実行で、12月28日 frontend に vite の一時ファイルが残った可能性がある。削除はしていない。
- replay：入力パスを再生成物と12月28日の verified_results に書き換えただけ。計算は変えていない。
- 公開データの再取得はしていない。ここまでの再生には不要だった。

## 残る障害

- _race_boxes_by_condition.csv、_wf_prev_jkhist.npz、_starts.pkl、_starts_comeback_features.pkl の生成元スクリプトと入力の確認、および再生成は未着手（作業の区切りで停止）。
- _wf_models.npz 原本の所在、または再構築版との一致確認が未了。
- 6ファイルの再生成と、1月2日の NP_blend 再実行・照合は未実施。
- 使用量はこの区切りでは確認していない。

## salvage候補

- 完全一致で再生できた horse_rides_dataset.csv、saved_box_scores_20261108_1221.json、replay_horse_scores.csv は、baseline CSV と _starts_features.pkl の再生の土台として使える。
- 12月28日公開リポジトリの frontend は、失われた prod_snapshot の代わりとして、少なくともこの3ファイルについては同じ結果を出した。
