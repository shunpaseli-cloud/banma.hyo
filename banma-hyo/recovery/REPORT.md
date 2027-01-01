# ばん馬表 消失データ復旧レポート（T-220）

作成: 2027年1月1日 22:3x JST（ラムダ）。対象は 1月1日 21:30ごろに消えた /home/workdir/banma-hyo/ 以下。復旧先は /workspace/banma-hyo/ で、元と同じ相対パスに置いた。既にあるファイルは上書きせず、別名（`.recovered` / `.recovered_from_output`）にした。

## 件数

MANIFEST.csv は 65 行。

| 状態 | 件数 |
|---|---|
| full（全文） | 62 |
| partial（一部） | 3 |
| output-only（出力からの再構成のみ） | 0（表示出力から戻した全文は full に数えた。printed 14 件） |

取得元の内訳: writeFile 41、表示出力（cat/sed）14、heredoc 6、/workspace に残っていた作業コピー 4。
MANIFEST に載せた復元先は 65 件すべて実在することを確認した。

## 記録の書き出し

`recovery/transcripts/` に保存し、`/cursor/stores/store-b45e78d5-a54d-400b-8865-3b506946b545/banma-backup/transcripts/` に複製した。複製は 469 ファイルで、元と全件一致（不一致 0）。

- subagent_b31151c6_t211_transcript.txt（1月1日夜の補助実行。消失ファイルを読み書きしていた記録で、復旧の主な出どころ）
- lambda2.jsonl、lambda2_transcript_from60.txt、lambda2_subagents/（tx_datadig, tx_moist, tx_recency, transcript_from60）
- heiko_rebuild.jsonl（並行ベース再建）
- anauma/、other_sessions/
- grokbot/（Grok Bot の補助実行4本と親会話。22:22 に Grok Bot 側が追加）
- v2_rebuild/（/workspace/banma-v2-rebuild/_transcripts の15本の複製）
- agent_tools_outputs/（92）、terminal_logs/（339）

読めなかった記録: ラムダのメイン会話そのものと、12月28日のラムダの補助実行。ここから読むと自分の実行が返るか、IDが拒否される。

## 重点ファイル

| 元のファイル | 結果 | 置き場所・備考 |
|---|---|---|
| behavior_norms.md | 全文 | behavior_norms.recovered.md（22:09 以降に作り直された behavior_norms.md は上書きしていない） |
| ops/comments/COMMENT_BRIEF.md | 全文（作業コピー） | /workspace/comment_brief/COMMENT_BRIEF.md から複製。ops の最終版と同一かは未確認 |
| ops/comments/build_material_pack.py、packs/20270102/material_pack.md・json | 全文（作業コピー） | 同上。pack は試作 pack_test3 で、表示された部分とは一致 |
| ops/run_prod_prediction_save.sh | 全文（表示時点） | ops/run_prod_prediction_save.recovered_from_output.sh。53行で `exit $RC` で終わる。作り直された run_prod_prediction_save.sh は残した。後から入った h_static の組み込みより前の版の可能性がある。graded/consensus 追加前の古い版は recovery/versions/ |
| ops/run_shadow_settle.sh | 全文 | consensus_rain_settle と three_way_settle の呼び出しを含む |
| ops/run_moisture_night.sh | 見つからず | 名前と大きさ（2262 bytes）がファイル一覧に出るだけ。中身は読める記録に無い |
| ops/prod/consensus_rain_prod.json | 全文 | 正しい JSON |
| ops/prod/consensus_rain_apply.py | 一部 | 全体は177行。1〜16行と末尾の約25行、それに20〜125行の断片（.lines20-125_fragment）。126行から末尾部分の始まりまでが欠けていて、py_compile は通らない |
| ops/prod/graded_p4_apply.py（重賞差し替え＋メムロボブサップ固定） | 見つからず | 呼び出し箇所だけ |
| ops/prod/settle.py | 見つからず（断片のみ） | 40〜110行と55〜85行の sed 表示、grep の行番号付きの行が t211 にある。まだ切り出していない |
| ops/prod/three_way_settle.py、consensus_rain_settle.py、prod_predict.py | 見つからず | 先頭30行などの一部表示のみ |
| validations/h_pipeline_extend_20270101/h_static_y.py と同フォルダの延長スクリプト・レポート | 全文 | writeFile の記録から |
| validations/feature29_importance_20261227/baseline_check.py | 全文 | 87行。ラムダ2 が作り直した y_rebuild の写しとバイト単位で一致 |
| validations/feature29_importance_20261227/capture_walkforward_models.py | 全文 | 79行。同じく一致 |
| validations/continuous_moisture_feature_20261228/engine.py | 全文 | 179行 |
| validations/retrain_prevweight_jockey_20261228/retrain_and_rank.py | 一部 | 先頭約170行だけ（sed -n 1,200p \| head -170）。続きは読める記録に無い。書いた12月28日の補助実行とメイン会話 position 2757 はここから読めない |
| retrain_prevweight_jockey_20261228 の comparison_before_after.csv、feature29_retrained_ranking.csv | 見つからず | run.log の末尾（terminal_logs/232560.txt）にランキング表の一部が出ているだけ |
| ops/h_daily/run_h_daily.py、build_official_daily.py、run_h_static_morning.py、ops/prod/h_static_apply.py ほか h_static 関連 | 全文 | |
| ops/PUBLISH_PREDICTIONS.md、ops/ROUTINE_PROMPTS.md | 全文 | 追記分は publish_doc_addendum.md / addendum2.md として別に戻した |

