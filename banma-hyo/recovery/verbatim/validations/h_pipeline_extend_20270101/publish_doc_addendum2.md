

## 静的H 追記2（1月1日 22時台、ラムダ）

- **朝の流れ**: `run_prod_prediction_save.sh` は、consensus_rain_apply のあとに `ops/h_daily/run_h_static_morning.py` → `ops/prod/h_static_apply.py` を実行する。run_h_static_morning.py は次の4つを順に行う。
  1. 前日までの開催日の結果を日次JSONにする（`ops/h_daily/build_official_daily.py`）。出力先は `ops/h_daily/official_daily/obihiro_daily_<YYYYMMDD>.json`。材料は競走成績ページで、月次ZIPと同じ tables 形式にする。1月分の公式月次ZIPが出るまでの代わり。
  2. ≤3歳の静的Hを計算する（run_h_daily.py）。月次ZIPが取れなくても止めない。前日の結果が無いときは、manifest に provisional=true と missing_result_days を記録する。
  3. ≥4歳平場を計算する。ラムダ2の `age4flat_daily.py` を `--official-json` 付きで呼び、`ops/h_daily/out/<日付>/age4flat_scores.csv` に出す（12Rのカウントダウン平場も含む）。`--fetch-official` は使わない（1月分の月次ZIPは当面出ないため）。
  4. 影(a) を保存する（`ops/prod/age4flat_h2m_minus_shadow.py`）。保存先は `shadow_records/shadow_age4flat_h2m_minus/<日付>/`。
- **夜の流れ**: `run_shadow_settle.sh` は settle.py のあとに `build_official_daily.py --date <当日> --fetch` を実行し、翌朝用の日次JSONを作る。
- **精算**: settle.py は次を記録する。
  - shadow_age4flat_static_h、shadow_age4flat_h2m_minus_exp、shadow_age4flat_h2m_minus_roll。この3つは ≥4歳平場の行だけを差し替え、ほかの層は本番のまま。
  - `ops/prod/h_static_published/<日付>.json` がある日は、その公開BOXで本番を精算し、切り替え前を shadow_pre_h_static として残す。
- **1月2日を静的Hで公開する手順（ユーザーがBかCを選んだとき）**:
  - コマンド: `bash ops/h_static_publish_20270102/publish.sh B`（または C）。
  - 実行する内容:
    1. 時刻を確認する（12:30 JSTを過ぎたら止める）。
    2. 保護ファイルの sha256 を確認する。
    3. main を新しく clone する（HEAD が 529d657 でなければ止める）。
    4. 差し替える。コラムは comments_B.json / comments_C.json（COMMENT_BRIEF の型、303〜329字）。
    5. build する。
    6. テスト26本を回す（既知の6本以外が失敗したら止める）。
    7. main に通常 push する。
    8. gh-pages に通常 push する（force push はしない）。
    9. 公開したことを示す印（h_static_published/20270102.json）を書く。
    10. h_static_prod.json を enabled=true・variant にする（1月3日の朝から静的H）。
    11. publish_result.json に次を残す：版、main と gh-pages のコミット、BOXの新旧表、テスト結果。
  - `--dry-run` を付けると、テストまでで止まる。
  - 朝の本番生成の h_static_boxes.csv が前夜の試運転とBOXが違うときは止まる（コラムを書き直す必要があるため）。
- **≥4歳平場の注意**: 1月2日の yhat 2.5046 は、class_up の重みの境目（2.5）のすぐ上にある。朝の予報の更新で2.5を下回ると、重みが0.5から0.25に変わり、BOXが変わることがある。
