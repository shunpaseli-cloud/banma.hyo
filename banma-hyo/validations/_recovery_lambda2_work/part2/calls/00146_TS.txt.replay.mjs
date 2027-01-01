"use strict";
(async () => {
    const { writeFile } = globalThis.__stub;
    const S = "/home/workdir/banma-hyo/validations/baseline_backfill_2019_2022_lambda2/h2_lam1_shadow";
    const rd = `# shadow_rule.py（H2減点 lam1・強さ0.5 の影の記録）

作成: 1月1日（ラムダ2）。本番の仕組みには組み込んでいない。組み込みはラムダが行う。

## 使い方（Grok Bot 版と同じ引数）
\`\`\`
cd /home/workdir/banma-hyo/validations/baseline_backfill_2019_2022_lambda2/h2_lam1_shadow/
python3 shadow_rule.py 2027-01-02                   # 強さ0.5（固定ルール、既定）
python3 shadow_rule.py 2027-01-02 --strength 0      # 補正なし＝本番BOXの再現確認
python3 shadow_rule.py 2027-01-02 --prod-dir <本番保存フォルダ>
python3 shadow_rule.py 2027-01-02 --out <親フォルダ>   # このフォルダの外に出すときだけ必要
\`\`\`
- 入力（読むだけ）: 本番予想の保存一式（horses.csv・races.csv・rows.json・manifest.json）。探す順番は Grok Bot 版と同じで、次のとおり。
  1. shadow_records/prod/<YYYYMMDD>
  2. prod_backfill_20261228_30/days/<YYYYMMDD>/prod
  3. _dryrun/prod/<YYYYMMDD>
  4. _dryrun/live_test_20270101/prod/<YYYYMMDD>
  - 見つからなければ status: missing_input を出し、終了コード2で止まる。
- 2019〜2021年走歴: data_dig_lambda2/outputs/a_history_2019_2022_v2.csv の2022年より前の行だけ。
- 出力: 既定は shadow_out/<YYYYMMDD>/s<強さ>/ に次の3つ。列と形式は Grok Bot 版と同じ。既にファイルがあるフォルダには書かない。
  - boxes.csv（race_id, date, layer, prod_box_method, box_rule, score_source, prod_box, reproduced_at_s0, shadow_box, changed, penalized_horses, h2_matched, field, note, strength, lam）
  - horses.csv
  - boxes.json（meta＋races）
- 12月28日以降の確定成績は要らない。H2の特徴は2019〜2021年の走歴だけで作るので、新しい成績を走歴に足す必要はない。毎日要るのは、その日の本番予想の保存一式だけ。

## 係数（frozen_rule_lam1.json。make_rule.py が frozen_rule_2019_2023.json から写した）
- lam=1、強さ0.5、delta_sd=0.043571。
- 学習範囲: **2020年1月1日〜2023年12月31日の全レース**。評価期間（2024年1月1日〜）より前のデータで学習した。
  - 2020〜2022年は再現スコア（C_horse_scores_v4）。2023年は既存の H_prev_all3。
  - 学習時のH2は「発走日より前かつ2022年1月1日より前」の走歴で作った。
- 一回評価（2024年1月1日〜2026年12月21日）: 363的中・98.84%・上位3R除外87.55%・0頭絡み530（基準 362・96.59%・85.30%・532）。

## Grok Bot 版との違い
| | Grok Bot 版 | この版 |
|---|---|---|
| 係数の学習範囲 | 2023年1月2日〜12月31日（既存基準のみ） | 2020年1月1日〜2023年12月31日（2020〜2022年は再現スコア） |
| lam / 強さ | 100 / 0.5 | 1 / 0.5 |
| delta_sd | 0.02331 | 0.04357 |
| レース内zで値が1つ以下・全部同じとき | 欠損も0にする | 欠損はNaNのまま（学習・評価と同じ） |
| 一回評価 | 360 / 98.67% / 87.38% / 535 | 363 / 98.84% / 87.55% / 530 |
- コードの違いは、係数ファイル名、lam の確認、meta の kind、race_z の欠損の扱いの4点だけ（diff で確認）。
- 最初の版（shadow_out/）は race_z が Grok Bot 版のままで、自己テストの補正が最大0.347ずれた。直した版の出力は shadow_out_v2/ にある。最初の出力も消さずに残した。BOXの変わり方は両方で同じだった。
- 自己テスト: compare_and_selftest_v2.py。2026年の16,443頭で、評価時の計算との差は最大 2.8e−14 で一致した（selftest_lam1_v2.json）。

## 試運転（強さ0.5、shadow_out_v2）
| 日付 | 入力 | R | 補正0で本番BOX再現 | BOXが変わったR（lam1） | Grok Bot 版 |
|---|---|---:|---:|---|---|
| 12月28日 | prod_backfill（dryrun、9:30保存） | 12 | 12 | 11R 2-3-4→2-4-10 | 11R 2-3-4→2-4-8 |
| 12月29日 | prod_backfill（dryrun） | 12 | 12 | 9R 2-6-9→6-7-9 | 同じ |
| 12月30日 | prod_backfill（dryrun） | 12 | 12 | 8R 2-6-7→2-5-6 | 8R 同じ＋10R 3-6-7→6-7-8 |
| 1月2日 | _dryrun/live_test_20270101（live、1月1日 9:53保存） | 12 | 12 | 8R 重賞 4-5-6→2-4-5 | 8R 4-5-6→3-4-5 |
- 4日とも入力はそろっていた。欠けたものは無い。1月2日の入力は1月1日のライブ試験の保存で、1月2日朝の正式な保存ではない。
- 減点が入った馬の一覧: diff_vs_grokbot_horses_v2.csv。レースの一覧: diff_vs_grokbot_races_v2.csv。
- 重賞・≤3歳では、走歴が無い馬全員に同じ小さな減点がつくことがある（欠損フラグの係数）。同じレースの全員に同じだけつくので、BOXは変わらない。

## 注意
- 係数は研究用の基準スコアのレース内zで学習した。本番アプリのスコア（age4_elo の u、graded の combined、y_signals の score）はそれと同じではないので、効き方は評価と完全には同じにならない。Grok Bot 版と同じ注意。
- 改善は2024年に偏っていた（年別 +5.77 / −0.15 / +0.91pt）。
`;
    await writeFile({ path: S + "/README.md", contents: rd });
})().catch(e => { console.error("CELLERR", e && e.message); });
