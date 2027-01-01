#!/usr/bin/env python3
# report.md 生成（run_4filter_combos.py の出力CSVから）
import pandas as pd, json, os
OUT = os.path.dirname(os.path.abspath(__file__))
S = pd.read_csv(f'{OUT}/single_filters.csv', encoding='utf-8-sig')
C = pd.read_csv(f'{OUT}/combinations_all.csv', encoding='utf-8-sig')
J = json.load(open(f'{OUT}/_summary.json'))
P = [('train_2023_2025', 'train 2023〜2025年'), ('test_2026', '2026年確認test'), ('all', '通算')]
def cell(r, p):
    if pd.isna(r[f'{p}_hit_rate_pct']): return '—'
    return f"{int(r[f'{p}_races'])}R / {int(r[f'{p}_hits'])}的中 ({r[f'{p}_hit_rate_pct']:.2f}%) / {r[f'{p}_roi_pct']:.2f}% / 0頭{int(r[f'{p}_n_zero'])} ({r[f'{p}_zero_rate_pct']:.2f}%)"
def table(df, base_col=True):
    lines = ['| 条件 | 処理 | train 2023〜2025年 | 2026年確認test | 通算 | train・testとも回収率>100% |', '|---|---|---|---|---|---|']
    for _, r in df.iterrows():
        both = '—' if pd.isna(r['train_and_test_roi_gt100']) else ('**はい**' if r['train_and_test_roi_gt100'] else 'いいえ')
        lines.append(f"| {r['condition']} | {r['mode']} | {cell(r,'train_2023_2025')} | {cell(r,'test_2026')} | {cell(r,'all')} | {both} |")
    return '\n'.join(lines)
out = []
out.append('# 4フィルタ単独＆全組み合わせ 時系列検証（2026年12月27日）\n')
out.append('対象: 2023年1月2日〜2026年12月21日 6,979R。train 2023〜2025年 5,232R / 2026年確認test 1,747R。')
out.append('各セルは **レース数 / 的中数（的中率） / 参考回収率（3頭BOX・600円/R） / 0頭絡み数（0頭絡み率）**。')
out.append('比較の主軸は現行本番 6c468e3 のベースライン（前走5着以下除外テストと同じ基準）。本番リポジトリ・保護モデルは変更していない。\n')
out.append('## 定義\n')
out.append('- **F1 前走5着以下除外**: 前走着順≥5、または前走が完走せず（中止・失格）の馬を3頭BOX候補から外す。データ内に前走がない馬は除外しない。前走5着以下除外テストと同一ロジック。')
out.append('- **F2 前走単勝オッズ10.0倍以上除外**（ユーザー文言「前走単勝人気10倍以上」＝前走の確定単勝オッズ10.0倍以上）: 同じ馬の直近前走の単勝オッズが10.0以上なら除外。前走オッズ欠損・データ内に前走なしは除外しない。')
out.append('- F1とF2の併用は除外条件の和集合。残りが3頭以上なら残りから本番と同じ方式（≥4歳平場はPL、それ以外はスコア上位3頭、メムロボブサップ固定）で3頭BOX。')
out.append('- **補充（主定義）**: 残り3頭未満のとき、残りを全部採用し、不足分を除外馬からスコア上位順（同点は馬番順）に補充。**見送り（参考）**: 同じレースを購入しない扱い（的中0・払戻0、分母は対象レース数のまま。見送りレースは0頭絡みに数えない。前走5着以下除外テストと同じ扱い）。')
out.append('- **F3 年齢層分離**: 単独では ≤3歳 / ≥4歳平場 / 重賞 の3層を表示。組み合わせでは「≤3歳のみ」「≥4歳平場のみ」のレース切り出し（買い目は変えない）。重賞は単独表示のみ。')
out.append('- **F4 高水分切り出し**: そのレースの公式含水率 >3.0% と <=3.0% の2区分。組み合わせでは各区分のみのレース切り出し（買い目は変えない）。含水率はレースごとに変わる（同一日内で3.0%をまたぐ日が22日）ため、日単位ではなくレース単位の公式値で区分した。')
out.append('- 切り出し条件（F3・F4）の行は、その部分集合のレースだけを分母にする。各行の「同一部分集合のベースライン」は combinations_all.csv の base_* 列に併記。')
out.append('- 前走は同じ馬の当該レース日より前（strict <）の直近出走のみ。同日・未来の結果は使わない（違反0件を確認）。前走の単勝オッズ・人気はその前走レースの確定値で、当該レースの発走前に取得可能。\n')
out.append('## データ整形\n')
oi = J['odds_info']; pi = J['prev_info']
out.append(f"- スポーツナビ解析ずれ {oi['sportsnavi_misparsed']}件（人気欄に馬体重が入っていた行）は、同じローカル保存ページの「馬体重（増減） タイム … 人気 単勝オッズ」から人気・単勝オッズを再取得し、**70件すべて修正**した（各行で候補は1通り）。修正後の人気は同着オッズの1件を除きレース内オッズ順位と一致し、その1件（2026年11月29日9R スーパーチヨコ 人気3）も3頭が3.6倍で並んだ同着によるもので正しい。修正した前走を参照する後続出走は50件。")
out.append(f"- 2026年12月19〜21日の全出走（117+116+113＝346件）は単勝オッズ・人気とも欠損のまま。Web検索による補完はしていない。")
out.append(f"- ただし、12月19〜21日に出走した馬が12月21日までに再び出走した例は0件で、**前走オッズが欠損になる出走は0件**（前走あり {pi['with_prev']:,}件すべてで前走オッズあり）。このため「欠損時は除外しない」主定義と「欠損なら除外する」感度は全行で完全に同一（_sensitivity_missing_prev_odds_excluded.csv）。")
out.append(f"- データ内に前走がない出走 {pi['no_prev_in_data']:,}件（初出走など）はF1・F2とも除外しない。取消等で騎手分析データに無い5頭も前走不明として除外しない（前走5着以下除外テストと同じ）。")
mf = pd.DataFrame(J['moisture_filled'])
out.append('- 含水率欠損35R（2026年12月13日11R・12月14日12R・12月19日12R）は水分予測ログの公式実績値で補完: 12月13日 2.8%、12月14日 2.6〜2.7%、12月19日 2.4%。12月19日10Rのみログにも実績値がなく、同日他レースと同じ2.4%とした。いずれも3.0%以下なので、区分は <=3.0%。')
out.append(f"- 補完後: 含水率>3.0% {J['moisture_gt3_races']}R / <=3.0% {J['moisture_le3_races']}R。\n")
out.append('## ベースライン再現\n')
b = J['baseline']
out.append('| 期間 | レース数 | 的中 | 的中率 | 参考回収率 | 0頭絡み |\n|---|---|---|---|---|---|')
for k, lab in [('train', 'train 2023〜2025年'), ('test', '2026年確認test'), ('all', '通算')]:
    x = b[k]; out.append(f"| {lab} | {x['races']} | {x['hits']} | {x['hit_rate']:.2f}% | {x['roi']:.2f}% | {x['zero']} |")
