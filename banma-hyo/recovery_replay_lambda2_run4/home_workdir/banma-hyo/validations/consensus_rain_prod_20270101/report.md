# 雨帯合議BOXの本番反映とロールバック（2027年1月1日）

ユーザー承認: 2027年1月1日 19:37（日本時間）、通話で「本番に反映して」。条件を固定し、的中と回収率の両方で本番基準を下回ったらすぐ戻す形で「いいよ」。
当初は「合議BOXの雨帯を影の記録に入れて」（19:35）だったが、向きを逆にした。いまは合議BOXが本番で、今の本番のやり方が影になる。

## 本番のBOXの決め方（上から順に当てはめる）
1. **重賞**は、今までどおり再建 P4（P4_basebag+P3rank）に差し替え、固定馬ガード（ops/prod/fixed_horses.json）をかける。合議BOXは使わない。
2. **重賞以外で、朝の水分が雨帯のレース**は、合議BOX R1 にする。雨帯は `1.8 ≤ moisture_model_pct < 3.0`で、検証の band3「雨1.8-2.9」と同じ境界。水分は、朝の保存で使う moisture v2 の値。
3. **それ以外のレース**は、本番アプリのBOXのまま。
- 見送りは作らない。自信度・推奨・軸・スコアは本番のまま。BOXが替わったレースには selection_meta.consensus_rain.mark = 「雨帯合議BOX」を付け、コラムの冒頭にも【雨帯の合議BOX】と入れる。
- 層の扱い: 本番アプリが重賞と判定していても、再建の層が重賞でなく、重賞差し替えも行われていないレースは、再建の層で扱う。例は、1月2日12R「ばんえい記念まであと78日」（平場B3-3）。

### 合議BOX R1（validations/consensus_box_20270101/evaluate.py と同じ式）
- borda = 基準順位 rb ＋ 再建順位 rp。borda の小さい順に3頭を選ぶ。同点は rb の小さい方、それも同じなら馬番の小さい方。
- rp は、再建 share（share_for_lambda/daily_<日付>/horse_scores.csv）の score の高い順。同点は馬番の小さい順。
- rb は本番アプリの順位。BOXの3頭を box_rank_order の順に1〜3位とし、残りを pred_rank 順、同点は馬番順に並べる。

### 検証との違い（代わりの部品）
| 部品 | 検証 | 本番 | 差 |
|---|---|---|---|
| 基準の順位 | H_prev_all3（研究用のウォークフォワード。model_rank、BOX＝上位3頭） | 本番アプリ（calculateRows）の順位 | 毎朝の H_prev_all3 は作れない（研究ハーネスは発走前の新しい日付を計算できず、直近の≤3歳も replay）。本番アプリと H_prev_all3 は、上位3頭の組が約52%しか一致しない（2026年11月14日〜12月21日で52.4%）。**検証の成績（雨帯 1,992R：167的中・126.92%、基準 151・108.23%）は、この組み合わせでは確かめていない。** |
| 再建の順位 | P4_layer_rule（Split3） | 毎日の share の NP_blend | 2024〜2026年で上位3頭が96.0%一致（≤3歳100%、≥4歳平場91.0%、重賞86.1%） |
| 水分 | 前日時点の予測（kit_pred_prevday、無ければ band_prevday、さらに無ければ前開催最終Rの公式値） | 当日朝の moisture v2 | 境界付近では雨帯の判定がずれうる |

### 再現の確認
- 検証と同じ日の入力（H_prev_all3 の model_rank と保存BOX、P4_layer_rule のスコア、発走前の水分）を、本番用の関数 `consensus_rain_apply.compute()` に与えて確かめた。対象は8日分（2024年1月9日、2025年1月19日、5月19日、12月29日、2026年6月27日、7月4日、7月19日、12月5日）の96Rで、うち雨帯は48R。**96R中96Rで、検証のBOX（雨帯は box_R1、それ以外は box_base）と一致した。** 雨帯の判定も全レースで一致した。出力は `repro_check.csv`。