## 戻せなかったもの

- 上の表の「見つからず」の本番スクリプト。
- validations の計算結果（CSV/JSON/npz/pkl）と shadow_records のデータ。記録には結果の表が一部出ているが、ファイルとしては戻していない。
- バイナリのモデル（_wf_models.npz、_wf_prev_jkhist.npz）。
- referenced_paths_inventory.csv に、記録に出てくるパス174件のうち158件が未復旧として残っている。

## まだ手を付けていない材料

22:22 に grokbot/ に補助実行の記録4本（finish_position e6e20e1c、graded_fix 54fb9e23、h2_penalty 66203750、racecard 2b6cfa56）が追加された。Grok Bot 側の grokbot_work/ が抽出を進めている途中で、writeFile の一部は変数参照（`V is not defined` など）で失敗している。この4本はこちらの MANIFEST にはまだ反映していない。racecard の記録には、ops/prod のファイル一覧（consensus_rain_apply.py、graded_p4_apply.py、settle.py など）が出るが、中身かどうかは確かめていない。

## 守ったこと

/home/workdir は作っていない（存在しないことを確認）。保護モデル3つの sha256 は先頭が e657cd39 / 5194e13b / 470165d1 で、変わっていない。push・公開・削除はしていない。ラムダ2 自身の出力（moisture_backfill、recency_weighted、data_dig）は対象から外した。

## 3回目の続き（1月1日 23:0x 日本時間、ラムダ自身のファイル優先）

MANIFEST は 65 行から 76 行になった（全文 71、部分 5）。今回置いたもの:

