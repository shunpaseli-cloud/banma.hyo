# 会話記録からの元ファイル復元結果（2027年1月1日）

保存済みの会話記録15本から、失われた `/home/workdir/banma-v2-rebuild/` のファイルを取り出し、同じ相対パスで `/workspace/banma-v2-rebuild/` に配置した。各ファイルは記録上いちばん新しい版を使い、後から行われた sed などの編集は再現できるものを適用した。既存ファイルは上書きしていない。

## 件数

- 配置したファイル: 205 件
  - 完全: 204 件
  - 部分: 1 件
  - コンパイル不可: 0 件
- .py: 177 件中 py_compile 成功 177 件
- 既存ファイルと重なり別名（.recovered / .partial.recovered）で保存: 2 件
- 再生時の生成物として除外: 246 件
- 存在は分かるが復元できないファイル: 下の節を参照

## 復元ファイル一覧

| 元の相対パス | 配置先 | バイト | 版数 | 状態 | 出典（記録） | 備考 |
|---|---|---:|---:|---|---|---|
| BRIEF.md | BRIEF.md | 2984 | 1 | 完全 | 01MB8NYX3BA3H6（Read 表示から抽出） |  |
| data_scraped/README.md | data_scraped/README.md | 11178 | 3 | 完全 | 01MB8NZ04894FW、01MB8NY575Y3KX |  |
| data_scraped/ability_test/README.md | data_scraped/ability_test/README.md | 3517 | 1 | 完全 | 01MB8NYKHTV6Y6 |  |
| data_scraped/ability_test/fetch_ability.py | data_scraped/ability_test/fetch_ability.py | 2450 | 1 | 完全 | 01MB8NYKHTV6Y6 | py_compile 成功 |
| data_scraped/ability_test/parse_ability.py | data_scraped/ability_test/parse_ability.py | 5056 | 5 | 完全 | 01MB8NYKHTV6Y6 | py_compile 成功 |
| data_scraped/ability_test/parse_ability_v2.py | data_scraped/ability_test/parse_ability_v2.py | 6336 | 2 | 完全 | 01MB8NYKHTV6Y6 | py_compile 成功 |
| data_scraped/nouryoku_kensa/parse_nouryoku.py | data_scraped/nouryoku_kensa/parse_nouryoku.py | 2677 | 1 | 完全 | 01MB8NYT7Q94DN | py_compile 成功 |
| data_scraped/scripts/build_history.py | data_scraped/scripts/build_history.py | 8298 | 3 | 完全 | 01MB8NZ04894FW | py_compile 成功 |
| data_scraped/scripts/build_pedigree.py | data_scraped/scripts/build_pedigree.py | 2859 | 1 | 完全 | 01MB8NZ04894FW | py_compile 成功 |
| data_scraped/scripts/build_recent.py | data_scraped/scripts/build_recent.py | 5062 | 1 | 完全 | 01MB8NZ04894FW | py_compile 成功 |
| data_scraped/scripts/download_pdfs.py | data_scraped/scripts/download_pdfs.py | 1084 | 2 | 完全 | 01MB8NZ04894FW | py_compile 成功 |
| data_scraped/scripts/fetch_lib.py | data_scraped/scripts/fetch_lib.py | 1803 | 1 | 完全 | 01MB8NZ04894FW | py_compile 成功 |
| data_scraped/scripts/fetch_pedigree.py | data_scraped/scripts/fetch_pedigree.py | 2730 | 1 | 完全 | 01MB8NZ04894FW | py_compile 成功 |
| data_scraped/scripts/parse_racecard.py | data_scraped/scripts/parse_racecard.py | 6457 | 3 | 完全 | 01MB8NZ04894FW | py_compile 成功 |
| data_scraped/scripts/parse_results.py | data_scraped/scripts/parse_results.py | 10175 | 9 | 完全 | 01MB8NZ04894FW | py_compile 成功 |
| experiments/_bench.py | experiments/_bench.py | 672 | 1 | 完全 | 01MB8NYTFRCW6E | py_compile 成功 |
| experiments/_p2peek.py | experiments/_p2peek.py | 1410 | 1 | 完全 | 01MB8NYTFRCW6E | py_compile 成功 |
| experiments/_p2peek2.py | experiments/_p2peek2.py | 1026 | 1 | 完全 | 01MB8NYTFRCW6E | py_compile 成功 |
| experiments/_p5_chk.py | experiments/_p5_chk.py | 1786 | 2 | 完全 | 01MB8NYTFRCW6E | py_compile 成功 |
| experiments/_p5_chk2.py | experiments/_p5_chk2.py | 389 | 1 | 完全 | 01MB8NYHE3P2F0 | py_compile 成功 |
| experiments/_p5_chk3.py | experiments/_p5_chk3.py | 544 | 1 | 完全 | 01MB8NYHE3P2F0 | py_compile 成功 |
| experiments/_p5_chk4.py | experiments/_p5_chk4.py | 802 | 1 | 完全 | 01MB8NYHE3P2F0 | py_compile 成功 |
| experiments/_p5_chk5.py | experiments/_p5_chk5.py | 764 | 1 | 完全 | 01MB8NYHE3P2F0 | py_compile 成功 |
| experiments/_p5_cols.py | experiments/_p5_cols.py | 828 | 1 | 完全 | 01MB8NYHE3P2F0 | py_compile 成功 |
| experiments/_p5_cols2.py | experiments/_p5_cols2.py | 1756 | 1 | 完全 | 01MB8NYHE3P2F0 | py_compile 成功 |
| experiments/_p5_cols3.py | experiments/_p5_cols3.py | 923 | 1 | 完全 | 01MB8NYHE3P2F0 | py_compile 成功 |
| experiments/_p5_cols4.py | experiments/_p5_cols4.py | 1008 | 1 | 完全 | 01MB8NYHE3P2F0 | py_compile 成功 |
| experiments/_p5_edit.py | experiments/_p5_edit.py | 876 | 1 | 完全 | 01MB8NYHE3P2F0 | py_compile 成功 |
| experiments/_p5_edit2.py | experiments/_p5_edit2.py | 1756 | 1 | 完全 | 01MB8NYHE3P2F0 | py_compile 成功 |
| experiments/_p5_edit3.py | experiments/_p5_edit3.py | 1974 | 1 | 完全 | 01MB8NYHE3P2F0 | py_compile 成功 |
| experiments/_peek.py | experiments/_peek.py | 972 | 1 | 完全 | 01MB8NYTFRCW6E | py_compile 成功 |
| experiments/_peek10.py | experiments/_peek10.py | 1931 | 1 | 完全 | 01MB8NYTFRCW6E | py_compile 成功 |
| experiments/_peek11.py | experiments/_peek11.py | 2176 | 1 | 完全 | 01MB8NYTFRCW6E | py_compile 成功 |
| experiments/_peek12.py | experiments/_peek12.py | 2052 | 1 | 完全 | 01MB8NYTFRCW6E | py_compile 成功 |
| experiments/_peek13.py | experiments/_peek13.py | 1837 | 1 | 完全 | 01MB8NYTFRCW6E | py_compile 成功 |
| experiments/_peek14.py | experiments/_peek14.py | 2252 | 1 | 完全 | 01MB8NYTFRCW6E | py_compile 成功 |
| experiments/_peek15.py | experiments/_peek15.py | 1174 | 1 | 完全 | 01MB8NYTFRCW6E | py_compile 成功 |
| experiments/_peek16.py | experiments/_peek16.py | 687 | 1 | 完全 | 01MB8NYTFRCW6E | py_compile 成功 |
| experiments/_peek17.py | experiments/_peek17.py | 852 | 1 | 完全 | 01MB8NYTFRCW6E | py_compile 成功 |
| experiments/_peek18.py | experiments/_peek18.py | 1827 | 1 | 完全 | 01MB8NYTFRCW6E | py_compile 成功 |
| experiments/_peek19.py | experiments/_peek19.py | 862 | 1 | 完全 | 01MB8NYTFRCW6E | py_compile 成功 |
| experiments/_peek2.py | experiments/_peek2.py | 722 | 1 | 完全 | 01MB8NYTFRCW6E | py_compile 成功 |
| experiments/_peek3.py | experiments/_peek3.py | 2052 | 1 | 完全 | 01MB8NYTFRCW6E | py_compile 成功 |
| experiments/_peek4.py | experiments/_peek4.py | 1044 | 1 | 完全 | 01MB8NYTFRCW6E | py_compile 成功 |
| experiments/_peek5.py | experiments/_peek5.py | 991 | 1 | 完全 | 01MB8NYTFRCW6E | py_compile 成功 |
| experiments/_peek6.py | experiments/_peek6.py | 845 | 2 | 完全 | 01MB8NYTFRCW6E | py_compile 成功 |
| experiments/_peek7.py | experiments/_peek7.py | 482 | 1 | 完全 | 01MB8NYTFRCW6E | py_compile 成功 |
| experiments/_peek8.py | experiments/_peek8.py | 1807 | 1 | 完全 | 01MB8NYTFRCW6E | py_compile 成功 |
| experiments/_peek9.py | experiments/_peek9.py | 2043 | 2 | 完全 | 01MB8NYTFRCW6E | py_compile 成功 |
| experiments/audit_data.py | experiments/audit_data.py | 15518 | 1 | 完全 | 01MB8NYTFRCW6E | py_compile 成功 |
| experiments/build_report_phase1.py | experiments/build_report_phase1.py | 1955 | 1 | 完全 | 01MB8NYTFRCW6E | py_compile 成功 |
| experiments/compare_forward_v1_v2.py | experiments/compare_forward_v1_v2.py | 1369 | 2 | 完全 | 01MB8NYHE3P2F0 | py_compile 成功 |
| experiments/eval_harness.py | experiments/eval_harness.py | 12905 | 2 | 完全 | 01MB8NYTFRCW6E | py_compile 成功 |
| experiments/eval_phase2_quick.py | experiments/eval_phase2_quick.py | 2610 | 1 | 完全 | 01MB8NYTFRCW6E | py_compile 成功 |
| experiments/evaluate_phase1.py | experiments/evaluate_phase1.py | 10016 | 2 | 完全 | 01MB8NYTFRCW6E | py_compile 成功 |
| experiments/evaluate_phase2.py | experiments/evaluate_phase2.py | 5836 | 1 | 完全 | 01MB8NYTFRCW6E | py_compile 成功 |
| experiments/evaluate_phase3.py | experiments/evaluate_phase3.py | 3116 | 1 | 完全 | 01MB8NYTFRCW6E | py_compile 成功 |
| experiments/evaluate_phase4.py | experiments/evaluate_phase4.py | 3126 | 1 | 完全 | 01MB8NYTFRCW6E | py_compile 成功 |
| experiments/features.py | experiments/features.py | 7142 | 1 | 完全 | 01MB8NYTFRCW6E | py_compile 成功 |
| experiments/features_phase2.py | experiments/features_phase2.py | 6004 | 2 | 完全 | 01MB8NYTFRCW6E | py_compile 成功 |
| experiments/features_phase3.py | experiments/features_phase3.py | 7400 | 1 | 完全 | 01MB8NYTFRCW6E | py_compile 成功 |
| experiments/features_phase4_time.py | experiments/features_phase4_time.py | 2943 | 1 | 完全 | 01MB8NYTFRCW6E | py_compile 成功 |
| experiments/features_phase5_at.py | experiments/features_phase5_at.py | 6702 | 3 | 完全 | 01MB8NYKHTV6Y6 | py_compile 成功 |
| experiments/features_phase5_nk.py | experiments/features_phase5_nk.py | 4360 | 1 | 完全 | 01MB8NYT7Q94DN | py_compile 成功 |
| experiments/features_phase5_young.py | experiments/features_phase5_young.py | 1803 | 1 | 完全 | 01MB8NYT7Q94DN | py_compile 成功 |
| experiments/freeze_phase4.py | experiments/freeze_phase4.py | 2315 | 1 | 完全 | 01MB8NYTFRCW6E | py_compile 成功 |
| experiments/frozen_candidate/README.md | experiments/frozen_candidate/README.md | 1551 | 1 | 完全 | 01MB8NYTFRCW6E |  |
| experiments/frozen_candidate_graded/README.md | experiments/frozen_candidate_graded/README.md | 3975 | 1 | 完全 | 01MB8NYNB639H6 |  |
| experiments/frozen_candidate_graded/graded_features.py | experiments/frozen_candidate_graded/graded_features.py | 4597 | 1 | 完全 | 01MB8NYNB639H6 | py_compile 成功 |
| experiments/frozen_candidate_graded/train_graded_cand.py | experiments/frozen_candidate_graded/train_graded_cand.py | 7625 | 1 | 完全 | 01MB8NYNB639H6 | py_compile 成功 |
| experiments/frozen_scoring.py | experiments/frozen_scoring.py | 2745 | 3 | 完全 | 01MB8NYHE3P2F0 | py_compile 成功 |
| experiments/p5y5b_age_breakdown.py | experiments/p5y5b_age_breakdown.py | 2262 | 1 | 完全 | 01MB8NYKHTV6Y6 | py_compile 成功 |
| experiments/p5y_age2_year.py | experiments/p5y_age2_year.py | 1216 | 1 | 完全 | 01MB8NYT7Q94DN | py_compile 成功 |
| experiments/p5y_concentration.py | experiments/p5y_concentration.py | 1889 | 1 | 完全 | 01MB8NYT7Q94DN | py_compile 成功 |
| experiments/p5y_diffpicks.py | experiments/p5y_diffpicks.py | 2060 | 1 | 完全 | 01MB8NYT7Q94DN | py_compile 成功 |
| experiments/p5y_gapsplit.py | experiments/p5y_gapsplit.py | 3538 | 2 | 完全 | 01MB8NYT7Q94DN | py_compile 成功 |
| experiments/p5y_peek.py | experiments/p5y_peek.py | 709 | 1 | 完全 | 01MB8NYT7Q94DN | py_compile 成功 |
| experiments/p5y_peek2.py | experiments/p5y_peek2.py | 2091 | 2 | 完全 | 01MB8NYT7Q94DN | py_compile 成功 |
| experiments/p5y_show.py | experiments/p5y_show.py | 1066 | 2 | 完全 | 01MB8NYT7Q94DN | py_compile 成功 |
| experiments/phase10/build_base.py | experiments/phase10/build_base.py | 4829 | 1 | 完全 | 01MB8NYQP75T9Z | py_compile 成功 |
| experiments/phase10/evaluate_phase10.py | experiments/phase10/evaluate_phase10.py | 7097 | 1 | 完全 | 01MB8NYQP75T9Z | py_compile 成功 |
| experiments/phase10/rules_phase10.py | experiments/phase10/rules_phase10.py | 4421 | 1 | 完全 | 01MB8NYQP75T9Z | py_compile 成功 |
| experiments/phase10/train_nojockey.py | experiments/phase10/train_nojockey.py | 2976 | 1 | 完全 | 01MB8NYQP75T9Z | py_compile 成功 |
| experiments/phase11/build_phase11.py | experiments/phase11/build_phase11.py | 4203 | 1 | 完全 | 01MB8NYQX2V7NT | py_compile 成功 |
| experiments/phase11/evaluate_phase11.py | experiments/phase11/evaluate_phase11.py | 5167 | 1 | 完全 | 01MB8NYQX2V7NT | py_compile 成功 |
| experiments/phase12/build_a.py | experiments/phase12/build_a.py | 3558 | 1 | 完全 | 01MB8NYRJ0GHMN | py_compile 成功 |
| experiments/phase12/build_bc.py | experiments/phase12/build_bc.py | 3659 | 1 | 完全 | 01MB8NYRJ0GHMN | py_compile 成功 |
| experiments/phase12/build_components.py | experiments/phase12/build_components.py | 2288 | 1 | 完全 | 01MB8NYRJ0GHMN | py_compile 成功 |
| experiments/phase12/diag_pl.py | experiments/phase12/diag_pl.py | 655 | 1 | 完全 | 01MB8NYRJ0GHMN | py_compile 成功 |
| experiments/phase12/diag_pl2.py | experiments/phase12/diag_pl2.py | 896 | 1 | 完全 | 01MB8NYRJ0GHMN | py_compile 成功 |
| experiments/phase12/diag_sel.py | experiments/phase12/diag_sel.py | 940 | 1 | 完全 | 01MB8NYRJ0GHMN | py_compile 成功 |
| experiments/phase12/diag_sel_a.py | experiments/phase12/diag_sel_a.py | 1555 | 2 | 完全 | 01MB8NYRJ0GHMN | py_compile 成功 |
| experiments/phase12/diag_ties.py | experiments/phase12/diag_ties.py | 1611 | 1 | 完全 | 01MB8NYRJ0GHMN | py_compile 成功 |
| experiments/phase12/diag_vote.py | experiments/phase12/diag_vote.py | 1604 | 1 | 完全 | 01MB8NYRJ0GHMN | py_compile 成功 |
| experiments/phase12/eval_a.py | experiments/phase12/eval_a.py | 832 | 1 | 完全 | 01MB8NYRJ0GHMN | py_compile 成功 |
| experiments/phase12/eval_bc.py | experiments/phase12/eval_bc.py | 623 | 1 | 完全 | 01MB8NYRJ0GHMN | py_compile 成功 |
| experiments/phase12/eval_common.py | experiments/phase12/eval_common.py | 3804 | 1 | 完全 | 01MB8NYRJ0GHMN | py_compile 成功 |
| experiments/phase12/pl.py | experiments/phase12/pl.py | 966 | 1 | 完全 | 01MB8NYRJ0GHMN | py_compile 成功 |
| experiments/phase12/tables_phase12.py | experiments/phase12/tables_phase12.py | 2779 | 1 | 完全 | 01MB8NYRJ0GHMN | py_compile 成功 |
| experiments/phase12/train_losses.py | experiments/phase12/train_losses.py | 2798 | 1 | 完全 | 01MB8NYRJ0GHMN | py_compile 成功 |
| experiments/phase12/write_report.py | experiments/phase12/write_report.py | 7147 | 1 | 完全 | 01MB8NYRJ0GHMN | py_compile 成功 |
| experiments/phase13/build_phase13.py | experiments/phase13/build_phase13.py | 5543 | 2 | 完全 | 01MB8NYRJ0GHMN | py_compile 成功 |
| experiments/phase13/eval_phase13.py | experiments/phase13/eval_phase13.py | 4193 | 1 | 完全 | 01MB8NYRJ0GHMN | py_compile 成功 |
| experiments/phase13/write_report.py | experiments/phase13/write_report.py | 5989 | 1 | 完全 | 01MB8NYRJ0GHMN | py_compile 成功 |
| experiments/phase14/build_class.py | experiments/phase14/build_class.py | 2110 | 2 | 完全 | 01MB8NYRJ0GHMN | py_compile 成功 |
| experiments/phase14/build_move.py | experiments/phase14/build_move.py | 2050 | 1 | 完全 | 01MB8NYRJ0GHMN | py_compile 成功 |
| experiments/phase14/build_phase14.py | experiments/phase14/build_phase14.py | 3291 | 1 | 完全 | 01MB8NYRJ0GHMN | py_compile 成功 |
| experiments/phase14/eval_phase14.py | experiments/phase14/eval_phase14.py | 4330 | 1 | 完全 | 01MB8NYRJ0GHMN | py_compile 成功 |
| experiments/phase14/select_phase14.py | experiments/phase14/select_phase14.py | 2186 | 1 | 完全 | 01MB8NYRJ0GHMN | py_compile 成功 |
| experiments/phase14/train_layer.py | experiments/phase14/train_layer.py | 1886 | 1 | 完全 | 01MB8NYRJ0GHMN | py_compile 成功 |
| experiments/phase2_blend_layers.py | experiments/phase2_blend_layers.py | 1664 | 1 | 完全 | 01MB8NYTFRCW6E | py_compile 成功 |
| experiments/phase2_fixed_blends.py | experiments/phase2_fixed_blends.py | 2481 | 1 | 完全 | 01MB8NYTFRCW6E | py_compile 成功 |
| experiments/phase2_gate.py | experiments/phase2_gate.py | 3195 | 1 | 完全 | 01MB8NYTFRCW6E | py_compile 成功 |
| experiments/phase2_gate_bag.py | experiments/phase2_gate_bag.py | 2830 | 3 | 完全 | 01MB8NYTFRCW6E | py_compile 成功 |
| experiments/phase2_overlap_reference.py | experiments/phase2_overlap_reference.py | 1631 | 2 | 完全 | 01MB8NYTFRCW6E | py_compile 成功 |
| experiments/phase2_rank_analysis.py | experiments/phase2_rank_analysis.py | 6380 | 1 | 完全 | 01MB8NYTFRCW6E | py_compile 成功 |
| experiments/phase2_swap34_reference.py | experiments/phase2_swap34_reference.py | 1146 | 1 | 完全 | 01MB8NYTFRCW6E | py_compile 成功 |
| experiments/phase2_third_horse_profile.py | experiments/phase2_third_horse_profile.py | 2106 | 1 | 完全 | 01MB8NYTFRCW6E | py_compile 成功 |
| experiments/phase3_gate.py | experiments/phase3_gate.py | 3816 | 1 | 完全 | 01MB8NYTFRCW6E | py_compile 成功 |
| experiments/phase3_h2h_swap.py | experiments/phase3_h2h_swap.py | 4585 | 1 | 完全 | 01MB8NYTFRCW6E | py_compile 成功 |
| experiments/phase3_highpay_analysis.py | experiments/phase3_highpay_analysis.py | 4379 | 1 | 完全 | 01MB8NYTFRCW6E | py_compile 成功 |
| experiments/phase3_layer_gate.py | experiments/phase3_layer_gate.py | 3439 | 1 | 完全 | 01MB8NYTFRCW6E | py_compile 成功 |
| experiments/phase3_swap_profile.py | experiments/phase3_swap_profile.py | 2927 | 1 | 完全 | 01MB8NYTFRCW6E | py_compile 成功 |
| experiments/phase4_rules.py | experiments/phase4_rules.py | 3250 | 1 | 完全 | 01MB8NYTFRCW6E | py_compile 成功 |
| experiments/phase4_time_rule.py | experiments/phase4_time_rule.py | 2754 | 1 | 完全 | 01MB8NYTFRCW6E | py_compile 成功 |
| experiments/phase5_young_rules.py | experiments/phase5_young_rules.py | 6947 | 1 | 完全 | 01MB8NYT7Q94DN | py_compile 成功 |
| experiments/phase5_young_rules2.py | experiments/phase5_young_rules2.py | 6759 | 1 | 完全 | 01MB8NYT7Q94DN | py_compile 成功 |
| experiments/phase5_young_rules3.py | experiments/phase5_young_rules3.py | 6655 | 1 | 完全 | 01MB8NYT7Q94DN | py_compile 成功 |
| experiments/phase5_young_rules4.py | experiments/phase5_young_rules4.py | 7400 | 1 | 完全 | 01MB8NYT7Q94DN | py_compile 成功 |
| experiments/phase5_young_rules5.py | experiments/phase5_young_rules5.py | 7405 | 1 | 完全 | 01MB8NYT7Q94DN | py_compile 成功 |
| experiments/phase5_young_rules5b.py | experiments/phase5_young_rules5b.py | 7413 | 1 | 完全 | 01MB8NYKHTV6Y6（sed による生成を再適用） | py_compile 成功 |
| experiments/phase6/build_phase6_features.py | experiments/phase6/build_phase6_features.py | 17107 | 1 | 完全 | 01MB8NYX3BA3H6 | py_compile 成功 |
| experiments/phase6/build_phase6_features_v2.py | experiments/phase6/build_phase6_features_v2.py | 16966 | 1 | 完全 | 01MB8NYX3BA3H6 | py_compile 成功 |
| experiments/phase6/compare_phase6.py | experiments/phase6/compare_phase6.py | 3886 | 1 | 完全 | 01MB8NYX3BA3H6 | py_compile 成功 |
| experiments/phase6/evaluate_phase6.py | experiments/phase6/evaluate_phase6.py | 4017 | 1 | 完全 | 01MB8NYX3BA3H6 | py_compile 成功 |
| experiments/phase6/parse_hist_pdf.py | experiments/phase6/parse_hist_pdf.py | 5897 | 1 | 完全 | 01MB8NYX3BA3H6 | py_compile 成功 |
| experiments/phase6/parse_hist_pdf_v2.py | experiments/phase6/parse_hist_pdf_v2.py | 5908 | 1 | 完全 | 01MB8NYX3BA3H6 | py_compile 成功 |
| experiments/phase6/rules_phase6.py | experiments/phase6/rules_phase6.py | 5089 | 1 | 完全 | 01MB8NYX3BA3H6 | py_compile 成功 |
| experiments/phase6/rules_phase6_v2.py | experiments/phase6/rules_phase6_v2.py | 5410 | 1 | 完全 | 01MB8NYX3BA3H6 | py_compile 成功 |
| experiments/phase6/train_phase6.py | experiments/phase6/train_phase6.py | 2893 | 1 | 完全 | 01MB8NYX3BA3H6 | py_compile 成功 |
| experiments/phase7/build_pedigree_features.py | experiments/phase7/build_pedigree_features.py | 7104 | 2 | 完全 | 01MB8NYFYR81TF | py_compile 成功 |
| experiments/phase7/check_leakage.py | experiments/phase7/check_leakage.py | 2461 | 1 | 完全 | 01MB8NYFYR81TF | py_compile 成功 |
| experiments/phase7/check_leakage_v2.py | experiments/phase7/check_leakage_v2.py | 2467 | 1 | 完全 | 01MB8NYFYR81TF | py_compile 成功 |
| experiments/phase7/evaluate_phase7.py | experiments/phase7/evaluate_phase7.py | 4254 | 1 | 完全 | 01MB8NYFYR81TF | py_compile 成功 |
| experiments/phase7/rules_phase7.py | experiments/phase7/rules_phase7.py | 5341 | 1 | 完全 | 01MB8NYFYR81TF | py_compile 成功 |
| experiments/phase7/train_phase7.py | experiments/phase7/train_phase7.py | 2949 | 1 | 完全 | 01MB8NYFYR81TF | py_compile 成功 |
| experiments/phase8/evaluate_phase8.py | experiments/phase8/evaluate_phase8.py | 5322 | 1 | 完全 | 01MB8NYW2B91JF | py_compile 成功 |
| experiments/phase9/build_phase9_table.py | experiments/phase9/build_phase9_table.py | 1353 | 1 | 完全 | 01MB8NYM1RBXCC | py_compile 成功 |
| experiments/phase9/phase9_consensus.py | experiments/phase9/phase9_consensus.py | 2970 | 1 | 完全 | 01MB8NYM1RBXCC | py_compile 成功 |
| experiments/phase9/phase9_decisive.py | experiments/phase9/phase9_decisive.py | 2864 | 1 | 完全 | 01MB8NYM1RBXCC | py_compile 成功 |
| experiments/phase9/phase9_highpay.py | experiments/phase9/phase9_highpay.py | 3036 | 1 | 完全 | 01MB8NYM1RBXCC | py_compile 成功 |
| experiments/phase9/phase9_hits.py | experiments/phase9/phase9_hits.py | 2091 | 1 | 完全 | 01MB8NYM1RBXCC | py_compile 成功 |
| experiments/phase9/phase9_lists.py | experiments/phase9/phase9_lists.py | 2098 | 3 | 完全 | 01MB8NYM1RBXCC | py_compile 成功 |
| experiments/phase9/phase9_md_lists.py | experiments/phase9/phase9_md_lists.py | 2135 | 1 | 完全 | 01MB8NYM1RBXCC | py_compile 成功 |
| experiments/phase9/phase9_payout.py | experiments/phase9/phase9_payout.py | 1998 | 1 | 完全 | 01MB8NYM1RBXCC | py_compile 成功 |
| experiments/phase9/phase9_races.py | experiments/phase9/phase9_races.py | 1967 | 2 | 完全 | 01MB8NYM1RBXCC | py_compile 成功 |
| experiments/phase9/phase9_rankdiff.py | experiments/phase9/phase9_rankdiff.py | 5300 | 1 | 完全 | 01MB8NYM1RBXCC | py_compile 成功 |
| experiments/phase9/phase9_stability.py | experiments/phase9/phase9_stability.py | 3188 | 1 | 完全 | 01MB8NYM1RBXCC | py_compile 成功 |
| experiments/phase9/phase9_swap.py | experiments/phase9/phase9_swap.py | 2532 | 1 | 完全 | 01MB8NYM1RBXCC | py_compile 成功 |
| experiments/phase9/phase9_swap2.py | experiments/phase9/phase9_swap2.py | 2461 | 1 | 完全 | 01MB8NYM1RBXCC | py_compile 成功 |
| experiments/prod_compare.py | experiments/prod_compare.py | 1952 | 2 | 完全 | 01MB8NYHE3P2F0、01MB8NY575Y3KX | py_compile 成功 |
| experiments/prod_compare_v1.py | experiments/prod_compare_v1.py | 1829 | 1 | 完全 | 01MB8NY575Y3KX | py_compile 成功 |
| experiments/rebuild_features.py | experiments/rebuild_features.py | 28478 | 6 | 完全 | 01MB8NYHE3P2F0 | py_compile 成功 |
| experiments/rebuild_impact.py | experiments/rebuild_impact.py | 5306 | 1 | 完全 | 01MB8NYHE3P2F0 | py_compile 成功 |
| experiments/report_head.md | experiments/report_head.md | 6204 | 2 | 完全 | 01MB8NYTFRCW6E |  |
| experiments/report_tail.md | experiments/report_tail.md | 3148 | 2 | 完全 | 01MB8NYTFRCW6E |  |
| experiments/run_forward_eval.py | experiments/run_forward_eval.py | 4278 | 2 | 完全 | 01MB8NYTFRCW6E、01MB8NYHE3P2F0 | py_compile 成功 |
| experiments/run_graded_cand.py | experiments/run_graded_cand.py | 7554 | 1 | 完全 | 01MB8NYNB639H6 | py_compile 成功 |
| experiments/select_phase2.py | experiments/select_phase2.py | 4830 | 1 | 完全 | 01MB8NYTFRCW6E | py_compile 成功 |
| experiments/train_phase1.py | experiments/train_phase1.py | 12320 | 2 | 完全 | 01MB8NYTFRCW6E | py_compile 成功 |
| experiments/train_phase2.py | experiments/train_phase2.py | 5024 | 2 | 完全 | 01MB8NYTFRCW6E | py_compile 成功 |
| experiments/train_phase2_bag.py | experiments/train_phase2_bag.py | 2553 | 1 | 完全 | 01MB8NYTFRCW6E | py_compile 成功 |
| experiments/train_phase3_bag.py | experiments/train_phase3_bag.py | 2289 | 1 | 完全 | 01MB8NYTFRCW6E | py_compile 成功 |
| experiments/train_phase4_nop.py | experiments/train_phase4_nop.py | 3114 | 1 | 完全 | 01MB8NYTFRCW6E | py_compile 成功 |
| experiments/train_phase4_time.py | experiments/train_phase4_time.py | 2874 | 2 | 完全 | 01MB8NYTFRCW6E | py_compile 成功 |
| experiments/train_phase5_age2.py | experiments/train_phase5_age2.py | 3300 | 1 | 完全 | 01MB8NYT7Q94DN | py_compile 成功 |
| experiments/train_phase5_at.py | experiments/train_phase5_at.py | 3435 | 1 | 完全 | 01MB8NYKHTV6Y6（sed による生成を再適用） | py_compile 成功 |
| experiments/train_phase5_longform.py | experiments/train_phase5_longform.py | 3056 | 1 | 完全 | 01MB8NYT7Q94DN | py_compile 成功 |
| experiments/train_phase5_nk.py | experiments/train_phase5_nk.py | 3435 | 1 | 完全 | 01MB8NYT7Q94DN | py_compile 成功 |
| experiments/train_phase5_young.py | experiments/train_phase5_young.py | 2619 | 2 | 完全 | 01MB8NYT7Q94DN | py_compile 成功 |
| reports/_phase5_young_round5b_append.md | reports/_phase5_young_round5b_append.md | 6681 | 1 | 完全 | 01MB8NYKHTV6Y6 |  |
| reports/phase10_preregistration.md | reports/phase10_preregistration.md | 6990 | 1 | 完全 | 01MB8NYQP75T9Z |  |
| reports/phase10_results.md | reports/phase10_results.md | 20670 | 1 | 完全 | 01MB8NYQP75T9Z |  |
| reports/phase11_preregistration.md | reports/phase11_preregistration.md | 5277 | 1 | 完全 | 01MB8NYQX2V7NT |  |
| reports/phase12_preregistration.md | reports/phase12_preregistration.md | 4390 | 2 | 完全 | 01MB8NYRJ0GHMN |  |
| reports/phase13_preregistration.md | reports/phase13_preregistration.md | 4342 | 2 | 完全 | 01MB8NYRJ0GHMN |  |
| reports/phase14_preregistration.md | reports/phase14_preregistration.md | 4338 | 2 | 完全 | 01MB8NYRJ0GHMN |  |
| reports/phase1_data_audit.md | reports/phase1_data_audit.md | 8376 | 1 | 完全 | 01MB8NYTFRCW6E |  |
| reports/phase2_results.md | reports/phase2_results.md | 29005 | 4 | 完全 | 01MB8NYTFRCW6E |  |
| reports/phase3_results.md | reports/phase3_results.md | 10476 | 2 | 完全 | 01MB8NYTFRCW6E |  |
| reports/phase4_preregistration.md | reports/phase4_preregistration.md | 7740 | 2 | 完全 | 01MB8NYTFRCW6E |  |
| reports/phase5_forward.md | reports/phase5_forward.md | 12010 | 2 | 完全 | 01MB8NYHE3P2F0 |  |
| reports/phase5_preregistration.md | reports/phase5_preregistration.md.partial.recovered | 4372 | 7 | 部分 | 01MB8NYT7Q94DN、01MB8NYKHTV6Y6 | 初期の writeFile 5回分（8時46分〜9時21分）の本文が復元できず、9時43分・9時44分の追記5以降のみ |
| reports/phase5_young.md | reports/phase5_young.md | 18008 | 2 | 完全 | 01MB8NYT7Q94DN、01MB8NYKHTV6Y6 |  |
| reports/phase5_young_before_round5b_backup.md | reports/phase5_young_before_round5b_backup.md | 11327 | 1 | 完全 | 01MB8NYKHTV6Y6 |  |
| reports/phase6_preregistration.md | reports/phase6_preregistration.md | 4714 | 1 | 完全 | 01MB8NYX3BA3H6 |  |
| reports/phase7_preregistration.md | reports/phase7_preregistration.md | 6051 | 1 | 完全 | 01MB8NYFYR81TF |  |
| reports/phase8_preregistration.md | reports/phase8_preregistration.md | 2968 | 1 | 完全 | 01MB8NYW2B91JF |  |
| reports/phase8_preregistration_v2.md | reports/phase8_preregistration_v2.md | 3363 | 1 | 完全 | 01MB8NYW2B91JF |  |
| share_for_lambda/README.md | share_for_lambda/README.md | 10149 | 7 | 完全 | 01MB8NYTFRCW6E、01MB8NZ04894FW、01MB8NYHE3P2F0、01MB8NYT7Q94DN、01MB8NY575Y3KX |  |
| share_for_lambda/daily_20270102/README.md | share_for_lambda/daily_20270102/README.md.recovered | 736 | 1 | 完全 | 01MB8NY575Y3KX | 同名の既存ファイルがあるため別名で保存 |
| share_for_lambda/phase5_rebuild/rebuild_features.py | share_for_lambda/phase5_rebuild/rebuild_features.py | 28478 | 1 | 完全 | 01MB8NYHE3P2F0 | py_compile 成功 |
| share_for_lambda/phase5_rebuild/rebuild_features_v2.py | share_for_lambda/phase5_rebuild/rebuild_features_v2.py | 28478 | 1 | 完全 | 01MB8NY575Y3KX（9時22分の cp、元は experiments/rebuild_features.py 最終版） | py_compile 成功 |
| share_for_lambda/phase5_young/features_phase5_nk.py | share_for_lambda/phase5_young/features_phase5_nk.py | 4360 | 1 | 完全 | 01MB8NYT7Q94DN | py_compile 成功 |
| share_for_lambda/phase5_young/parse_nouryoku.py | share_for_lambda/phase5_young/parse_nouryoku.py | 2677 | 1 | 完全 | 01MB8NYT7Q94DN | py_compile 成功 |

