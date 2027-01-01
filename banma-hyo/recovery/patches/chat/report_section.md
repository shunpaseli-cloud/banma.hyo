## 仕上げの回（1月1日 23:3x 日本時間）

MANIFEST は 235 行（見出しを除く）。元のパスは 220 件で、同じパスの最後の行で数えると full 192、partial 28。MANIFEST に載せた復元先はすべて実在する。

| 区分 | full | partial |
|---|---:|---:|
| 直下（behavior_norms.md） | 1 | 0 |
| ops（comments を除く） | 28 | 2 |
| ops/comments | 4 | 0 |
| shadow_records | 29 | 5 |
| validations | 130 | 21 |
| 合計 | 192 | 28 |

### この回で置いたもの
- `validations/consensus_box_20270101/report.md.recovered_from_chat.md`：最初の版。report.md の Read 表示が途中で省略されており、年別の表まで。partial。
- `validations/consensus_box_20270101/report.md.recovered_from_chat.v2.md`：40e1d9e9 line 260 の `sed -n 1,110p report.md` は省略がなく、110行で salvage候補の4項目まで続いていた。README と summary_overall_layers.csv の表示、報告メッセージも付けた。full としたが、110行目より後があったかは記録に行数がなく確かめられない。結論は本命なし。salvage候補の筆頭は雨帯（発走前水分1.8〜2.9）だけの R1 で、1,992R・167的中・126.92%（基準 151的中・108.23%）。
- `validations/opp_strength_retrain_20261228/report.md.recovered_from_chat.md` と `.v2.md`：再構成。v2 は head -60 の表示（a55cb721 line 25、選定結果の表の途中まで）に、サブエージェントの最終報告（896d19a4 line 164）と報告メッセージ（main_session_full line 9049）を足した。元の report.md は 152,044 バイトで、全文は残っていない。partial。結論は不採用、現行 H_prev_all3 を維持。

### 会話の添付フォルダ
添付の txt のうち、保存済みの記録と中身が一致しないものは 289 件。そのうち対象の shadow_records や検証レポートの本文を含むものは見つからなかった。大きい txt はメイン会話の複製（01MB8PX6PYVV67SY23KVZ75W7P.txt は main_session_full.txt と同一）。1月1日の md は1月2日の出走表で、消失ファイルではない。zip 82件の一覧にも対象ファイルはなかった。

### 戻せなかったもの（理由）
- opp_strength_retrain_20261228/report.md の61行目以降：表示は先頭60行だけで、以降は記録にない。最終報告で内容は追えるが、原文ではない。
- y_heavyint_forward_20261220、roi_filter_selpick_20261220、miss_deep_dive_20261228 の report.md：表示が途中で省略されているか、先頭だけ。miss_deep_dive は部品の _tbl_*.md が残っていない。
- shadow_records の horse_scores.csv（先頭4行だけ）、12月29日 prod/races.csv、12月30日 prod/races.csv のヘッダーと R01、ledger.csv の12月30日以降、graded_p4_boxes_publish.csv（先頭5行）、baseline_agreement_by_race.csv（ヘッダーだけ）、h_static_boxes.csv（元の列ではなく派生列の表示）：表示された範囲しか記録にない。
- ops/prod/consensus_rain_apply.py の欠けた範囲、graded_p4_apply.py のガード本体（推定で補った再構成）。
- 再建ボットの元データ6ファイル：後回しのまま。

保護モデル3つの sha256 は、/workspace/banma-hyo/app/frontend/src/data/ と /workspace/banma-hyo-recover-main/frontend/src/data/ の6ファイルとも変わっていない（e657cd39…、5194e13b…、470165d1…）。/home/workdir は存在しない。削除・上書き・公開はしていない。

