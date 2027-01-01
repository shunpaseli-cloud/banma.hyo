# Grok Bot 消失ファイル復旧マニフェスト（1月1日 22:2x JST）

## 結論
- **/home/workdir/banma-hyo/ 以下に Grok Bot とその補助実行が書いたファイルのうち、記録から中身を丸ごと戻せたものは 0 件。**
- 理由: この実行から読める記録は、この復旧作業自身の記録だけ。親（Grok Bot メイン会話）のID `ee019402-1f47-49d8-8cde-e619e9b4db3a` を指定しても、この実行自身が返る。補助実行4件（e6e20e1c / 54fb9e23 / 66203750 / 2b6cfa56）は「読めないID」として拒否される。SearchTranscripts は「This session has no record of what was said to read.」で失敗する。
- ディスク上にある親メイン会話の書き出し2本（`recovery/transcripts/other_sessions/27035834-….txt`、`c00542dc-….txt`）は、発言だけの版（ユーザー発言・SendToUser・タスク記録のみ）で、ツール呼び出しの入力も結果も含まない。しかも 1月1日 11:29 ごろ（位置406）で終わっていて、H2・影スクリプト・shadow_settle・出走表の作業は入っていない。ファイルの中身は書かれていない。
- ラムダの会話記録（読める）には、Grok Bot がラムダに送った結果報告がある（位置 10502, 10645, 10730, 10734, 11680, 11859）。ただし要約の数字だけで、ファイル全文はない。

## 書き出した記録
置き場所: `/workspace/banma-hyo/recovery/transcripts/grokbot/`

| ファイル | 中身 |
|---|---|
| executor_GB9_this_run.jsonl | この復旧実行自身の全記録（親会話ではない） |
| parent_main_session_messages_only_27035834-a635-4a41-91cd-b8d16087f318.txt | 親メイン会話の発言のみの書き出し（他の復旧作業が置いたものの複製、位置398まで） |
| parent_main_session_messages_only_c00542dc-9d6c-461d-8281-c33c38c7c7de.txt | 同上（位置406まで、1月1日 11:29ごろ） |

## 復旧したファイル
なし（full / partial とも 0 件）。既存ファイルの上書きもしていない。

## 戻せなかったもの
| 元のパス（/home/workdir/banma-hyo/ 以下） | 分かっている中身 | 理由 |
|---|---|---|
| validations/finish_position_breakdown_20270101/report.md | 27,603 bytes | 補助実行 e6e20e1c の記録が読めない。発言のみの親記録とラムダ宛報告には要約だけ |
| 同 actual_finishers_in_box.csv, miss_cause_breakdown.csv, missed_horse_pred_rank_distribution.csv, missed_horse_rank_x_finish.csv, missed_horses_detail.csv, race_level.csv, rank_finish_rates.csv, reference_bet_types.csv | 計算結果 | 同上。ただし下の再生成メモ参照 |
| validations/graded_fix_20270101_grokbot/ 一式（report.md, salvage_candidates.csv ほか） | — | 補助実行 54fb9e23 の記録が読めない。/workspace に作業控えなし |
| validations/h2_penalty_frozen_20270101_grokbot/ 一式（report.md, frozen_rule.json, preregistration.md, forward_summary.csv, bootstrap_meeting_day.csv, leak_check.csv, forward_eval.lock, shadow_rule.py, README_shadow.md, shadow_out/） | — | 補助実行 66203750 の記録が読めない。/workspace に作業控えなし |
| validations/shadow_settle_current_prod_20270101_grokbot/compare_current_prod.py ほか | — | 定期チェックイン実行の記録。IDが分からず、記録にも出てこない（transcript not accessible） |
| pred_20261228_draft（12月27日） | — | 同上（transcript not accessible）。/workspace/pred_20261228_draft_probe/ は git の読み取り専用クローンだけで、下書き本体ではない |
| validations/h_pipeline_extend_20270101/racecard_grokbot/ の元の出力 | — | 補助実行 2b6cfa56 の記録は読めない。ただし作り直した版が /workspace に既にある（上書きしていない） |

## 再生成メモ
- **finish_position_breakdown_20270101**: 作業控えが `/workspace/finish_pos_gb5/` に残っている（step1.py, step2.py, step3.py, write_report.py, race_level_work.csv, race_level_work2.csv, horses_work.pkl, baseline.json）。
  - step3.py は race_level_work2.csv（box 列あり）と horses_work.pkl を読み、CSV 8本を書く。race_dataset.csv（消失）は box 列を入れ直すためだけに読んでいる。work2 の box がそれと同じなら、その1行を飛ばせば CSV 8本を作り直せる見込み。
  - write_report.py は、その CSV から report.md を組み立てる。
  - 確かめていない（今回は実行していない）。出力先を /workspace 側に変えて試す必要がある。
- **racecard_grokbot**: 元のスクリプトの控え `/workspace/gb8_racecard/fetch_racecard_kit.py` が残っている。作り直した版との違いは GRADE_JSON の参照先1行だけ。作り直した出力（test_20270102, test_20270103, test_past_20261107, README.md, validation.json）は既にある。
- **graded_fix / h2_penalty_frozen / shadow_rule.py / shadow_settle**: スクリプトも中間データも /workspace に見つからない。入力だった history2019_ability_test_20270101、missed_horse_profile_20270101、shadow_records も見つからない。記録が読めない限り、作り直せない。
- ラムダ2 が作った `h2_lam1_shadow/shadow_rule.py`（Grok Bot 版と同じ入出力の別版）は、当時 /home/workdir にあり、/workspace には見つからない。

## 守ったこと
/home/workdir は作っていない。learned_model*.json には触れていない。push・公開はしていない。週間使用量は開始時 42.5%、終了時 44.4%。