## 除外した再生時の生成物

会話記録のコマンドを再生したときに新しくできたもので、元のファイルではない。

- data_scraped/ability_test/__pycache__/fetch_ability.cpython-313.pyc（4260 バイト）: 再生時の __pycache__
- data_scraped/ability_test/__pycache__/parse_ability.cpython-313.pyc（9826 バイト）: 再生時の __pycache__
- data_scraped/ability_test/__pycache__/parse_ability_v2.cpython-313.pyc（12151 バイト）: 再生時の __pycache__
- data_scraped/nouryoku_kensa/__pycache__/parse_nouryoku.cpython-313.pyc（5148 バイト）: 再生時の __pycache__
- data_scraped/raw/download_pdfs.log（124 バイト）: 再生時に作られたログ（失敗メッセージのみ）
- data_scraped/raw/download_pdfs2.log（124 バイト）: 再生時に作られたログ（失敗メッセージのみ）
- data_scraped/raw/pedigree_fetch.log（124 バイト）: 再生時に作られたログ（失敗メッセージのみ）
- data_scraped/scripts/__pycache__/build_history.cpython-313.pyc（14276 バイト）: 再生時の __pycache__
- data_scraped/scripts/__pycache__/build_pedigree.cpython-313.pyc（5130 バイト）: 再生時の __pycache__
- data_scraped/scripts/__pycache__/build_recent.cpython-313.pyc（8425 バイト）: 再生時の __pycache__
- data_scraped/scripts/__pycache__/download_pdfs.cpython-313.pyc（1938 バイト）: 再生時の __pycache__
- data_scraped/scripts/__pycache__/fetch_lib.cpython-313.pyc（4095 バイト）: 再生時の __pycache__
- data_scraped/scripts/__pycache__/fetch_pedigree.cpython-313.pyc（4142 バイト）: 再生時の __pycache__
- data_scraped/scripts/__pycache__/parse_racecard.cpython-313.pyc（14219 バイト）: 再生時の __pycache__
- data_scraped/scripts/__pycache__/parse_results.cpython-313.pyc（20150 バイト）: 再生時の __pycache__
- experiments/__pycache__/_bench.cpython-313.pyc（1770 バイト）: 再生時の __pycache__
- experiments/__pycache__/_p2peek.cpython-313.pyc（3374 バイト）: 再生時の __pycache__
- experiments/__pycache__/_p2peek2.cpython-313.pyc（2752 バイト）: 再生時の __pycache__
- experiments/__pycache__/_p5_chk.cpython-313.pyc（4870 バイト）: 再生時の __pycache__
- experiments/__pycache__/_p5_chk2.cpython-313.pyc（1150 バイト）: 再生時の __pycache__
- experiments/__pycache__/_p5_chk3.cpython-313.pyc（1402 バイト）: 再生時の __pycache__
- experiments/__pycache__/_p5_chk4.cpython-313.pyc（2122 バイト）: 再生時の __pycache__
- experiments/__pycache__/_p5_chk5.cpython-313.pyc（2244 バイト）: 再生時の __pycache__
- experiments/__pycache__/_p5_cols.cpython-313.pyc（1869 バイト）: 再生時の __pycache__
- experiments/__pycache__/_p5_cols2.cpython-313.pyc（4559 バイト）: 再生時の __pycache__
- experiments/__pycache__/_p5_cols3.cpython-313.pyc（2680 バイト）: 再生時の __pycache__
- experiments/__pycache__/_p5_cols4.cpython-313.pyc（3151 バイト）: 再生時の __pycache__
- experiments/__pycache__/_p5_edit.cpython-313.pyc（1193 バイト）: 再生時の __pycache__
- experiments/__pycache__/_p5_edit2.cpython-313.pyc（2241 バイト）: 再生時の __pycache__
- experiments/__pycache__/_p5_edit3.cpython-313.pyc（2352 バイト）: 再生時の __pycache__
- experiments/__pycache__/_peek.cpython-313.pyc（2078 バイト）: 再生時の __pycache__
- experiments/__pycache__/_peek10.cpython-313.pyc（4721 バイト）: 再生時の __pycache__
- experiments/__pycache__/_peek11.cpython-313.pyc（5711 バイト）: 再生時の __pycache__
- experiments/__pycache__/_peek12.cpython-313.pyc（4806 バイト）: 再生時の __pycache__
- experiments/__pycache__/_peek13.cpython-313.pyc（4096 バイト）: 再生時の __pycache__
- experiments/__pycache__/_peek14.cpython-313.pyc（5248 バイト）: 再生時の __pycache__
- experiments/__pycache__/_peek15.cpython-313.pyc（3071 バイト）: 再生時の __pycache__
- experiments/__pycache__/_peek16.cpython-313.pyc（1378 バイト）: 再生時の __pycache__
- experiments/__pycache__/_peek17.cpython-313.pyc（2403 バイト）: 再生時の __pycache__
- experiments/__pycache__/_peek18.cpython-313.pyc（4362 バイト）: 再生時の __pycache__
- experiments/__pycache__/_peek19.cpython-313.pyc（2049 バイト）: 再生時の __pycache__
- experiments/__pycache__/_peek2.cpython-313.pyc（2017 バイト）: 再生時の __pycache__
- experiments/__pycache__/_peek3.cpython-313.pyc（5721 バイト）: 再生時の __pycache__
- experiments/__pycache__/_peek4.cpython-313.pyc（2928 バイト）: 再生時の __pycache__
- experiments/__pycache__/_peek5.cpython-313.pyc（2270 バイト）: 再生時の __pycache__
- experiments/__pycache__/_peek6.cpython-313.pyc（2138 バイト）: 再生時の __pycache__
- experiments/__pycache__/_peek7.cpython-313.pyc（1129 バイト）: 再生時の __pycache__
- experiments/__pycache__/_peek8.cpython-313.pyc（3821 バイト）: 再生時の __pycache__
- experiments/__pycache__/_peek9.cpython-313.pyc（4187 バイト）: 再生時の __pycache__
- experiments/__pycache__/audit_data.cpython-313.pyc（28607 バイト）: 再生時の __pycache__
- experiments/__pycache__/build_report_phase1.cpython-313.pyc（3025 バイト）: 再生時の __pycache__
- experiments/__pycache__/compare_forward_v1_v2.cpython-313.pyc（3286 バイト）: 再生時の __pycache__
- experiments/__pycache__/eval_harness.cpython-313.pyc（23928 バイト）: 再生時の __pycache__
- experiments/__pycache__/eval_phase2_quick.cpython-313.pyc（4812 バイト）: 再生時の __pycache__
- experiments/__pycache__/evaluate_phase1.cpython-313.pyc（16025 バイト）: 再生時の __pycache__
- experiments/__pycache__/evaluate_phase2.cpython-313.pyc（9603 バイト）: 再生時の __pycache__
- experiments/__pycache__/evaluate_phase3.cpython-313.pyc（5235 バイト）: 再生時の __pycache__
- experiments/__pycache__/evaluate_phase4.cpython-313.pyc（5239 バイト）: 再生時の __pycache__
- experiments/__pycache__/features.cpython-313.pyc（10772 バイト）: 再生時の __pycache__
- experiments/__pycache__/features_phase2.cpython-313.pyc（9851 バイト）: 再生時の __pycache__
- experiments/__pycache__/features_phase3.cpython-313.pyc（11481 バイト）: 再生時の __pycache__
- experiments/__pycache__/features_phase4_time.cpython-313.pyc（6108 バイト）: 再生時の __pycache__
- experiments/__pycache__/features_phase5_at.cpython-313.pyc（12963 バイト）: 再生時の __pycache__
- experiments/__pycache__/features_phase5_nk.cpython-313.pyc（8650 バイト）: 再生時の __pycache__
- experiments/__pycache__/features_phase5_young.cpython-313.pyc（3059 バイト）: 再生時の __pycache__
- experiments/__pycache__/freeze_phase4.cpython-313.pyc（4335 バイト）: 再生時の __pycache__
- experiments/__pycache__/frozen_scoring.cpython-313.pyc（6003 バイト）: 再生時の __pycache__
- experiments/__pycache__/p5y5b_age_breakdown.cpython-313.pyc（4184 バイト）: 再生時の __pycache__
- experiments/__pycache__/p5y_age2_year.cpython-313.pyc（3001 バイト）: 再生時の __pycache__
- experiments/__pycache__/p5y_concentration.cpython-313.pyc（3900 バイト）: 再生時の __pycache__
- experiments/__pycache__/p5y_diffpicks.cpython-313.pyc（3861 バイト）: 再生時の __pycache__
- experiments/__pycache__/p5y_gapsplit.cpython-313.pyc（7442 バイト）: 再生時の __pycache__
- experiments/__pycache__/p5y_peek.cpython-313.pyc（1965 バイト）: 再生時の __pycache__
- experiments/__pycache__/p5y_peek2.cpython-313.pyc（5368 バイト）: 再生時の __pycache__
- experiments/__pycache__/p5y_show.cpython-313.pyc（2335 バイト）: 再生時の __pycache__
- experiments/__pycache__/phase2_blend_layers.cpython-313.pyc（3438 バイト）: 再生時の __pycache__
- experiments/__pycache__/phase2_fixed_blends.cpython-313.pyc（4439 バイト）: 再生時の __pycache__
- experiments/__pycache__/phase2_gate.cpython-313.pyc（4790 バイト）: 再生時の __pycache__
- experiments/__pycache__/phase2_gate_bag.cpython-313.pyc（4532 バイト）: 再生時の __pycache__
- experiments/__pycache__/phase2_overlap_reference.cpython-313.pyc（4032 バイト）: 再生時の __pycache__
- experiments/__pycache__/phase2_rank_analysis.cpython-313.pyc（9578 バイト）: 再生時の __pycache__
- experiments/__pycache__/phase2_swap34_reference.cpython-313.pyc（3010 バイト）: 再生時の __pycache__
- experiments/__pycache__/phase2_third_horse_profile.cpython-313.pyc（4305 バイト）: 再生時の __pycache__
- experiments/__pycache__/phase3_gate.cpython-313.pyc（5876 バイト）: 再生時の __pycache__
- experiments/__pycache__/phase3_h2h_swap.cpython-313.pyc（7695 バイト）: 再生時の __pycache__
- experiments/__pycache__/phase3_highpay_analysis.cpython-313.pyc（7470 バイト）: 再生時の __pycache__
- experiments/__pycache__/phase3_layer_gate.cpython-313.pyc（5415 バイト）: 再生時の __pycache__
- experiments/__pycache__/phase3_swap_profile.cpython-313.pyc（4927 バイト）: 再生時の __pycache__
- experiments/__pycache__/phase4_rules.cpython-313.pyc（4881 バイト）: 再生時の __pycache__
- experiments/__pycache__/phase4_time_rule.cpython-313.pyc（4567 バイト）: 再生時の __pycache__
- experiments/__pycache__/phase5_young_rules.cpython-313.pyc（11855 バイト）: 再生時の __pycache__
- experiments/__pycache__/phase5_young_rules2.cpython-313.pyc（11770 バイト）: 再生時の __pycache__
- experiments/__pycache__/phase5_young_rules3.cpython-313.pyc（11686 バイト）: 再生時の __pycache__
- experiments/__pycache__/phase5_young_rules4.cpython-313.pyc（12998 バイト）: 再生時の __pycache__
- experiments/__pycache__/phase5_young_rules5.cpython-313.pyc（12984 バイト）: 再生時の __pycache__
- experiments/__pycache__/phase5_young_rules5b.cpython-313.pyc（12978 バイト）: 再生時の __pycache__
- experiments/__pycache__/prod_compare.cpython-313.pyc（3625 バイト）: 再生時の __pycache__
- experiments/__pycache__/prod_compare_v1.cpython-313.pyc（3477 バイト）: 再生時の __pycache__
- experiments/__pycache__/rebuild_features.cpython-313.pyc（53083 バイト）: 再生時の __pycache__
- experiments/__pycache__/rebuild_impact.cpython-313.pyc（9788 バイト）: 再生時の __pycache__
- experiments/__pycache__/run_forward_eval.cpython-313.pyc（7906 バイト）: 再生時の __pycache__
- experiments/__pycache__/run_graded_cand.cpython-313.pyc（12505 バイト）: 再生時の __pycache__
- experiments/__pycache__/select_phase2.cpython-313.pyc（8322 バイト）: 再生時の __pycache__
- experiments/__pycache__/train_phase1.cpython-313.pyc（18290 バイト）: 再生時の __pycache__
- experiments/__pycache__/train_phase2.cpython-313.pyc（7973 バイト）: 再生時の __pycache__
- experiments/__pycache__/train_phase2_bag.cpython-313.pyc（5169 バイト）: 再生時の __pycache__
- experiments/__pycache__/train_phase3_bag.cpython-313.pyc（4656 バイト）: 再生時の __pycache__
- experiments/__pycache__/train_phase4_nop.cpython-313.pyc（6632 バイト）: 再生時の __pycache__
- experiments/__pycache__/train_phase4_time.cpython-313.pyc（6422 バイト）: 再生時の __pycache__
- experiments/__pycache__/train_phase5_age2.cpython-313.pyc（7599 バイト）: 再生時の __pycache__
- experiments/__pycache__/train_phase5_at.cpython-313.pyc（7611 バイト）: 再生時の __pycache__
- experiments/__pycache__/train_phase5_longform.cpython-313.pyc（7025 バイト）: 再生時の __pycache__
- experiments/__pycache__/train_phase5_nk.cpython-313.pyc（7625 バイト）: 再生時の __pycache__
- experiments/__pycache__/train_phase5_young.cpython-313.pyc（6647 バイト）: 再生時の __pycache__
- experiments/frozen_candidate_graded/__pycache__/graded_features.cpython-313.pyc（8132 バイト）: 再生時の __pycache__
- experiments/frozen_candidate_graded/__pycache__/train_graded_cand.cpython-313.pyc（14915 バイト）: 再生時の __pycache__
- experiments/frozen_candidate_graded/train_final.log（78 バイト）: 再生時に作られたログ（失敗メッセージのみ）
- experiments/frozen_candidate_graded/train_repro.log（78 バイト）: 再生時に作られたログ（失敗メッセージのみ）
- experiments/outputs/_peek.txt（58 バイト）: 再生時の標準出力（トレースバックのみ）
- experiments/outputs/freeze_phase4.log（78 バイト）: 再生時に作られたログ（失敗メッセージのみ）
- experiments/outputs/fwd_bw_20261221.csv（41 バイト）: ヘッダーのみの fwd_bw CSV（再生時の失敗で生成）
- experiments/outputs/fwd_bw_20261228_30.csv（41 バイト）: ヘッダーのみの fwd_bw CSV（再生時の失敗で生成）
- experiments/outputs/rebuild_features.log（38 バイト）: 再生時に作られたログ（失敗メッセージのみ）
- experiments/outputs/rebuild_impact.log（38 バイト）: 再生時に作られたログ（失敗メッセージのみ）
- experiments/outputs/run_forward_eval.log（61 バイト）: 再生時に作られたログ（失敗メッセージのみ）
- experiments/outputs/train_phase1.log（61 バイト）: 再生時に作られたログ（失敗メッセージのみ）
- experiments/outputs/train_phase2.log（78 バイト）: 再生時に作られたログ（失敗メッセージのみ）
- experiments/outputs/train_phase2_bag.log（78 バイト）: 再生時に作られたログ（失敗メッセージのみ）
- experiments/outputs/train_phase3_bag.log（78 バイト）: 再生時に作られたログ（失敗メッセージのみ）
- experiments/outputs/train_phase4_time.log（78 バイト）: 再生時に作られたログ（失敗メッセージのみ）
- experiments/outputs/train_phase5y.log（78 バイト）: 再生時に作られたログ（失敗メッセージのみ）
- experiments/outputs/train_phase5y_age2.log（78 バイト）: 再生時に作られたログ（失敗メッセージのみ）
- experiments/outputs/train_phase5y_at.log（78 バイト）: 再生時に作られたログ（失敗メッセージのみ）
- experiments/outputs/train_phase5y_longform.log（78 バイト）: 再生時に作られたログ（失敗メッセージのみ）
- experiments/outputs/train_phase5y_nk.log（78 バイト）: 再生時に作られたログ（失敗メッセージのみ）
- experiments/phase10/__pycache__/build_base.cpython-313.pyc（6800 バイト）: 再生時の __pycache__
- experiments/phase10/__pycache__/evaluate_phase10.cpython-313.pyc（12654 バイト）: 再生時の __pycache__
- experiments/phase10/__pycache__/rules_phase10.cpython-313.pyc（7918 バイト）: 再生時の __pycache__
- experiments/phase10/__pycache__/train_nojockey.cpython-313.pyc（6583 バイト）: 再生時の __pycache__
- experiments/phase10/evaluate_phase10.log（64 バイト）: 再生時に作られたログ（失敗メッセージのみ）
- experiments/phase10/train_job0_noj.log（81 バイト）: 再生時に作られたログ（失敗メッセージのみ）
- experiments/phase10/train_job1_noj.log（81 バイト）: 再生時に作られたログ（失敗メッセージのみ）
- experiments/phase10/train_job2_noj.log（81 バイト）: 再生時に作られたログ（失敗メッセージのみ）
- experiments/phase10/train_job3_noj.log（81 バイト）: 再生時に作られたログ（失敗メッセージのみ）
- experiments/phase10/train_job4_noj.log（81 バイト）: 再生時に作られたログ（失敗メッセージのみ）
- experiments/phase10/train_job5_noj.log（81 バイト）: 再生時に作られたログ（失敗メッセージのみ）
- experiments/phase10/train_job6_noj.log（81 バイト）: 再生時に作られたログ（失敗メッセージのみ）
- experiments/phase10/train_job7_noj.log（81 バイト）: 再生時に作られたログ（失敗メッセージのみ）
- experiments/phase11/__pycache__/build_phase11.cpython-313.pyc（7279 バイト）: 再生時の __pycache__
- experiments/phase11/__pycache__/evaluate_phase11.cpython-313.pyc（9566 バイト）: 再生時の __pycache__
- experiments/phase11/build_phase11.log（232 バイト）: 再生時に作られたログ（失敗メッセージのみ）
- experiments/phase11/evaluate_phase11.log（235 バイト）: 再生時に作られたログ（失敗メッセージのみ）
- experiments/phase12/__pycache__/build_a.cpython-313.pyc（6496 バイト）: 再生時の __pycache__
- experiments/phase12/__pycache__/build_bc.cpython-313.pyc（6740 バイト）: 再生時の __pycache__
- experiments/phase12/__pycache__/build_components.cpython-313.pyc（4223 バイト）: 再生時の __pycache__
- experiments/phase12/__pycache__/diag_pl.cpython-313.pyc（1532 バイト）: 再生時の __pycache__
- experiments/phase12/__pycache__/diag_pl2.cpython-313.pyc（2290 バイト）: 再生時の __pycache__
- experiments/phase12/__pycache__/diag_sel.cpython-313.pyc（1911 バイト）: 再生時の __pycache__
- experiments/phase12/__pycache__/diag_sel_a.cpython-313.pyc（3261 バイト）: 再生時の __pycache__
- experiments/phase12/__pycache__/diag_ties.cpython-313.pyc（3345 バイト）: 再生時の __pycache__
- experiments/phase12/__pycache__/diag_vote.cpython-313.pyc（3502 バイト）: 再生時の __pycache__
- experiments/phase12/__pycache__/eval_a.cpython-313.pyc（1785 バイト）: 再生時の __pycache__
- experiments/phase12/__pycache__/eval_bc.cpython-313.pyc（1310 バイト）: 再生時の __pycache__
- experiments/phase12/__pycache__/eval_common.cpython-313.pyc（7808 バイト）: 再生時の __pycache__
- experiments/phase12/__pycache__/pl.cpython-313.pyc（2457 バイト）: 再生時の __pycache__
- experiments/phase12/__pycache__/tables_phase12.cpython-313.pyc（4895 バイト）: 再生時の __pycache__
- experiments/phase12/__pycache__/train_losses.cpython-313.pyc（5910 バイト）: 再生時の __pycache__
- experiments/phase12/__pycache__/write_report.cpython-313.pyc（8296 バイト）: 再生時の __pycache__
- experiments/phase12/train_job0.log（124 バイト）: 再生時に作られたログ（失敗メッセージのみ）
- experiments/phase12/train_job0_killed.log（124 バイト）: 再生時に作られたログ（失敗メッセージのみ）
- experiments/phase12/train_job1.log（124 バイト）: 再生時に作られたログ（失敗メッセージのみ）
- experiments/phase12/train_job2.log（124 バイト）: 再生時に作られたログ（失敗メッセージのみ）
- experiments/phase12/train_job3.log（124 バイト）: 再生時に作られたログ（失敗メッセージのみ）
- experiments/phase12/train_job6.log（124 バイト）: 再生時に作られたログ（失敗メッセージのみ）
- experiments/phase12/train_job7.log（124 バイト）: 再生時に作られたログ（失敗メッセージのみ）
- experiments/phase13/__pycache__/build_phase13.cpython-313.pyc（11025 バイト）: 再生時の __pycache__
- experiments/phase13/__pycache__/eval_phase13.cpython-313.pyc（7964 バイト）: 再生時の __pycache__
- experiments/phase13/__pycache__/write_report.cpython-313.pyc（8954 バイト）: 再生時の __pycache__
- experiments/phase14/__pycache__/build_class.cpython-313.pyc（4234 バイト）: 再生時の __pycache__
- experiments/phase14/__pycache__/build_move.cpython-313.pyc（4627 バイト）: 再生時の __pycache__
- experiments/phase14/__pycache__/build_phase14.cpython-313.pyc（7456 バイト）: 再生時の __pycache__
- experiments/phase14/__pycache__/eval_phase14.cpython-313.pyc（7901 バイト）: 再生時の __pycache__
- experiments/phase14/__pycache__/select_phase14.cpython-313.pyc（3857 バイト）: 再生時の __pycache__
- experiments/phase14/__pycache__/train_layer.cpython-313.pyc（4300 バイト）: 再生時の __pycache__
- experiments/phase14/train_job0.log（124 バイト）: 再生時に作られたログ（失敗メッセージのみ）
- experiments/phase14/train_job1.log（124 バイト）: 再生時に作られたログ（失敗メッセージのみ）
- experiments/phase14/train_job2.log（124 バイト）: 再生時に作られたログ（失敗メッセージのみ）
- experiments/phase14/train_job3.log（124 バイト）: 再生時に作られたログ（失敗メッセージのみ）
- experiments/phase14/train_job4.log（124 バイト）: 再生時に作られたログ（失敗メッセージのみ）
- experiments/phase14/train_job5.log（124 バイト）: 再生時に作られたログ（失敗メッセージのみ）
- experiments/phase14/train_job6.log（124 バイト）: 再生時に作られたログ（失敗メッセージのみ）
- experiments/phase14/train_job7.log（124 バイト）: 再生時に作られたログ（失敗メッセージのみ）
- experiments/phase6/__pycache__/build_phase6_features.cpython-313.pyc（33087 バイト）: 再生時の __pycache__
- experiments/phase6/__pycache__/build_phase6_features_v2.cpython-313.pyc（32949 バイト）: 再生時の __pycache__
- experiments/phase6/__pycache__/compare_phase6.cpython-313.pyc（8664 バイト）: 再生時の __pycache__
- experiments/phase6/__pycache__/evaluate_phase6.cpython-313.pyc（6818 バイト）: 再生時の __pycache__
- experiments/phase6/__pycache__/parse_hist_pdf.cpython-313.pyc（11136 バイト）: 再生時の __pycache__
- experiments/phase6/__pycache__/parse_hist_pdf_v2.cpython-313.pyc（11153 バイト）: 再生時の __pycache__
- experiments/phase6/__pycache__/rules_phase6.cpython-313.pyc（8346 バイト）: 再生時の __pycache__
- experiments/phase6/__pycache__/rules_phase6_v2.cpython-313.pyc（8733 バイト）: 再生時の __pycache__
- experiments/phase6/__pycache__/train_phase6.cpython-313.pyc（6304 バイト）: 再生時の __pycache__
- experiments/phase6/build_ext_v2.log（252 バイト）: 再生時に作られたログ（失敗メッセージのみ）
- experiments/phase7/__pycache__/build_pedigree_features.cpython-313.pyc（12001 バイト）: 再生時の __pycache__
- experiments/phase7/__pycache__/check_leakage.cpython-313.pyc（4658 バイト）: 再生時の __pycache__
- experiments/phase7/__pycache__/check_leakage_v2.cpython-313.pyc（4667 バイト）: 再生時の __pycache__
- experiments/phase7/__pycache__/evaluate_phase7.cpython-313.pyc（8439 バイト）: 再生時の __pycache__
- experiments/phase7/__pycache__/rules_phase7.cpython-313.pyc（9337 バイト）: 再生時の __pycache__
- experiments/phase7/__pycache__/train_phase7.cpython-313.pyc（6538 バイト）: 再生時の __pycache__
- experiments/phase7/build_v2.log（64 バイト）: 再生時に作られたログ（失敗メッセージのみ）
- experiments/phase7/evaluate_phase7.log（64 バイト）: 再生時に作られたログ（失敗メッセージのみ）
- experiments/phase7/rules_phase7.log（64 バイト）: 再生時に作られたログ（失敗メッセージのみ）
- experiments/phase7/train_job0.log（81 バイト）: 再生時に作られたログ（失敗メッセージのみ）
- experiments/phase7/train_job1.log（81 バイト）: 再生時に作られたログ（失敗メッセージのみ）
- experiments/phase7/train_job2.log（81 バイト）: 再生時に作られたログ（失敗メッセージのみ）
- experiments/phase7/train_job3.log（81 バイト）: 再生時に作られたログ（失敗メッセージのみ）
- experiments/phase7/train_job4.log（81 バイト）: 再生時に作られたログ（失敗メッセージのみ）
- experiments/phase7/train_job5.log（81 バイト）: 再生時に作られたログ（失敗メッセージのみ）
- experiments/phase7/train_job6.log（81 バイト）: 再生時に作られたログ（失敗メッセージのみ）
- experiments/phase7/train_job7.log（81 バイト）: 再生時に作られたログ（失敗メッセージのみ）
- experiments/phase8/__pycache__/evaluate_phase8.cpython-313.pyc（10190 バイト）: 再生時の __pycache__
- experiments/phase8/evaluate_phase8.log（234 バイト）: 再生時に作られたログ（失敗メッセージのみ）
- experiments/phase9/__pycache__/build_phase9_table.cpython-313.pyc（2525 バイト）: 再生時の __pycache__
- experiments/phase9/__pycache__/phase9_consensus.cpython-313.pyc（6850 バイト）: 再生時の __pycache__
- experiments/phase9/__pycache__/phase9_decisive.cpython-313.pyc（5749 バイト）: 再生時の __pycache__
- experiments/phase9/__pycache__/phase9_highpay.cpython-313.pyc（6721 バイト）: 再生時の __pycache__
- experiments/phase9/__pycache__/phase9_hits.cpython-313.pyc（5171 バイト）: 再生時の __pycache__
- experiments/phase9/__pycache__/phase9_lists.cpython-313.pyc（5570 バイト）: 再生時の __pycache__
- experiments/phase9/__pycache__/phase9_md_lists.cpython-313.pyc（5860 バイト）: 再生時の __pycache__
- experiments/phase9/__pycache__/phase9_payout.cpython-313.pyc（4222 バイト）: 再生時の __pycache__
- experiments/phase9/__pycache__/phase9_races.cpython-313.pyc（4355 バイト）: 再生時の __pycache__
- experiments/phase9/__pycache__/phase9_rankdiff.cpython-313.pyc（10848 バイト）: 再生時の __pycache__
- experiments/phase9/__pycache__/phase9_stability.cpython-313.pyc（7788 バイト）: 再生時の __pycache__
- experiments/phase9/__pycache__/phase9_swap.cpython-313.pyc（5466 バイト）: 再生時の __pycache__
- experiments/phase9/__pycache__/phase9_swap2.cpython-313.pyc（6468 バイト）: 再生時の __pycache__
- experiments/phase9/phase9_consensus_stdout.txt（778 バイト）: 再生時の標準出力（トレースバックのみ）
- experiments/phase9/phase9_highpay_stdout.txt（776 バイト）: 再生時の標準出力（トレースバックのみ）
- experiments/phase9/phase9_lists_stdout.txt（774 バイト）: 再生時の標準出力（トレースバックのみ）
- experiments/phase9/phase9_swap2_stdout.txt（774 バイト）: 再生時の標準出力（トレースバックのみ）
- experiments/phase9/phase9_swap_stdout.txt（773 バイト）: 再生時の標準出力（トレースバックのみ）
- share_for_lambda/daily_20270102/horse_scores.csv（0 バイト）: 空ファイル（再生時の失敗で生成）
- share_for_lambda/phase5_rebuild/__pycache__/rebuild_features.cpython-313.pyc（53103 バイト）: 再生時の __pycache__
- share_for_lambda/phase5_rebuild/__pycache__/rebuild_features_v2.cpython-313.pyc（53106 バイト）: 再生時の __pycache__
- share_for_lambda/phase5_rebuild/fwd_bw_20261221.csv（41 バイト）: ヘッダーのみの fwd_bw CSV（再生時の失敗で生成）
- share_for_lambda/phase5_rebuild/fwd_bw_20261228_30.csv（41 バイト）: ヘッダーのみの fwd_bw CSV（再生時の失敗で生成）
- share_for_lambda/phase5_young/__pycache__/features_phase5_nk.cpython-313.pyc（8668 バイト）: 再生時の __pycache__
- share_for_lambda/phase5_young/__pycache__/parse_nouryoku.cpython-313.pyc（5150 バイト）: 再生時の __pycache__

