# 基準 H_prev_all3 の毎朝生成：材料延長・再学習（一時停止の記録）

作業: 1月1日 20:42〜20:50（JST）。1月1日 20:49 のユーザー指示「≤3歳の材料延長・再学習は保留。新しい処理は始めず、中間結果を保存して終了」により停止。
本番・公開・ops/ は一切変更していない。既存ファイル・キャッシュは削除も上書きもしていない（出力はすべてこのフォルダの新規ファイル）。
停止時点で動いている処理はない（20:50 に確認）。保護モデル3ファイル（全コピー73行）は作業前後で sha256 一致（protected_before.sha256 / protected_after.sha256）。使用量は開始時 34.2%、終了時 35.5%。

## 1. H_prev_all3 の作り方（突き止めたデータの流れ）
≤3歳（Y層、modeled 3,795R）:
1. 公式月次ZIP（keiba.go.jp RaceDataDownload、帯広ば）→ obihiro_YYYY_MM.json → normalize.py → canonical_races.json（/workspace/banma_confidence_backtest_2023_2026、〜11月7日）
2. dump_features.mjs（/workspace/anauma/chaos_lambda、本番 learnCore.js をそのまま import）→ horse_rows.json（29特徴。est_moist は「同じ日の前のレースの公式水分」＝LAG、同日の馬の履歴は開催日の後に更新）
3. 01_build_dataset.py（/workspace/banma_age_models）→ horse_arrays.npz（X29＋追加7信号 Xex）、horse_index.csv（subtype・layer）。クラスは races_unified.json のレース名から parse_class
4. engine_rr.run_pool の B_cur（/workspace/banma_rain_review_20261206）: 開催日ごとの前向きリッジ。減衰 0.92/開催日、ridge 1、学習はY層の過去行のみ、ウォームアップ10開催日。雨モデル（学習行 OWN≥1.8、切替 LAG≥1.8）、高水分交互作用モデル（学習 [x, x·(OWN≥3.0)]、ゲート S2≥3.0）→ _wf_models.npz（feature29_importance_20261227）
5. 推論時だけ馬体重3列（body_weight・moist_x_body・body_x_sled）を前走の公式馬体重に置換（retrain_prevweight_jockey_20261228 の _wf_prev_jkhist.npz の design）。係数は当日馬体重で学習したまま
6. スコア = max(raw, 0.001) − 0.05·min(連勝数,3)（メムロボブサップ除く）− 低勝率騎手（中山直樹・松本秀克・村上章）0.05·レース内SD。上位3頭BOX、メムロボブサップは固定（continuous_moisture_feature_20261228/engine.py）
≥4歳平場: kit の凍結フレーム上で /workspace/banma_seasonal_v3_20261214/outputs/o_base.npz の O_H50 ＋ class_up 補正（o_boxes.pkl の PROD−base）、Plackett-Luce で3頭（age4_pl）。
重賞: kit base（graded5）。
11月8日〜12月21日: どの層も当時の本番の保存スコア（saved_box_scores_20261108_1221.json）。再計算の仕組みではない。

## 2. 進捗
### 特徴量の延長（≤3歳）: ほぼ完了
- 公式月次ZIP 2026年11月・12月を取得（official/、既存キャッシュとは別の場所）。Python の SSL が失敗したので curl で取得し、既存スクリプトの解析関数で展開。
- canonical_races_ext.json: 既存 8,486R ＋ 11月8日〜12月30日 264R（22開催日、全て eligible）。11月1日〜7日の48Rは新旧で完全一致。
- horse_rows_ext.json: 延長版 81,436行。既存 78,909行と **全行完全一致**（本番 learnCore.js で再生成）。
- horse_arrays_ext.npz / horse_index_ext.csv: X29・Xex・y・層など **既存と全列完全一致**。parse_class も10月〜11月7日の204Rで races_unified と一致。新規 2,527行（Y 177R、≥4歳平場 83R、重賞 4R）。
- moisture_sources_ext.npz: LAG・OWN は既存と一致。新規分の S1/S2 は本番の水分ログ（moisture_prediction_log.json の v2.stage1/stage2）から。朝の水分 MORN = S1、無ければ前開催日最終の公式（新規264Rで S1 あり156R、代替108R）。
- 朝の水分版の特徴量 horse_rows_ext_morn.json / horse_arrays_ext_morn.npz も作成（est_moist・交互作用・水分バケット・雨×昇級を朝の値で再計算）。