| 復元先 | 状態 | メモ |
|---|---|---|
| ops/run_moisture_night.sh | full | sub_b7b15eb2 line 84。bash -n 通過 |
| ops/prod/consensus_rain_settle.py | full | 初回書き込み（修正前、9314 バイト） |
| ops/prod/consensus_rain_settle.py.recovered_final | full | line 67 の sed 反映後。記録の ls 9358 バイトと一致 |
| ops/prod/consensus_rain_apply.py.recovered_full | full | 全文。前回の部分版を補完 |
| ops/prod/consensus_rain_apply.py.recovered_final | full | line 71 の sed 反映後。記録の ls 13701 バイトと一致 |
| validations/retrain_prevweight_jockey_20261228/retrain_and_rank.py.recovered_full | full | 全文。前回の部分版を補完 |
| ops/prod/prod_predict.py | full | 最終書き込み（sub_b7b15eb2 line 157） |
| ops/comments/COMMENT_BRIEF.md.recovered | full | 19:32 の追記込み 11433 バイト |
| behavior_norms.md.recovered_verbatim | full | 原文表記 |
| ops/prod/three_way_settle.py | partial | 初回書き込み。20:48 の追記（sub_0f9799c4 line 111/113）は未反映 |
| ops/prod/graded_p4_apply.py.recovered_pre_guard | partial | ガード追加前。line 62・94 の修正を反映し、b3394a42 の read と一致 |

未了: graded_p4_apply.py の最終版（295 行・19240 バイト、固定ガード入り。ガードを書いた実行の記録は保存済みの記録に見当たらず、断片表示のみ）、settle.py・run_prod_prediction_save.sh・run_shadow_settle.sh の修正の再生、three_way_settle.py の追記、検証 report.md と結果表、shadow_records。再建ボットの 6 ファイルは後回し。

保護モデル sha256 は変わっていない（learned_model e657cd39…、y_signals_p9 5194e13b…、rain 470165d1…）。/home/workdir は作っていない。

## 4回目・5回目の続き（1月1日 23:1x〜23:2x 日本時間）

MANIFEST は 200 行（見出し込み）。status の内訳は full 172、partial 27。ただし build_report.py は元の行が full のまま残り、訂正行で partial としているので、実質の full は 171。

### settle.py と2つのラッパー
編集の記録を順に再生し、`.recovered_final` として置いた。既存ファイルは上書きしていない。

| 復元先 | 原文バイト | 状態 | 今の /workspace 版との比較 |
|---|---|---|---|
| ops/prod/settle.py.recovered_final | 12982 | full | 今の版（14427、復旧版 再実装）とは別物 |
| ops/run_prod_prediction_save.sh.recovered_final | 5782 | full | 今の版（10706、復旧版 再実装）とは別物 |
| ops/run_shadow_settle.sh.recovered_final | 2913 | full | 今の版（2418）には 21:40 に足した build_official_daily の3行が無い |

- 反映した最後の編集は 22:10 の b31151c6 line 417（settle.py の BANMA_H_STATIC_PUBLISHED_DIR）。
- 43a49258 line 52 の並べ替え（重賞差し替えを追加の影より前へ）も反映した。順番は 重賞差し替え → 雨帯合議 → 静的H → 追加の影。
- 途中の状態は記録と一致した。16:07 のバックアップ時点では両ラッパーの sha256 が一致し、19:41 時点では3ファイルとも記録のサイズと一致した。最終版のサイズ・sha256 は記録に見当たらず、照合できていない。
- 3ファイルとも構文チェックを通った。

### 検証レポート
- 1月1日の検証レポート・事前登録・手順書など約50件を、記録の writeFile を再生した vfs から置いた。
- 12月の検証レポートは、writeFile が残っているものを full で置いた。moist_x_body_ablation_20261228/report.md は表の値が undefined のままなので partial。
- writeFile が残っていない12月のレポートは、Read の表示から `.recovered_from_output` として置いた。
  - selpick_r_series_20261220/report.md は 1〜71 行がそろい full。
  - extra_3checks、k_top3mass_forward、ltr_roi_redesign、moisture_planB、o_normal_ev_box、zero_base_raw_features は、表示のない行を［復旧メモ］で示した partial。
  - continuous_moisture_feature、extended_training、feature29_importance、prev_finish_exclude_filter、moisture_planC は冒頭か断片だけの partial。
- forward_check_b1_h2h_20270101/build_report.py は、書き込みが型エラーで実行されなかった回の途中までの内容（285 バイト）。MANIFEST に partial の訂正行を足した。ファイルは残している。