out.append('\n指定値（通算463的中 6.63% / 83.09% / 0頭678、train 323 6.17% / 77.13% / 0頭503、test 140 8.01% / 100.93% / 0頭175）と一致。')
out.append('F1 前走5着以下除外（全層）は補充・見送りとも、train・test・通算の的中数・回収率・0頭絡み・フォールバック数が前走5着以下除外テストの結果と完全一致。')
p1 = J['p1_hits']
out.append(f"参考: 本日21:38デプロイの 204e96e（案1込み）ベースラインは通算 {p1['all']}/6,979、train {p1['train']}、test {p1['test']}。本検証の主比較軸は 6c468e3。\n")
out.append('## 単独フィルタ\n')
out.append(table(S))
out.append('\n- F1・F2はどちらも単独では、train・test・通算の的中率・回収率をベースラインより下げ、0頭絡みを増やした（補充）。見送りはさらに悪い。')
out.append('- F3 ≤3歳のみは test 回収率115.38%だが train 86.57%。≥4歳平場のみ・重賞のみは train・test とも100%未満。')
out.append('- F4 含水率>3.0%のみは通算119.05%、test 160.65%だが train 75.38%。<=3.0%のみは test 94.57%。\n')
out.append('## 全組み合わせ\n')
out.append('単独を含む全条件（combinations_all.csv、63行）。2つ組み・3つ組み・4つ組みを以下に示す。\n')
for nf, lab in [(2, '2つ組み'), (3, '3つ組み'), (4, '4つ全部')]:
    out.append(f'### {lab}\n')
    out.append(table(C[C.n_filters == nf]))
    out.append('')
