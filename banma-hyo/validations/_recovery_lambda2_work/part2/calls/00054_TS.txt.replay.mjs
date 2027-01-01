"use strict";
(async () => {
    const readme = `# 雨帯×slow×4頭BOX 固定ルール（影の記録用）

作成: 1月1日（ラムダ2）。本番への組み込みはしていない（ラムダが担当）。

## ルール（\`frozen_rule.json\`、1月1日に固定。評価後は変更しない。sha256 は \`frozen_rule.sha256\`）
- 発走前水分（前日予測）が 1.8%以上3.0%未満、かつ slow ≥ 閾値なら、BOX外で H_prev_all3 スコアが最上位の馬を加え、三連単4頭BOX（24点・2,400円）にする。
- slow = −（本番BOX 3頭の補正持ち時計のレース内zの平均）。値が大きいほど、BOXの3頭の近走時計が遅い。
- 補う版（hist、2019〜2022年走歴つき）：z_time_best3（近3走ベスト）、閾値 0.40931
- 補わない版（orig）：z_time_w3（近3走加重平均）、閾値 0.37814

## 使い方
\`\`\`bash
cd /home/workdir/banma-hyo/validations/rain_slow_4box_fixed_20270101_lambda2
PYTHONDONTWRITEBYTECODE=1 python3 shadow_rule.py \\
  --date 2027-01-02 \\
  --scores /path/to/horse_scores.csv \\
  --card /path/to/racecard_2027-01-02.json \\
  --version hist \\
  --extra-results /path/to/results_after_20261221.csv \\
  --out /path/to/shadow_out_2027-01-02.csv
\`\`\`

### 引数
- \`--scores\`：本番スコア。\`shadow_records/prod_backfill_20261228_30/horse_scores.csv\` と同じ形式（race_id, date, umaban, name, score, in_box …）。in_box が無い場合は、スコア上位3頭をBOXとみなす。
- \`--card\`：本番と同じ \`banma-racecard-v1\` 形式の出走表。取消・除外の馬を除き、馬名を取る。省略した場合は scores の name 列を使う。
- 水分：
  - \`--moisture\` を渡すと、その値を使う。
  - 渡さない場合は、\`band_prevday.json\` の \`days[日付].yhat\`（前日予測）を読む。その日の予測が無ければエラーで止まる。
  - 当日の公式実測は使わない。
- \`--version\`：\`hist\`（補う版、既定）または \`orig\`（補わない版）。
- \`--extra-results\`：12月21日より後の確定成績を足す。列は rid, date, layer, umaban, name, [horse_key], time_sec, moisture, sled, status（finished のみ時計として使う）。
  - 既定の走歴は \`_horses_enriched2.pkl\`（2023年1月2日〜2026年12月21日）。hist 版は、これに \`a_history_2019_2022_v2.csv\` も使う。
  - 12月28日以降の開催の成績を足さないと、その馬の近走が古いまま計算される。
- \`--out\`：CSV の出力先。既存ファイルがある場合は、書かずに終了する。出力しなくても、標準出力に「足すレースの rid、足す馬番、馬名」を出す。

### 出力列
date, rid, version, moisture_prerace, in_band, feature, slow, threshold, box, add4（1=足す）, add_umaban, add_name
（add_umaban は欠損がある列なので、5.0 のように小数表記になる）

## 注意
- 使うのは、対象日より前の走歴だけ。補正係数も、各月初日より前のデータだけで推定する（最初の月は日ごと）。
- 馬の識別は「馬名→走歴上いちばん新しい horse_key（馬名|生年月日）」で行う。初出走の馬は時計が欠測になり、レース内中央値で補う。
- 1日分の実行に、hist 版は約20〜40秒かかる（補正係数を毎回推定し直すため）。

## ファイル
- \`select_rule_2023.py\` → \`frozen_rule.json\`, \`selection_grid_2023.csv\`：閾値の決定（2023年のデータのみ）
- \`evaluate_frozen.py\` → \`eval_run_1/\`（results.csv, added_races.csv）：2024〜2026年の一度きり評価
- \`shadow_rule.py\`：影の記録用スクリプト
- \`verify_shadow.py\`（v1）, \`verify_shadow_v2.py\`（日付の切り出しを修正した版）, \`verify/\`：照合結果
- \`common.py\`：共通の読み込み
`;
    await writeFile({ path: O + "/README.md", contents: readme });
    const fin = await shell({ command: `cd /home/workdir/banma-hyo && find . \\( -name 'learned_model.json' -o -name 'learned_model_y_signals_p9.json' -o -name 'learned_model_rain.json' \\) -not -path '*/node_modules/*' -print0 | xargs -0 sha256sum | sort -k2 > ${O}/protected_after.sha256; comm -23 ${O}/protected_before.sha256 ${O}/protected_after.sha256 | wc -l; wc -l < ${O}/protected_after.sha256; awk '{print $1}' ${O}/protected_after.sha256 | sort -u | wc -l; cd ${O} && sha256sum -c frozen_rule.sha256; ls eval_run_*; date '+%H:%M'` });
    const u2 = await checkSubscriptionUsage({});
    console.log(fin.stdout, String(u2).split("\n")[1]);
})().catch(e => { console.error("CELLERR", e && e.message); });