### 再学習: 途中
- wf_ext.py（前向き学習の逐語移植）を repro 版で1回実行（約30秒）。**kit 期間の raw が元の _wf_models.npz と一致したのは78.5%だけ**で、再現はまだできていない。
- 原因の見当: 元の OWN は2022年の行が空（62,883行のみ）なのに、延長版は全行に公式水分を入れたため、雨・高水分モデルの学習行が変わった。wf_ext.py に修正を入れた（元の OWN に揃える）が、**修正版は停止指示で中断し、未実行**。
- h_ext_repro_horse_scores.csv は修正前の出力なので、H としては使えない（記録として残す）。
- 11月7日以前の馬ごと一致率・日別/月別の≤3歳BOX一致・朝の水分版の2024〜2026年成績（362的中・96.59% と 349的中・86.76% との比較）は、まだ出ていない。

### 手を付けていないもの
- ≥4歳平場（O_H50 季節モデル＋class_up）と重賞（graded5）の延長
- 毎朝の実行スクリプト（ops/h_daily/run_h_daily.py）と1月2日の試しのBOX
- ≥4歳平場の減点案の影（shadow_records/shadow_age4flat_h2m_minus/）

## 3. 残りの作業量の見積もり（合計 約8〜12時間）
| 部品 | 内容 | 見積もり |
|---|---|---|
| 再学習の再現 | 修正版 wf_ext.py を回し、kit 期間の raw・馬ごとスコアの完全一致を確認（ずれが残れば原因調べ） | 0.5〜2時間 |
| 一致の記録 | 11月7日以前の馬ごと一致、11月8日以降の保存値・本番コードとの差、≤3歳BOX一致の日別・月別 | 0.5時間 |
| 朝の水分版 | morn で再学習し、2024〜2026年の層別成績を362・349と比較 | 1時間 |
| ≥4歳平場・重賞 | O_H50 季節モデルと graded5 を新しい日付まで延長（または本番コードで代用し、その旨を明記） | 3〜5時間（代用なら0.5時間） |
| 毎朝のスクリプト | 当日の出走表（月次ZIPに未来のレースは無いので、本番と同じ RaceList/出馬表ページから取得）、朝のS1、前日までの履歴で H とBOXを出す。1月2日分の試し出し | 2〜3時間 |
| 減点案の影 | 本番コードの≥4歳平場スコアに H2M＋減点を載せる版の作成、1月2日分の保存、夜の精算への足し方 | 1〜1.5時間 |

## salvage候補
- **特徴量の延長はそのまま使える**: 延長版の29特徴・追加7信号は、11月7日以前の全78,909行で既存と完全一致した。公式月次ZIP→canonical→本番 learnCore.js の経路で、新しい日付の特徴量を作れることは確かめられた。再開時はここから先（再学習）だけやればよい。
- **朝の水分版の特徴量も用意済み**: 学習から朝の水分に揃えた H（今までの「特徴量だけ置換」の349的中・86.76% とは別物）を、すぐ回せる。
- **再学習は1回30秒程度**で回るので、再現の原因調べは速く回せる。
- 11月8日以降の本番の水分ログには、朝のS1が無いレースが264Rのうち108Rある（missed_prestart）。毎朝の仕組みでは、S1が取れなかったときの代替（前開催日最終）を決めておく必要がある。