## 影の記録: shadow_current_prod
- 毎朝、`shadow_records/shadow_current_prod/<日付>/races.csv` と manifest.json に保存する。中身は、今の本番のやり方（本番アプリ＋重賞P4差し替え＋固定馬ガード）のBOX。書き込みは1回きりで、公開はしない。
- 本番の最終BOXは `shadow_records/prod/<日付>/consensus_rain_boxes.csv` の box 列。cur_box 列が影と同じBOX。
- 再建の share がまだ無いときは、最大25分（BANMA_CONSENSUS_WAIT_SEC=1500）、60秒おきに待つ。それでも無ければ、本番アプリのBOXのまま記録し（box_source=prod_no_share）、ops/runs/consensus_rain/skip_<日付>.jsonl に残す。本番の保存そのものは止めない。

## 夜の精算
- settle.py: 本番（prod_H_prev_all3）は consensus_rain_boxes.csv の box で精算する。新しい系統 shadow_current_prod（cur_box）も追加した。
- consensus_rain_settle.py: 本番（新）prod_consensus_rain と影 shadow_current_prod を `shadow_records/settle/consensus_rain_ledger.csv` に追記する。あわせて累積の的中・回収率と、ロールバック判定を出す。

## ロールバック（戻す仕組み）
- **条件:** 反映を始めた日（2027年1月2日）からの累積で、本番（新）が影（今の本番のやり方）を**的中数と回収率の両方で**下回ったとき。範囲は全体・≤3歳・≥4歳平場の3つ。
- **最低件数:** その範囲で**BOXが替わったレースが10レースたまるまでは判定しない**（min_changed_races=10）。一致したレースでは差が出ないため。
- **動き:** 夜の精算で条件を満たすと、ops/prod/consensus_rain_prod.json を書き換える。全体なら enabled=false、層なら disabled_layers にその層を入れる。翌朝の保存から、今の本番のやり方に戻る。書き換え前の設定は ops/runs/consensus_rain/config_history/ に残し、判定は毎回 rollback_checks.jsonl に追記し、設定の history にも記録する。
- 試験: 試験用の設定で確かめた。BOX変更6Rでは判定しなかった。12Rで本番が下回ると、全体と≤3歳が停止した。同じ日を再実行しても、台帳の二重追記はなかった。

## 1月2日の公開版の差し替え
水分は前日時点の予測で、1〜7Rが2.8%、8〜12Rが2.7%。全レースが雨帯に入った。
| R | 層 | 旧BOX（公開v1） | 新BOX | 変更 |
|---|---|---|---|---|
| 1R | ≥4歳平場 | 9-6-7 | 9-6-7 | 同じ |
| 2R | ≤3歳 | 4-9-2 | 4-9-2 | 同じ |
| 3R | ≤3歳 | 9-6-4 | 9-4-8 | 変更 |
| 4R | ≤3歳 | 7-10-1 | 1-3-10 | 変更（本番の軸7番がBOXから外れる。軸の表示は本番のまま） |
| 5R | ≥4歳平場 | 9-2-5 | 9-2-5 | 同じ |
| 6R | ≤3歳 | 3-10-9 | 3-9-2 | 変更 |
| 7R | ≥4歳平場 | 6-5-4 | 6-1-8 | 変更 |
| 8R 帯広記念 | 重賞 | 5-3-4 | 5-3-4 | 重賞P4＋固定馬ガードのまま（メムロボブサップ軸） |
| 9R | ≥4歳平場 | 4-8-1 | 4-8-6 | 変更 |
| 10R | ≥4歳平場 | 1-5-8 | 1-5-8 | 同じ |
| 11R | ≥4歳平場 | 2-5-4 | 2-4-10 | 変更 |
| 12R | ≥4歳平場（本番は重賞と誤判定） | 1-3-8 | 1-3-8 | 同じ |