## 存在は分かるが復元できないファイル

### banma-hyo/validations の元データ6ファイル（読み取り専用の参照元）

- banma-hyo/validations/one_hit_vs_zero_hit_20261228/_baseline_race.csv
- banma-hyo/validations/one_hit_vs_zero_hit_20261228/_baseline_horse_scores.csv
- banma-hyo/validations/miss_deep_dive_20261228/_race_features.pkl
- banma-hyo/validations/miss_deep_dive_20261228/_horses.pkl
- banma-hyo/validations/jockey_and_sled_affinity_20261228/_starts_features.pkl
- banma-hyo/validations/zero_base_raw_features_20261228/_zb_horses.pkl

### モデル・前処理のバイナリ（*.pkl）

- experiments/frozen_candidate/NP_P2_base_bag_preprocessor.pkl
- experiments/frozen_candidate/NP_P2_rank_feat_bag_preprocessor.pkl
- experiments/frozen_candidate/NP_P3_rank_bag_preprocessor.pkl
- experiments/outputs/rebuild_2026.pkl
- experiments/phase6/feat_base_noext.pkl
- experiments/phase6/feat_ext_hist.pkl
- experiments/phase6/feat_ext_hist_v2.pkl
- experiments/phase7/feat_pedigree.pkl
- experiments/phase7/feat_pedigree_v1_agebug.pkl
- experiments/phase9/phase9_race_table.pkl
- experiments/phase9/phase9_oos_horses.pkl
- experiments/phase9/phase9_horse_table.pkl
- experiments/phase10/base_table.pkl
- experiments/phase12/components.pkl
- data/base_runs_v1.pkl
- data/base_runs_v2.pkl