### 結果表
結果の CSV/JSON は、記録に writeFile として残っているものがほとんどない。terminal_logs に残っていた実行出力を `*.recovered_from_output.txt` として7件置いた（feature29_weight_opt、comeback_horse_factors、zero_base_raw_features、retrain_prevweight_jockey、payout_weighted の components、history2019 の peek1、leak_check の prod_vs_hmorning）。どれも表示部分だけで、元の結果ファイルそのものではない。

### shadow_records
- 記録の writeFile から再生できた9件を置いた。内訳は three_way の試験用スクリプト、prod_preview_20270102 の editorial_comments、.readme_tmp_backfill.md など。
- 表示から、prod_backfill の 12月28日 prod/races.csv（12レース、full）、_dryrun/live_test の 1月2日 races.csv（12レース、full）、prod_backfill の 12月28日 horses.csv（先頭12行、partial）を `.recovered_from_output` として置いた。
- ほかの shadow_records のデータ（本番保存、精算台帳、影の記録）は、表示が断片的か、スクリプトの出力に混ざっていて、まだ切り出していない。

### 残っているもの
- shadow_records の表示の切り出し。
- 結果表の追加の切り出し。
- 12月レポートのうち断片だけのもの。
- 再建ボットの6ファイル（後回し）。

保護モデル3つの sha256 は変わっていない（e657cd39 / 5194e13b / 470165d1）。/home/workdir は作っていない。削除・上書きはしていない。

## 仕上げの回（1月1日 23:3x 日本時間）

MANIFEST は 235 行（見出しを除く）。元のパスは 220 件で、同じパスの最後の行で数えると full 192、partial 28。MANIFEST に載せた復元先はすべて実在する。

| 区分 | full | partial |
|---|---:|---:|
| 直下（behavior_norms.md） | 1 | 0 |
| ops（comments を除く） | 28 | 2 |
| ops/comments | 4 | 0 |
| shadow_records | 29 | 5 |
| validations | 130 | 21 |
| 合計 | 192 | 28 |

### この回で置いたもの
- `validations/consensus_box_20270101/report.md.recovered_from_chat.md`：最初の版。report.md の Read 表示が途中で省略されており、年別の表まで。partial。
- `validations/consensus_box_20270101/report.md.recovered_from_chat.v2.md`：40e1d9e9 line 260 の `sed -n 1,110p report.md` は省略がなく、110行で salvage候補の4項目まで続いていた。README と summary_overall_layers.csv の表示、報告メッセージも付けた。full としたが、110行目より後があったかは記録に行数がなく確かめられない。結論は本命なし。salvage候補の筆頭は雨帯（発走前水分1.8〜2.9）だけの R1 で、1,992R・167的中・126.92%（基準 151的中・108.23%）。
- `validations/opp_strength_retrain_20261228/report.md.recovered_from_chat.md` と `.v2.md`：再構成。v2 は head -60 の表示（a55cb721 line 25、選定結果の表の途中まで）に、サブエージェントの最終報告（896d19a4 line 164）と報告メッセージ（main_session_full line 9049）を足した。元の report.md は 152,044 バイトで、全文は残っていない。partial。結論は不採用、現行 H_prev_all3 を維持。

### 会話の添付フォルダ
添付の txt のうち、保存済みの記録と中身が一致しないものは 289 件。そのうち対象の shadow_records や検証レポートの本文を含むものは見つからなかった。大きい txt はメイン会話の複製（01MB8PX6PYVV67SY23KVZ75W7P.txt は main_session_full.txt と同一）。1月1日の md は1月2日の出走表で、消失ファイルではない。zip 82件の一覧にも対象ファイルはなかった。