- 版: pred-20270101T185529JST-7c23736c6416 → **pred-20270101T194536JST-65f585763a18**。前の版は prediction-history に保存した。
- main: 529d657（通常の push）。gh-pages: 577cc95（通常の push）。force push は使っていない。
- 変わったのは index.html、新しい assets 6件、予測JSON 4件、prediction-history の前の版。moisture_prediction_log.json、.nojekyll、404.html の sha256 は前後で一致した。
- テスト: 失敗は6件（readable-ui、shared-snapshot、short-comments、original-confidence-table、moisture-v2、age3-heavy-classup）。どれも、差し替え前の main 24ca5ab でも同じ assertion で失敗していた。新しい失敗はない。
- 公開後の確認: サイトの prediction-version.json は新しい版になっていた。snapshot の1月2日12Rは上の新BOXどおりで、変更した6Rには「雨帯合議BOX」の印が付いていた。コラムのバンドルに【雨帯の合議BOX】が6件あり、prediction-history の前の版も取得できた（HTTP 200）。
- コラム: BOXが替わった6Rを、COMMENT_BRIEF.md の型で書き直した（303〜310字）。材料は ops/comments/packs/20270102 の材料パック。各文の斤量（最軽量・最軽量タイ・トップハンデタイ・前走との斤量差）、乗り替わり、間隔（中○日・○日ぶり）、近走の着順・タイム・日付、モデル順位を、パックのフラグと近5走の欄に照らして確かめた。書いている途中で、7R 6番マゴの近走の順番（7着・5着・6着）を直した。差し替え前の本文は editorial_comments_20270102_before.json、新しい本文は editorial_comments_20270102_consensus.json。

## 明日（1月2日）の朝の動き
- 9時ごろのルーチンが run_prod_prediction_save.sh を実行する。順番は、本番保存（朝の水分）→ 重賞P4差し替え＋固定馬ガード → consensus_rain_apply.py → 追加の影。
- 2つを書き出す。本番の最終BOX（prod/20270102/consensus_rain_boxes.csv）と、影（shadow_current_prod/20270102/）。
- 朝の水分や本番アプリの出力が前日版と違えば、最終BOXも公開版と違うことがある。公開版の差し替えは自動ではしない。手順は PUBLISH_PREDICTIONS.md のとおり。
- 夜の run_shadow_settle.sh で、両方を精算し、ロールバックを判定する。

## 変更したファイル（編集前の複製は ops/backup_consensus_rain_20270101/）
- 新規: ops/prod/consensus_rain_apply.py、ops/prod/consensus_rain_settle.py、ops/prod/consensus_rain_prod.json
- 編集: ops/run_prod_prediction_save.sh（合議の手順を追加）、ops/run_shadow_settle.sh（合議の精算を追加）、ops/prod/settle.py（本番を合議後のBOXで精算し、shadow_current_prod を追加）、ops/PUBLISH_PREDICTIONS.md（公開するBOXは consensus_rain_boxes.csv）
- 試験の出力: shadow_records/_dryrun/consensus_rain_20270101/。試験で ops/runs/consensus_rain に書いたログは test_artifacts_ops_runs/ に移した。

## 規範
- 保護モデル3ファイルの sha256 は、開始時と終了時で一致した（protected_before.sha256 / protected_after.sha256）。
- オッズ・人気・当日の馬体重は使っていない。既存のファイル・キャッシュ・影の記録は、削除も上書きもしていない（編集したスクリプトの元は backup に残した）。
- 使用量は開始時30.5%、終了時32.8%。

## salvage候補
- 再現の抜き取りで使った仕組み（検証の入力を本番関数に通す形）は、ほかの影を本番化するときの確認にもそのまま使える。
- 本番アプリを基準にした合議で、雨帯の成績を過去について見積もる試算は、まだしていない。本番アプリと同じ条件のバックテスト（prod_app_backtest_20270101）の本番スコアと P4 スコアを使えば、2026年4月〜12月の範囲で試算できる。