### 学習済みモデル（*.cbm）

- experiments/frozen_candidate/NP_P2_base_bag_seed42.cbm
- experiments/frozen_candidate/NP_P2_base_bag_seed7.cbm
- experiments/frozen_candidate/NP_P2_base_bag_seed99.cbm
- experiments/frozen_candidate/NP_P2_base_bag_seed123.cbm
- experiments/frozen_candidate/NP_P2_base_bag_seed2024.cbm
- experiments/frozen_candidate/NP_P2_rank_feat_bag_seed42.cbm
- experiments/frozen_candidate/NP_P2_rank_feat_bag_seed7.cbm
- experiments/frozen_candidate/NP_P2_rank_feat_bag_seed99.cbm
- experiments/frozen_candidate/NP_P2_rank_feat_bag_seed123.cbm
- experiments/frozen_candidate/NP_P2_rank_feat_bag_seed2024.cbm
- experiments/frozen_candidate/NP_P3_rank_bag_seed42.cbm
- experiments/frozen_candidate/NP_P3_rank_bag_seed7.cbm
- experiments/frozen_candidate/NP_P3_rank_bag_seed99.cbm
- experiments/frozen_candidate/NP_P3_rank_bag_seed123.cbm
- experiments/frozen_candidate/NP_P3_rank_bag_seed2024.cbm
- experiments/frozen_candidate_graded/ 配下の .cbm（NP_P2_base_bag_seed42.cbm など）