### 戻せなかったもの（理由）
- opp_strength_retrain_20261228/report.md の61行目以降：表示は先頭60行だけで、以降は記録にない。最終報告で内容は追えるが、原文ではない。
- y_heavyint_forward_20261220、roi_filter_selpick_20261220、miss_deep_dive_20261228 の report.md：表示が途中で省略されているか、先頭だけ。miss_deep_dive は部品の _tbl_*.md が残っていない。
- shadow_records の horse_scores.csv（先頭4行だけ）、12月29日 prod/races.csv、12月30日 prod/races.csv のヘッダーと R01、ledger.csv の12月30日以降、graded_p4_boxes_publish.csv（先頭5行）、baseline_agreement_by_race.csv（ヘッダーだけ）、h_static_boxes.csv（元の列ではなく派生列の表示）：表示された範囲しか記録にない。
- ops/prod/consensus_rain_apply.py の欠けた範囲、graded_p4_apply.py のガード本体（推定で補った再構成）。
- 再建ボットの元データ6ファイル：後回しのまま。

保護モデル3つの sha256 は、/workspace/banma-hyo/app/frontend/src/data/ と /workspace/banma-hyo-recover-main/frontend/src/data/ の6ファイルとも変わっていない（e657cd39…、5194e13b…、470165d1…）。/home/workdir は存在しない。削除・上書き・公開はしていない。

## salvage候補

- **consensus_rain_apply.py の欠けた部分**: 欠けているのは126行から末尾部分の手前まで。main() の前半（dryrun の出力先チェックの直後から、consensus_rain_boxes.csv を書くところまで）にあたる。前後の断片と consensus_rain_prod.json、run_shadow_settle.sh の呼び出し方から、処理の流れは追える。ただし逐語の復元ではないので、戻すなら「再構成」と明記する必要がある。
- **retrain_and_rank.py の後半**: 先頭の説明に「capture_walkforward_models.py（engine_rr.run_pool の B_cur 経路の逐語コピー）と同じループ」とある。capture_walkforward_models.py は全文戻っている。また wf_ext.py（全文あり）は「capture_walkforward_models.py / retrain_and_rank.py の walkforward と同じ（逐語移植）」と書いている。この2つを土台にすれば、後半の walkforward 部分はかなり近い形で組み直せる。ただし条件1〜5の比較、並べ替え、出力部分がそのまま残っている保証はない。
- **settle.py の断片**: t211 の sed -n 40,110p と 55,85p の表示、grep -n の行を切り出せば、部分復元として MANIFEST に足せる。
- **grokbot の補助実行4本**: 変数（V、O など）を記録の中で追えば、grokbot_work で失敗した writeFile を解決できる見込み。h2_penalty の shadow_rule.py、preregistration.md、check_zscale.py は grokbot_work/extracted/ に既に切り出されている。
- **run.log の表**: terminal_logs/232560.txt に retrain のランキング表の末尾がある。feature29_retrained_ranking.csv の一部を output-only として残せる。
- **shadow_records の表示**: 記録には consensus_rain_boxes.csv、h_static_boxes.csv、graded_p4_boxes.csv、settle/ledger.csv、prod_preview の races.csv・horses.csv などの表示が複数回ある。スクリプトの出力と切り分けられれば、`.recovered_from_output` として足せる。
- **prod_backfill の README**: shadow_records/.readme_tmp_backfill.md は同じ README の書き込み途中の版とみられる。26de54b2 line 33 の read 表示と突き合わせれば、最終版に近いか確かめられる。
- **12月レポートの欠け**: 表示のない行は、別の read 表示（offset 違い）が残っていれば埋められる可能性がある。
- **合議BOXの雨帯 R1**：consensus_box の salvage候補1。雨帯だけ R1 にすると 167的中・126.92% で、基準の 151的中・108.23% を的中・回収率とも上回り、3年とも両方で基準以上。ただし結果を見たあとの切り分け。乾帯と重帯では悪化する。
- **opp_strength の係数**：学習係数はすべて負で符号は安定しているが、現行には届いていない。部分採用の材料としては弱い。
