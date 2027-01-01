# RECOVERY_lambda2.md — ラムダ2の出力の復旧記録

作成：2027年1月1日（JST）、ラムダ2。/home/workdir は使っていません。/workspace の既存ファイルは削除・上書きしていません（新しいフォルダと新しいファイル名だけを使いました）。

## 前提（正直に）
- 元のコードは、会話記録に残っていません。
  - lambda2.jsonl に残っていたのは、メインの会話（依頼文、ラムダへの結果報告、ユーザーへの報告）と、サブエージェントの記録の断片（約4KBずつ）だけです。
  - v3〜v4f の作成スクリプト（stageD_evaluate_v4e.py、s9_longhist.py など）も、その土台の baseline_backfill_2019_2022_lambda2/ も消えていて、本文は記録にありません。
  - ReadTranscript でサブエージェントの記録を読もうとしましたが、「その id は読めない」という結果でした。
- そのため、次の2つに分けて戻しました。
  - 公式データから決まる出力：作り直して、記録の数値と照合しました。
  - レポートと事前登録：記録に残る文面を写しました（再計算ではありません）。

## 1. 作り直して照合したもの

| ファイル | 照合した項目 | 作り直した値 | 記録の値 | 判定 |
|---|---|---|---|---|
| data_dig_lambda2/outputs/a_history_2019_2022_v2.csv | 行数（2019年1月1日〜2022年12月30日） | 63,779 | 63,779 | 一致 |
| 同上 | 同名の別馬 | 0 | 0 | 一致 |
| data_dig_lambda2/outputs/c_trainer_owner_change_2019_2026_v2.csv | 基準期間の転厩／馬主変更 | 252／250 | 252／250 | 一致 |
| data_dig_lambda2/outputs/b_runner_prerace_attrs_2019_2026_v2.csv | 基準期間のレース数 | 6,979（着順のあるレース） | 6,979 | 一致 |
| 同上 | pre_career の欠け | 0 | 0 | 一致 |
| 同上 | 基準期間の頭数 | 65,598（6,979R内の全登録）／64,614（出走） | 65,063 | **不一致**（下記） |
| 同上 | pre_career が発走前の値か（次走で前回の着順の位置だけ+1） | 124,047／124,669（99.50%） | 「確かめた」（件数の記録なし） | 件数は照合不可 |
| moisture_backfill…/moisture_backfill_prerace_2019_2026_recovery.csv | 直前レースの公式水分の誤差（2019〜2022年） | 0.0499 | 0.050 | 一致 |
| 同上 | 前の開催日の最終レースの誤差（2019〜2022年） | 0.3931 | 0.393 | 一致 |
| moisture_backfill…/est_moist_check_recovery.txt | 既存 ≤3歳モデルの水分＝直前レースの公式水分 | 3,829／3,832（99.92%） | 3,832R中99.92% | 一致 |
| data_dig_lambda2/outputs/w1_race_weather_prerace_jma10min_v3.csv | 基準期間のカバー率 | 7,020R中100%（585開催日すべて取得） | ほぼ100% | 一致（「気温は既存の値と完全に一致」の照合は、照合元が不明なため未実施） |

- **65,063頭の不一致**：どの数え方でも65,063になりませんでした。6,979R内の全登録は65,598、実際の出走は64,614です。元の数え方の定義は記録に無く、原因は特定できていません。値を埋めることはしていません。
- 列名は、記録に残る接頭辞（レース後の列は post_、発走前の累積は pre_career_*、騎手は pre_jockey_record_*）に合わせました。そのほかの列名は元のファイルと同じとは限りません（元の列一覧は記録にありません）。
- 出典：keiba.go.jp の公式月次ZIP（帯広ば）です。
  - 2019〜2021年は、今回取り直しました（1月1日22:16〜22:40 JST、3秒以上の間隔。取得時刻と zip の sha256 は data_dig_lambda2/official/obihiro_*.json に記録）。
  - 2022〜2026年は、/workspace に残っていた取得済みのもの（banma_confidence_backtest_2023_2026、banma_relative_weight_2024_2025、age4flat_lambda2/official）を読むだけで使いました。一覧は outputs/_sources_manifest_recovery.json にあります。
  - 気象庁の10分値は、今回取り直しました（帯広 prec_no=20・block_no=47417。取得時刻は raw_jma10min/_fetch_log.jsonl）。
- 作成スクリプト（今回の新規）：data_dig_lambda2/build_outputs_recovery.py、build_w1_recovery.py、fetch_jma10min_recovery.py、official/fetch_2019_2022.py、moisture_backfill…/build_moisture_backfill_recovery.py