both = C[C.train_and_test_roi_gt100 == True]
out.append('## 判断\n')
out.append(f"- **trainと2026年testの両方で回収率100%超えとなったのは {len(both)} 条件のみ**: " + '、'.join(f"{r['condition']}（{r['mode']}）" for _, r in both.iterrows()) + '。')
for _, r in both.iterrows():
    out.append(f"  - train {int(r['train_2023_2025_races'])}R / {int(r['train_2023_2025_hits'])}的中 ({r['train_2023_2025_hit_rate_pct']:.2f}%) / {r['train_2023_2025_roi_pct']:.2f}% / 0頭{int(r['train_2023_2025_n_zero'])} ({r['train_2023_2025_zero_rate_pct']:.2f}%)；test {int(r['test_2026_races'])}R / {int(r['test_2026_hits'])}的中 ({r['test_2026_hit_rate_pct']:.2f}%) / {r['test_2026_roi_pct']:.2f}% / 0頭{int(r['test_2026_n_zero'])} ({r['test_2026_zero_rate_pct']:.2f}%)；通算 {int(r['all_races'])}R / {int(r['all_hits'])}的中 ({r['all_hit_rate_pct']:.2f}%) / {r['all_roi_pct']:.2f}% / 0頭{int(r['all_n_zero'])} ({r['all_zero_rate_pct']:.2f}%)。")
out.append('  - ただし同じ部分集合（≤3歳 × 含水率>3.0%、フィルタなし）のベースラインは train 93R / 2的中 (2.15%) / 86.52% / 0頭10、test 108R / 8的中 (7.41%) / 189.29% / 0頭19、通算 201R / 10的中 (4.98%) / 141.74% / 0頭29。F1適用で通算的中は10のまま（train +3、test −3）、test回収率は189.29%→109.35%に低下。')
out.append('  - 的中は train 5件・test 5件だけで、最大払戻1件を除くと train 55.73%、test 59.85% まで落ちる。train の100.43%も僅差で、1件の高配当に依存している。')
out.append('  - 同じ条件の見送り版は train 100.43% だが test 69.91%（2的中）。')
out.append('  - 対象は通算201R（全体の約2.9%）で、≤3歳かつ高水分のレースだけを買う切り出し。全レースを買う運用の改善ではない。')
out.append('- test だけで回収率100%を超える条件（ベースライン、F4>3.0%、≤3歳のみ、≤3歳×>3.0%、≤3歳×<=3.0%、≥4歳平場×>3.0%、F1×F2×≥4歳平場×>3.0% など）は、いずれも train が100%未満。train だけで100%を超える F2×>3.0%（train 123.01%）や F2×≥4歳平場×>3.0%（train 246.27%）は test で 51.07% / 66.43% に落ち、再現しない。')
out.append('- F1・F2の除外は、単独でも組み合わせでも、全層・<=3.0%・≤3歳全体・≥4歳平場全体では的中率・回収率をベースラインより下げる傾向。見送り版はすべて補充版以下。')
out.append('- 結論: train・test双方で回収率100%超えは1条件あるが、的中5件ずつ・高配当1件依存・部分集合ベースラインより test 回収率が低い、という点から再現性のある改善とは判断しない。本番反映は推奨しない。\n')
out.append('## 保護対象\n')
pa = J['protected_after']
for p, h in pa.items():
    if 'learned_model' in p and 'jockey_penalty' in p:
        out.append(f"- {os.path.basename(p)}: {h} （前後一致）")
out.append(f"- 監視対象（保護モデル3ファイル×2リポジトリ、正本水分ログ、入力CSV・スクリプト）の sha256 は実行前後で一致: {J['unchanged']}。")
g = J['git_after']
out.append(f"- 参照リポジトリ HEAD: 6c468e3 側 {g['penalty_repo(6c468e3)']['HEAD'][:7]}、204e96e 側 {g['proposal1_repo(204e96e)']['HEAD'][:7]}（前後一致）。\n")
out.append('## ファイル\n')
out.append('- run_4filter_combos.py / single_filters.csv / combinations_all.csv / report.md')
out.append('- 補助: _horse_prev_odds.csv（各出走の前走日・前走着順・前走単勝オッズ・前走人気）、_sportsnavi70_fixed.csv、_moisture_filled.csv、_sensitivity_missing_prev_odds_excluded.csv、_summary.json')
open(f'{OUT}/report.md', 'w', encoding='utf-8').write('\n'.join(out) + '\n')
print('report written', len(out))
