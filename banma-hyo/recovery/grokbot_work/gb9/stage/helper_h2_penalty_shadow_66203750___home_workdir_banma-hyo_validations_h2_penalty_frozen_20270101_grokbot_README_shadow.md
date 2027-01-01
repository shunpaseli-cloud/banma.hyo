# shadow_rule.py（H2 減点のみ 固定ルールの影の記録）

作成: 1月1日 13:40 JST ごろ（Grok Bot）。本番の仕組みには組み込んでいない。

## 使い方

```
cd /home/workdir/banma-hyo/validations/h2_penalty_frozen_20270101_grokbot/
python3 shadow_rule.py 2027-01-02                  # 強さ0.5（固定ルール、既定）
python3 shadow_rule.py 2027-01-02 --strength 0.25  # 強さ0.25（事後参考の別シャドー）
python3 shadow_rule.py 2027-01-02 --strength 0     # 補正なし＝本番BOXの再現確認
python3 shadow_rule.py 2027-01-02 --prod-dir <本番保存フォルダ>   # 入力の場所を明示
python3 shadow_rule.py 2027-01-02 --out <親フォルダ>              # 出力先を明示（このフォルダの外はこのときだけ可）
```

- lam=100 と係数（2023年で学習）は `frozen_rule.json` から読むだけで、変えない。強さは 0.5 / 0.25 / 0 だけ選べる。
- 入力（読み取りだけ）: 本番予想の保存一式 `horses.csv`・`races.csv`・`rows.json`・`manifest.json`。`--prod-dir` を省略すると次の順に探す: `shadow_records/prod/<YYYYMMDD>` → `shadow_records/prod_backfill_20261228_30/days/<YYYYMMDD>/prod` → `shadow_records/_dryrun/prod/<YYYYMMDD>` → `shadow_records/_dryrun/live_test_20270101/prod/<YYYYMMDD>`。見つからなければ `status: missing_input` を出して終了コード2で止まる。
- 2019〜2021年走歴: `data_dig_lambda2/outputs/a_history_2019_2022_v2.csv` の2022年より前の行だけ。馬名で引き、同名が複数なら「生年＝開催年−年齢」で絞る。12月28日以降のレース結果は使わないので、結果を読む手順はない。
- 補正を当てるスコアは、本番がBOXを決めているスコア: ≥4歳平場（age4_elo）は `age4_elo_box.scores[].u` を PL で3頭、重賞（graded5_card_combined）は `graded_box.scores[].combined` の上位3頭（メムロボ強制あり）、それ以外（y_signals）は `predictions[].score` の上位3頭。
- 出力: 既定は `shadow_out/<YYYYMMDD>/s<強さ>/` に `boxes.csv`・`boxes.json`（入力ファイルのsha256、frozen_rule のsha256、生成時刻つき）・`horses.csv`（馬ごとの補正）。既にファイルがあるフォルダには書かない（上書きしない）。`shadow_records/`、本番、gh-pages を含む出力先は `--out` で指定しても拒否する。
- `boxes.csv` の `reproduced_at_s0` が1なら、補正0で本番BOXを再現できたレース。0のレースは参考値として扱う。
- 部品の確認は `selftest_shadow.py`（2026年の16,443頭で、馬名で引いたH2特徴と補正値が eval_once.py の値と全件一致）。

## テスト（1月1日）

| 日付 | 入力 | R | 補正0で本番BOX再現 | 減点がついたR | BOXが変わったR（強さ0.5） | 同（強さ0.25） |
|---|---|---:|---:|---:|---|---|
| 12月28日 | prod_backfill（dryrun） | 12 | 12 | 4 | 1（11R 2-3-4→2-4-8） | 0 |
| 12月29日 | prod_backfill（dryrun） | 12 | 12 | 3 | 1（9R 2-6-9→6-7-9） | 1（同じ） |
| 12月30日 | prod_backfill（dryrun） | 12 | 12 | 3 | 2（8R 2-6-7→2-5-6、10R 3-6-7→6-7-8） | 2（同じ） |
| 1月2日 | _dryrun/live_test_20270101（live、1月1日 9:53 JST保存） | 12 | 12 | 3 | 1（8R 重賞 4-5-6→3-4-5、メムロボ5番は残る） | 0 |

## 注意

- 係数は研究用の基準スコア（H_prev_all3）のレース内zで学習した。本番アプリのスコア（age4_elo の u、graded の combined、y_signals の score）はそれと同じではないので、補正の効き方は前向き検証と完全には同じにならない。
- 2019〜2021年走歴を持つ馬は1日115〜117頭中12〜22頭だけで、補正がつくのは主に≥4歳平場。
- 1月2日の入力は live_test の保存（1月1日 9:53 JST）で、1月2日朝の正式な保存ではない。