## 2. 記録から写したもの（再計算ではない）
どのファイルも、冒頭に「復元版（記録からの写し）」と書いてあります。中身は、記録に残った依頼文と結果報告の全文です。元のレポートの全表は記録に無いため、含まれていません。
- moisture_backfill_2019_2022_lambda2/：report.md、report_v4b.md、report_v4c.md、report_v4d_diag.md、report_v4e_diag.md、report_v4f_diag.md、report_longhist_age4_diag.md、report_elo_mix_histlen.md、report_elo_tune.md、report_v3_baseline_backfill_FROM_RECORD.md、frozen_rule_v4_FROM_RECORD.json、frozen_rule_elo_FROM_RECORD.json
- recency_weighted_20270101/：report.md、report_ydecay.md、report_ydecay2.md、report_o_half.md、report_season_near.md、report_boot_o3o4.md、report_mde.md
- 同じフォルダの事前登録：preregistered.json、preregistered_ydecay.json、preregistered_ydecay2.json、preregistered_o_half.json、preregistered_season_near.json、preregistered_boot_o3o4.json、preregistered_mde.json
  - 元の記録値（保存時刻）
    - ydecay：1月1日18:49
    - ydecay2：1月1日18:58
    - o_half：19:10
    - season_near：19:19
    - preregistered・boot_o3o4・mde：記録なし
  - sha256 は、どれも記録に値が残っていません（「記録なし」と明記しました）。
  - JSON の本文（方式のパラメータ）は、記録に書かれた定義と結果の文面を写したものです。原本の JSON とは同じではありません。
- data_dig_lambda2/：README_v2.md、README_v4.md（同じく写し）

記録に残る主な数値（照合の相手。写しに含まれています）
- v4e：2019〜2022年 448的中・79.82%・0頭絡み578、2024〜2026年 357的中・97.29%、2021〜2023年 333的中・84.88%
- BOX一致率：全体91.7%、≤3歳90.6%、≥4歳平場94.0%、重賞70.8%

## 3. 復元できなかったもの
- horse_scores_2019_2026_v4.csv／v4b／v4c／v4d／v4e／v4f.csv：**未復元**
  - 作成コード（v3 の作り方、stageB/stageD スクリプト、特徴量の細かい定義）が記録に無く、元のコードで作り直すことができません。
  - 記録に残るのは、変更点の要約だけです（学習側は当日体重・予測側は前走体重、騎手出走数と履歴は2022年1月2日起点、≤3歳の水分は直前レース、重馬場の切り替えは2024年1月20日からの前日予測ログ、など）。
  - 要約から新しく組み直すと、それは新しい実装になります。今回の指示（記録にない新しい検証はしない）の範囲外と判断し、行っていません。
  - したがって、448的中・79.82%、357的中・97.29%、333的中・84.88%、一致率91.7%などの照合は**未実施**です。
- frozen_rule_v4.json・frozen_rule_elo.json の原本：未復元。記録からの要約版だけです（_FROM_RECORD）。
- recency_weighted の results/race_level、o_half_*、season_near_*、boot_o3o4_*、mde_*：未復元。どれも v4e のスコアを土台にしているため、v4e が無いと作り直せません。レポートの写しだけです。
- data_dig_lambda2 の d_status_history_v4、e_incident_notes_v4、f_breeder_owner_prior_v4、g_jockey_profile_v4／g_jockey_runner_all_v4：未復元。元の定義と出典ページが記録に無いためです。
- 水分の v2 式による前日予測相当（誤差0.414）と、1R補正版（0.110）：未復元。帯広の日別観測を v2 式に入れるときの置き換え規則の細部が、記録に無いためです。
- 2022年の走破タイムが既存と100%一致、という照合：照合元（既存の走破タイム）が /workspace に見当たらず、未実施です。

## 4. 規範
- 保護モデル3ファイルの sha256（開始時22:12と終了時に確認）：e657cd39…（learned_model.json）、5194e13b…（y_signals_p9）、470165d1…（rain）。終了時（23:19）も3ファイルとも一致しました。
- 使用量：開始時42.5%、途中45%、終了時50.6%。
- 低勝率騎手の判定：3文字の略称（中山直・松本秀）は含まれていました（事実の記録のみ）。

## salvage候補
- 今回作り直した公式データ（2019〜2026年の出走・払戻・発走前の水分・気象の10分値）があれば、v4e を組み直す場合の材料はそろっています。ただし、元のコードが無いので、組み直すと新しい実装になります。進めるかどうかはユーザーの判断です。
- 65,063頭の数え方は、ラムダ側の記録（dug_data_effect_20270101 などの集計）に残っていれば照合できます。
