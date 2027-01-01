# layer_hybrid_p4 の影記録への組み込み

確認時刻: 2027年1月1日 16時09分（日本時間）

- 変更: prod/added_shadows_save.py（既定に layer_hybrid_p4 を追加、--only layer_hybrid）、prod/added_shadows_settle.py（KINDS に layer_hybrid_p4 → shadow_layer_hybrid_p4、3頭BOX600円の確認、試運転を正式台帳へ入れない確認）。新規 prod/layer_hybrid_shadow.py。
- 変更前のコピー: このフォルダ（SHA256SUMS）。h2_shadows.py と2本の .sh は変更なし。
- 再建 daily が無い場合: 保存せず ops/runs/layer_hybrid_p4/skip_<YYYYMMDD>.jsonl に記録し、skipped を返す（終了コード0）。
- 試運転: shadow_records/_dryrun/layer_hybrid_p4_20270101/。1月2日 12R 保存、P4使用8R、BOX変更6R、前回 shadow_out と 12/12 一致。再実行は already_saved。
- 既存4種: 12月28日〜30日の保存内容は以前の試運転と一致（保存時刻・パスのみ差）。
- ledger: shadow_records/settle/ は未作成のまま。_dryrun/settle/ledger.csv は sha256 不変（76行）。
- 保護モデル475ファイルの sha256 一致。使用量 20.6%。公開・git push なし。

## salvage候補
- 1月2日以降の影の記録で、layer_hybrid_p4 と本番アプリ、既存4種を並べて的中数と回収率を比べる。