記録にはバイナリの中身が残らないため復元できない。なお experiments/frozen_candidate/ と frozen_candidate_acc_r2/ にある .cbm は、消失後の再構築（r1・acc_r2）で作り直したもので、元のファイルそのものではない。

### 大きな CSV・中間出力

- data_scraped/history_2019_2021.csv
- data_scraped/history_races_2019_2021.csv
- data_scraped/pedigree.csv
- data_scraped/pedigree_clean.csv
- data_scraped/racecard_20270102.csv
- data_scraped/body_weight_20261228_20261230.csv
- data_scraped/results_races_20261228_20261230.csv
- data_scraped/ability_test/ability_test_results_v3.csv
- data_scraped/nouryoku_kensa/nouryoku_kensa_results.csv
- experiments/outputs/forward_features.csv.gz
- experiments/outputs/forward_predictions_all.csv
- experiments/outputs/forward_pred_20270102.csv
- experiments/outputs/rebuild_match.csv
- experiments/outputs/benchmark_H_prev_all3_race_results.csv
- share_for_lambda/phase5_rebuild/fwd_bw_20261221.csv
- share_for_lambda/phase5_rebuild/fwd_bw_20261228_30.csv
- share_for_lambda/daily_20270102/ と daily_20270103/ の box.csv・box_p4_graded.csv・horse_scores.csv（予測CSVから生成。1月2日分・1月3日分の再構築版は既存）
- phase4_time_components.csv.gz など学習・評価の中間出力（*.csv.gz）

