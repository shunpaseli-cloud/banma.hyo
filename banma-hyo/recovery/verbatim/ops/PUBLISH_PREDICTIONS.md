# 本番予想の公開手順メモ（今回は未実行・main/gh-pagesへのpushなし）

## これまでの作り方（12月28日の実績: main 9c1eb59 → ac50d46）
1. 出走表を取得（公式PDF＋NAR名）し races_<日付>.json を作る
2. vite SSR で src/calculateSnapshot.js の calculateRows を回す（validations/prev_weight_prod_deploy_20261228/run_calc.mjs）
3. apply スクリプト（validations/pipeline_deploy_20261228/apply/apply_1228.py、prev_weight_prod_deploy_20261228/apply_prevbw.py）で:
   - 現行版を public/prediction-history/<旧version>/ に丸ごと保存（recommendations / confidence-results / verified-results / feedback-inputs / results / prediction-snapshot / prediction-version）
   - 当日行を prediction-snapshot.json に差し替え、digest から version "pred-<JST時刻>-<hash12>" を作成
   - recommendations.json / confidence-results.json / public と src/data の prediction-version.json を書き出す
4. main に commit → build → gh-pages へ deploy
自動ルーチンはなく、毎回手作業だった。12月29日・30日は誰も回さなかったため本番予想が作られていない。

## 今後の公開手順（ユーザーの指示があるときだけ）
1. bash ops/run_prod_prediction_save.sh で shadow_records/prod/<YYYYMMDD>/ に保存（rows.json が calculateRows の出力そのもの）
2. main の作業コピー（新しい worktree）で、apply_prevbw.py と同じ形の apply スクリプトを作る
   入力は rows.json。前版は prediction-history に保存し、version を更新する
3. npm run build で確認 → main に commit（ユーザー承認後）
4. gh-pages は必ず「直前に fetch → 最新HEADの上に載せ直す → 通常push」。force push はしない
   （ops/lib/publish_moisture_log.sh と同じやり方。変更ファイルが予想系のJSONだけか diff で確認する）
5. 発走後に公開版を差し替えない。差し替えるときも保存済みの shadow_records は上書きしない

注意: 保存済みの rows.json は、生成時点の水分（v2 stage1。2R以前に stage2 があればそちら）を使っている。

## 重賞の差し替え（2027年1月1日 16:10 ユーザー決定「重賞は再建のを使おう」）
朝の保存（run_prod_prediction_save.sh）は、本番保存の直後に ops/prod/graded_p4_apply.py を実行し、
shadow_records/prod/<YYYYMMDD>/graded_p4_boxes.csv を新しく書く。元の races.csv・rows.json は差し替え前の本番のまま残る。
- box 列: 差し替え後の本番BOX（公開・精算に使う）
- prod_orig_box 列: 差し替え前の本番BOX
- box_source 列: prod、rebuild_p4_graded、または末尾に +fixed_horse が付いたもの（固定馬ガードが働いたレース。ops/prod/fixed_horses.json、2027年1月1日追加）
- 重賞の判定は本番保存の layer（selection_meta.is_grade）。再建 box_p4_graded.csv に無い重賞、重賞以外は本番のまま。
- 再建ファイルが無い日は全レース本番のままで、ops/runs/graded_p4/skip_<YYYYMMDD>.jsonl に記録する。

公開するとき:
1. 入力の rows.json はそのまま使わず、各レースの三連単3頭BOXを graded_p4_boxes.csv の box 列に合わせる。
   box_source が prod 以外（rebuild_p4_graded で始まるもの、+fixed_horse 付きを含む）のレースは、rows.json の selection_meta.top3 を box 列の3頭に置き換えてから apply する。
   graded_p4_boxes.csv が無い日は rows.json のまま（＝差し替え前の本番）。
2. 自信度・推奨・コメントは差し替え前の本番の値をそのまま使う（BOXの差し替えだけ）。
3. 夜の精算（settle.py）は、本番 prod_H_prev_all3 を差し替え後の box で、差し替え前を prod_orig で記録する。

## 重賞の差し替えモデルの変更（2027年1月1日 16:12 ユーザー判断）
本番の重賞は、box_p4_graded.csv のうち model 列に「P4_basebag+P3rank」を含む行のBOXだけに差し替える（環境変数 BANMA_GRADED_PROD_MODEL で変更可）。
NP_blend の行では本番を差し替えない。対象モデルの行が無い日・レースは本番のままで、ops/runs/graded_p4/skip_<YYYYMMDD>.jsonl に理由を残す。
NP_blend の行を使った重賞の差し替えは影の記録 shadow_graded_npblend として保存・精算する。
差し替えの後、data_ro/prod_scores_<YYYYMMDD>/ に graded_p4_boxes.csv と graded_p4_manifest.json を追加する（既存は上書きしない）。

## 雨帯合議BOX（2027年1月1日 19:37 ユーザー承認「本番に反映して」）
朝の保存（run_prod_prediction_save.sh）は、重賞差し替え（graded_p4_apply.py）の後に ops/prod/consensus_rain_apply.py を実行し、
shadow_records/prod/<YYYYMMDD>/consensus_rain_boxes.csv と consensus_rain_manifest.json を新しく書く。同時に、今のやり方のBOXを影 shadow_records/shadow_current_prod/<YYYYMMDD>/ に保存する。
- **公開するBOXは consensus_rain_boxes.csv の box 列（並び順は box_source=consensus_r1 のレースなら r1_order）。** graded_p4_boxes.csv より優先する。重賞行は graded_p4_boxes.csv と同じ値が入っている。
- box_source=consensus_r1 かつ changed=1 のレースは、rows.json の selection_meta.top3・box_horses・tickets を r1_order の3頭に置き換え、selection_meta.consensus_rain（mark: 雨帯合議BOX）を付け、コラムを COMMENT_BRIEF.md の型で書き直す（冒頭に【雨帯の合議BOX】）。自信度・推奨・軸は本番のまま。手本: validations/consensus_rain_prod_20270101/apply_0102_consensus.py。
- consensus_rain_boxes.csv が無い日は graded_p4_boxes.csv（それも無ければ rows.json）のまま。
- 設定 ops/prod/consensus_rain_prod.json の enabled=false（または層が disabled_layers）なら、その分は本番アプリのBOXのまま記録される（夜の精算でロールバック条件を満たすと自動で書き換わる）。
