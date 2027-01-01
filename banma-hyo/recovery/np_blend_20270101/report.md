# NP_blend 入力6ファイルの復旧調査（2027年1月1日）

作成: ラムダ。/home/workdir は作っていない。既存ファイルの削除・上書き、保護モデル3ファイル、push、公開には触れていない。

## 結論
- 6ファイルとも、全文での復元も、いま作り直せる状態にもなっていない。**6件すべて「復元できず」**。
- そのため NP_blend の再学習と、1月2日の12レースでの元 box.csv との照合は**実施していない**（照合件数なし）。
- 作り直しモデルの既知の一致は、並行ベース再建の記録どおり 12レース中3レース（3R・5R・6R）。

## 6ファイルの特定
BRIEF.md と reports/recovered_files_20270101.md に挙がっている、もとは /home/workdir/banma-hyo/validations/ にあった6ファイル。

| # | ファイル | 記録上の大きさ | 行数・形（phase1_data_audit） | 作ったスクリプト | 状態 |
|---|---|---:|---|---|---|
| 1 | one_hit_vs_zero_hit_20261228/_baseline_race.csv | 2,250,056 バイト | 6,979行・12列 | dump_baseline.py（復元済み） | 復元できず |
| 2 | one_hit_vs_zero_hit_20261228/_baseline_horse_scores.csv | 4,994,604 バイト | 65,068行・9列 | dump_baseline.py（復元済み） | 復元できず |
| 3 | miss_deep_dive_20261228/_race_features.pkl | 3,820,426 バイト | 6,979行・78列 | build_dataset2.py（復元済み） | 復元できず |
| 4 | miss_deep_dive_20261228/_horses.pkl | 51,632,205 バイト | 65,068行・104列 | build_dataset.py（recovery/vfs に復元済み）→ build_dataset2.py で past_form を更新 | 復元できず |
| 5 | jockey_and_sled_affinity_20261228/_starts_features.pkl | 44,310,150 バイト | 65,063行・83列 | part1_features.py（recovery/vfs に復元済み） | 復元できず |
| 6 | zero_base_raw_features_20261228/_zb_horses.pkl | 118,987,438 バイト | 65,063行・234列 | build_features.py（recovery/vfs に復元済み） | 復元できず |

sha256 は、記録の中に6ファイル分が見つからなかった。大きさは記録の ls 出力から取った。

### NP_blend との関係
- NP_blend は NP_P2_base_bag（3着以内の分類）と NP_P2_rank_feat_bag（YetiRank）の、レース内順位パーセンタイルの等分平均（freeze_phase4.py）。
- 学習用の表は features.py → features_phase2.py → features_phase3.py で作る。features.py は _zb_horses.pkl・_race_features.pkl・_baseline_horse_scores.csv を読み、features_phase2.py は _starts_features.pkl を読む。
- 前向き（1月2日）の特徴量は rebuild_features.py が作り、_starts_features.pkl と _zb_horses.pkl（bw_today）を読む。
- _baseline_race.csv は評価（eval_harness.py の本番基準）に使う。

## 探した場所
- ファイル名での検索: /workspace、/cursor/stores、/home/box、/tmp。6ファイルとも見つからず。zip・tar の中も該当なし。
- 中身での検索: pickle・npz 490件を読み込み、列名を確認した。bw_today・abs_other_top3_sh・moist_prev_race_same_day を持つものは無し。horses_work.pkl（65,068行・85列、着順内訳の作業用）は _horses.pkl（104列）とは別物。
- CSV の見出し検索: 6ファイルと同じ見出しの CSV は無し。
- git: 69リポジトリの dangling blob 285件を確認。中身はフロントエンドの JS だけで、データは無し。ops-backup というブランチは、ローカルにも origin にも無かった。
- 会話記録: recovery/transcripts 以下、t211_transcript.txt、recovery/vfs、banma-v2-rebuild/_transcripts、_recover_work、patches/csvblocks。表示されていたのは先頭の数行〜数十行の断片だけで、全行は無かった。_baseline_horse_scores の CSV 形式の行は、重複を除いて6行だけ。断片をつなぎ合わせても全体にはならない。

## 作り直しの依存関係（なぜ今は作れないか）
- dump_baseline.py → engine.py。engine は feature29_importance_20261227/_wf_models.npz、retrain_prevweight_jockey_20261228/_wf_prev_jkhist.npz と _race_boxes_by_condition.csv、baseline_check の replay_horse_scores.csv と horse_rides_dataset.csv を読む。このうち元の場所にあるものは無い。y_rebuild/_wf_models.npz は作り直したもので、元と同じかは未確認。
- part1_features.py → horse_moisture_band_20261228/_starts.pkl、horse_rides_dataset.csv、_race_boxes_by_condition.csv。どれも見つからない。
- horse_rides_dataset.csv は jockey_weekly_analysis.py で作れる可能性がある。入力の clean_results などは /workspace にあるが、pred_20261228_draft/prod_snapshot が無い。記録上の sha256 は 4ec987a1…。
- build_dataset.py → comeback の _starts_comeback_features.pkl（見つからない）、baseline、race_level_h_prev_all3.csv（見つからない）。
- build_features.py（zb）→ _horses.pkl、_starts_features.pkl、_baseline_race.csv。

## モデルの状態
- 元の NP_P2_base_bag / NP_P2_rank_feat_bag の .cbm（各5シード）と preprocessor.pkl は戻っていない。
- experiments/frozen_candidate/ と frozen_candidate_acc_r2/ にある .cbm は、消失後に作り直したもので、元のモデルではない。

## まだ足りないもの
- 6ファイルそのもの。
- 上流の replay_horse_scores.csv、horse_rides_dataset.csv、_race_boxes_by_condition.csv、_wf_prev_jkhist.npz、_starts.pkl、_starts_comeback_features.pkl、race_level_h_prev_all3.csv、prod_snapshot。
- 元の NP_blend モデル一式。

## salvage候補
- 生成スクリプト（dump_baseline.py、build_dataset.py、build_dataset2.py、part1_features.py、zb の build_features.py、jockey_weekly_analysis.py、build_replay.py）はそろっている。上流の入力が戻れば、順番に作り直せる。
- horse_rides_dataset.csv は、prod_snapshot の代わりに 12月28日時点の repo の写しを使えるか確かめれば、作り直せる可能性がある。sha256 4ec987a1… と照合できる。
- 記録に残っている断片（先頭数行、describe の統計）は、作り直したものの照合に使える。
- 回収率改善のみの案: 今回は成績の比較をしていないので該当なし。