### 生成した表に依存する結果レポートなど

- reports/phase1_baseline_comparison.md: report_head.md と report_tail.md から組み立て。両部品は experiments/ に復元済みだが、結合結果の全文は記録に無い
- reports/phase4_results.md: 生成した表（/workspace/p4tables.md）を読み込んで作成。表の本文が残っていない
- reports/phase6_results.md: 生成した表 tables_phase6.md を含む。全文は記録に無い
- reports/phase7_results.md: heredoc の前後文と生成した表 tables_phase7.md の結合。表の全文が確認できない
- reports/phase8_results.md: 生成した表を含む書き込みで本文が未解決。後の表示は先頭のみ
- reports/phase9_age2_analysis.md: /tmp/phase9_head.md と生成データ phase9_lists_md.txt の結合
- reports/phase11_results.md: 前後文と生成した表 tables_phase11.md の結合。表の全文が残っていない
- reports/phase12_p4_rework.md: experiments/phase12/write_report.py が生成。生成結果の全文は記録に無い
- reports/phase13_value_proxy.md: experiments/phase13/write_report.py が生成。生成結果の全文は記録に無い
- reports/phase14_older_flat.md: 生成した表 tables_phase14.md を含む書き込みで本文が未解決
- reports/forward_log.md: 表示はあるが途中で切れている
- USER_CONTEXT.md: 表示はあるが途中で切れている（表示分 約2,838バイト、記録上のサイズ 4,306バイト）
