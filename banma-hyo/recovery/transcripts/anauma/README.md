# ホール（ばんえい穴馬探索）復旧メモ 2027-01-01
- main_session_full.jsonl: メイン会話の全記録（ReadTranscript 書き出し）
- ホールの成果物はすべて /workspace/anauma/ にあり、消失なし（hit_loop/v2 の v5d_TIOP まで現存）。
- /home/workdir に置いた自作ファイルは無し。/home/workdir は入力データの読み込み元としてのみ参照していた。
  旧スクリプト(run.py, run2.py, daily3_box.py, enum_sanrenpuku1.py 等17件)が
  /home/workdir/banma-hyo/frontend/src/data/ の umanity_*.json / results_from_pdf.json を読んでいた。
  これらはラムダ側（ばん馬表本体）のデータで、ホールの復旧対象外。results_from_pdf.json は /workspace/banma_src_* に写しあり、umanity_*.json の写しは見つからず。
- 現行の的中率ループ(hit_loop/v2)の入力 /workspace/banma_confidence_backtest_2023_2026/canonical_races.json は現存。
