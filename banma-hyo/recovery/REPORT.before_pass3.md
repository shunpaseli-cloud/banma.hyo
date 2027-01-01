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

## salvage候補

- **consensus_rain_apply.py の欠けた部分**: 欠けているのは126行から末尾部分の手前まで。main() の前半（dryrun の出力先チェックの直後から、consensus_rain_boxes.csv を書くところまで）にあたる。前後の断片と consensus_rain_prod.json、run_shadow_settle.sh の呼び出し方から、処理の流れは追える。ただし逐語の復元ではないので、戻すなら「再構成」と明記する必要がある。
- **retrain_and_rank.py の後半**: 先頭の説明に「capture_walkforward_models.py（engine_rr.run_pool の B_cur 経路の逐語コピー）と同じループ」とある。capture_walkforward_models.py は全文戻っている。また wf_ext.py（全文あり）は「capture_walkforward_models.py / retrain_and_rank.py の walkforward と同じ（逐語移植）」と書いている。この2つを土台にすれば、後半の walkforward 部分はかなり近い形で組み直せる。ただし条件1〜5の比較、並べ替え、出力部分がそのまま残っている保証はない。
- **settle.py の断片**: t211 の sed -n 40,110p と 55,85p の表示、grep -n の行を切り出せば、部分復元として MANIFEST に足せる。
- **grokbot の補助実行4本**: 変数（V、O など）を記録の中で追えば、grokbot_work で失敗した writeFile を解決できる見込み。h2_penalty の shadow_rule.py、preregistration.md、check_zscale.py は grokbot_work/extracted/ に既に切り出されている。
- **run.log の表**: terminal_logs/232560.txt に retrain のランキング表の末尾がある。feature29_retrained_ranking.csv の一部を output-only として残せる。
