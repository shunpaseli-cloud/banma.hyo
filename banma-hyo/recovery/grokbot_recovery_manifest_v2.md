# Grok Bot 消失ファイル復旧マニフェスト v2（1月1日 22:3x JST）

抽出スクリプト: `recovery/grokbot_work/gb9/extract_gb9.mjs`（TSセルを静的評価し、writeFile と後の編集を順に適用）、`apply_shell_edits.py`（sed・python の置換、heredoc）。

## 復旧したファイル

| 復元先 | 状態 | 出典 | sha256 | bytes |
|---|---|---|---|---|
| /workspace/banma-hyo/validations/graded_fix_20270101_grokbot/run_graded_fix.py | full | helper_graded_fix_54fb9e23.txt L20 writeFile | 582a08abf71bf48ec47e6f76482be3066b48b383d57bf12179f87a3b0fd3234e | 16591 |
| /workspace/banma-hyo/validations/graded_fix_20270101_grokbot/leak_check.py | full | helper_graded_fix_54fb9e23.txt L28 writeFile | 4e7a3735f0abd9c2596386e4863ff293d394a4d2b26221399a7ca84ccdce0e39 | 2041 |
| /workspace/banma-hyo/validations/graded_fix_20270101_grokbot/summarize.py | full | helper_graded_fix_54fb9e23.txt L30 writeFile | f077ab7f3d815921343a218be873aee6d6e804eb86d032eb27190118fa798a9e | 1713 |
| /workspace/banma-hyo/validations/graded_fix_20270101_grokbot/report.md | full | helper_graded_fix_54fb9e23.txt L32 writeFile, replaced by md2 at L34 (final) | 9a7c94e18597d031a576e9cdaf5c6b470bd77bcfd473cb0440f1d787f19a7d6d | 15983 |
| /workspace/banma-hyo/validations/h2_penalty_frozen_20270101_grokbot/preregistration.md | full | helper_h2_penalty_shadow_66203750.txt L24 writeFile + sed __TS__ (L24); sha256 matches recorded a4a9a269… | a4a9a269bcffc6b1a391aa6d39db455644c4a7a1cd824d86a480147d188f0413 | 1977 |
| /workspace/banma-hyo/validations/h2_penalty_frozen_20270101_grokbot/common.py | full | helper_h2_penalty_shadow_66203750.txt L26 writeFile | 83e17495c19d933c9b9503f8c856e0357c6f63709b5f191a9bb1bdd341ee47a8 | 4360 |
| /workspace/banma-hyo/validations/h2_penalty_frozen_20270101_grokbot/select_freeze.py | full | helper_h2_penalty_shadow_66203750.txt L28 writeFile | 0aa7b7b04d1f3f07ddb07d306c290dc7fe2e6ed03acd2ef124a287aabf1d610c | 3632 |
| /workspace/banma-hyo/validations/h2_penalty_frozen_20270101_grokbot/eval_once.py | full | helper_h2_penalty_shadow_66203750.txt L30 writeFile + 3 literal replaces at L32 (final) | 78ded06fa49cd54c76a1bb621787d5567ad1aa6b8bbc039f81dd300c8af276ae | 4767 |
| /workspace/banma-hyo/validations/h2_penalty_frozen_20270101_grokbot/leak_and_reference.py | full | helper_h2_penalty_shadow_66203750.txt L34 writeFile | 6cd1ea624e07e4a5f328e184e8294b0c00599a73f6ed6d6014dbbc84ad23be23 | 2930 |
| /workspace/banma-hyo/validations/h2_penalty_frozen_20270101_grokbot/report.md | full | helper_h2_penalty_shadow_66203750.txt L38 writeFile | ec3baaca5ca5929d1ddb639bd0579afee720ecb330fefb54c6e9832d039623e7 | 10862 |
| /workspace/banma-hyo/validations/h2_penalty_frozen_20270101_grokbot/check_zscale.py | full | helper_h2_penalty_shadow_66203750.txt L52 writeFile | a52aa653dac2224f7003fc37966b62264772844e20c76055e1bb40503f2d03ca | 767 |
| /workspace/banma-hyo/validations/h2_penalty_frozen_20270101_grokbot/shadow_rule.py | full | helper_h2_penalty_shadow_66203750.txt L56 writeFile, rewritten at L70 from the L56 content read back at L68 (final) | 3714590c579c921ad649b749a7e4875588aae0603044feecefc203c9074e8671 | 12047 |
| /workspace/banma-hyo/validations/h2_penalty_frozen_20270101_grokbot/selftest_shadow.py | full | helper_h2_penalty_shadow_66203750.txt L72 writeFile | 437300fdaec5ac90b48dd560faca0f7611717f1edba72707ee83a680babb8a12 | 1867 |
| /workspace/banma-hyo/validations/h2_penalty_frozen_20270101_grokbot/README_shadow.md | full | helper_h2_penalty_shadow_66203750.txt L78 writeFile | 490b77b245745ca903a10ccd3a4c638668bb5e7c44d55a9e19e331fff952f9aa | 3941 |
| /workspace/banma-hyo/validations/h_pipeline_extend_20270101/racecard_grokbot/README.md.recovered | full | helper_racecard_2b6cfa56.txt L105 writeFile (original README; differs from rebuilt README) | 0dc9588dbb52ebd029b60c5349ce4819717f7ff59e7f12747413fa7f7ea3e452 | 5205 |
| /workspace/banma-hyo/validations/finish_position_breakdown_20270101/actual_finishers_in_box.csv | regenerated | helper_finish_position_e6e20e1c.txt L122 step3.py / L143 write_report.py (heredocs; identical to surviving /workspace/finish_pos_gb5 copies) + L145, L147 report edits | 56173c5676f125df3bf6c2e52c1afde004df6b211a9bc1dabd75a0e62030fe5a | 1357 |
| /workspace/banma-hyo/validations/finish_position_breakdown_20270101/miss_cause_breakdown.csv | regenerated | helper_finish_position_e6e20e1c.txt L122 step3.py / L143 write_report.py (heredocs; identical to surviving /workspace/finish_pos_gb5 copies) + L145, L147 report edits | a29db6ac60824a49d3b16f4df2ee7947c13c5be2775cba5b699d4f1b61caf0d9 | 1408 |
| /workspace/banma-hyo/validations/finish_position_breakdown_20270101/missed_horse_pred_rank_distribution.csv | regenerated | helper_finish_position_e6e20e1c.txt L122 step3.py / L143 write_report.py (heredocs; identical to surviving /workspace/finish_pos_gb5 copies) + L145, L147 report edits | e7b0f2f4bde93407fff3dd8cf859e9df8a0b11a3b9a1c817e3f7b275b44900b3 | 5977 |
| /workspace/banma-hyo/validations/finish_position_breakdown_20270101/missed_horse_rank_x_finish.csv | regenerated | helper_finish_position_e6e20e1c.txt L122 step3.py / L143 write_report.py (heredocs; identical to surviving /workspace/finish_pos_gb5 copies) + L145, L147 report edits | db2dab7358d74ff468f087260e03b71a79deea48e6d20662e6e52cecabc4bd88 | 195 |
| /workspace/banma-hyo/validations/finish_position_breakdown_20270101/missed_horses_detail.csv | regenerated | helper_finish_position_e6e20e1c.txt L122 step3.py / L143 write_report.py (heredocs; identical to surviving /workspace/finish_pos_gb5 copies) + L145, L147 report edits | c63070a829cd48ab7189a60c428c1a2c4f861e6b24b14d7f716c13ddcf27e2d6 | 669176 |
| /workspace/banma-hyo/validations/finish_position_breakdown_20270101/race_level.csv | regenerated | helper_finish_position_e6e20e1c.txt L122 step3.py / L143 write_report.py (heredocs; identical to surviving /workspace/finish_pos_gb5 copies) + L145, L147 report edits | 64dc99d6b38ffe2f834838783abf89e31b6b16cd44e79effc29731fd6152e0bd | 816101 |
| /workspace/banma-hyo/validations/finish_position_breakdown_20270101/rank_finish_rates.csv | regenerated | helper_finish_position_e6e20e1c.txt L122 step3.py / L143 write_report.py (heredocs; identical to surviving /workspace/finish_pos_gb5 copies) + L145, L147 report edits | 9c7762532738e2f8c898928b0099ff4bc38ff3d4399cd7c55449218e99364539 | 7371 |
| /workspace/banma-hyo/validations/finish_position_breakdown_20270101/reference_bet_types.csv | regenerated | helper_finish_position_e6e20e1c.txt L122 step3.py / L143 write_report.py (heredocs; identical to surviving /workspace/finish_pos_gb5 copies) + L145, L147 report edits | 078c6f9872942b70f257a41f34f3c69bdfbb5c7ac55489997cf27dadc637f0dc | 1325 |
| /workspace/banma-hyo/validations/finish_position_breakdown_20270101/report.md | regenerated | helper_finish_position_e6e20e1c.txt L122 step3.py / L143 write_report.py (heredocs; identical to surviving /workspace/finish_pos_gb5 copies) + L145, L147 report edits | a6e746685655390cdd13f1cc6208c5f12b31eed3ddeefe43ebbf11ca0e1b0ac5 | 27603 |

## 戻せなかったもの

- validations/h2_penalty_frozen_20270101_grokbot/frozen_rule.json: not printed in transcript (only lam 100, strength 0.5, delta_sd 0.02330918022981176, sha256 641cd19a… recorded); inputs gone
- validations/h2_penalty_frozen_20270101_grokbot/ generated outputs (baseline_reproduction.csv, bootstrap_meeting_day.csv, forward_eval.lock, forward_horse_scores.csv.gz, forward_race_level.csv.gz, forward_summary.csv, leak_check.csv, posthoc_grid_forward_reference.csv, selection_grid_2023.csv, source_selections_H2.csv, selftest_shadow.csv, shadow_out/, protected_*.sha256): computed; inputs (history2019_ability_test_20270101, missed_horse_profile_20270101, one_hit_vs_zero_hit_20261228 baseline scores, shadow_records) not found under /workspace
- validations/graded_fix_20270101_grokbot/ generated outputs (salvage_candidates.csv, baseline_reproduction.csv, bootstrap_meeting_day.csv, forward_selections.csv, leak_check.csv, race_level/, reference_hindsight_grid_graded.csv, variant_metrics.csv, variant_metrics_with_stability.csv, protected_*.sha256): computed; inputs (dug_data_effect_20270101/horse_features.pkl, missed_horse_profile_20270101/race_dataset.csv, adjusted_time_salvage_20261228/baseline_race_outcomes.csv, banma-v2-rebuild history_2019_2021.csv) not found under /workspace
- validations/shadow_settle_current_prod_20270101_grokbot/compare_current_prod.py and folder contents: parent_main_*.txt contain no compare_current_prod / shadow_settle content; no copy on disk
- validations/h_pipeline_extend_20270101/racecard_grokbot/ original fetch_racecard_kit.py, validation.json, test outputs, protected sha files: already rebuilt under /workspace (not overwritten); original script copy survives at /workspace/gb8_racecard/fetch_racecard_kit.py

## 再生成メモ

- finish_position_breakdown_20270101: `/workspace/finish_pos_gb5/` の step3.py・write_report.py・race_level_work2.csv・horses_work.pkl で再生成。step3.py は消えた race_dataset.csv を box 列の入れ直しにだけ読んでいたが、race_level_work2.csv に同じ box 列がすでにあるため、その2行を飛ばした（作業コピー: `recovery/grokbot_work/gb9/regen_finish/`）。出力9ファイルのバイト数は記録された ls -la とすべて一致。
- graded_fix / h2 の計算結果と frozen_rule.json: 入力が /workspace に残っていないため再生成できない。スクリプト自体は戻したので、入力が戻れば再計算できる（ただし h2 の前向き評価は「1回だけ」の規則がある）。
- racecard: 元の README（L105）は作り直した README と内容が違うので README.md.recovered として保存。

## 守ったこと

既存ファイルは上書きしていない。/home/workdir は作っていない。learned_model*.json には触れていない。push・公開はしていない。
