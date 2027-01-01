#!/usr/bin/env python3
# -*- coding: utf-8 -*-
import json, pandas as pd
M = pd.read_csv('candidate_metrics.csv')
M.to_csv('auc_by_candidate.csv', index=False, encoding='utf-8-sig')  # placeholder replaced below
A = M[['candidate', 'period', 'layer', 'auc_top3', 'within_race_pair_acc']]
A.to_csv('auc_by_candidate.csv', index=False, encoding='utf-8-sig')
info = json.load(open('_run_info.json'))
SEL = info['selection']
PER = [('inner_val_2025', '2025年内部検証'), ('train_2023_2025', 'train（2023〜2025年）'), ('test_2026', '2026年test'), ('all_2023_2026', '通算（2023〜2026年）')]
LAY = ['≤3歳', '≥4歳平場', '重賞', '3層合計']
MAIN = ['A_H_prev_all3', 'B1_band4_features', 'B2_band4_weights', 'C1_kernel', 'C2_slope_interactions', 'C3_none', 'C3_band4_onehot', 'C3_cont_m', 'C3_band4_onehot_only', 'C3_cont_m_only']
REF = ['C3_none_forced_alpha', 'C3_band4_onehot_forced_alpha', 'C3_cont_m_forced_alpha', 'C3_band4_onehot_only_forced_alpha', 'C3_cont_m_only_forced_alpha']
SHORT = {'A_H_prev_all3': 'A 現行 H_prev_all3', 'B1_band4_features': 'B1 4バンド馬別成績', 'B2_band4_weights': 'B2 4バンド別重み', 'C1_kernel': 'C1 連続カーネル', 'C2_slope_interactions': 'C2 傾き＋連続交互作用'}
def nm(c): return SHORT.get(c, c)
def cell(r):
    return f"{int(r.hits)}（{r.hit_rate_pct:.2f}%）/ {r.roi_pct:.2f}% / {int(r.zero)}"
def table(cands, per, layers=LAY):
    lines = ['| 層 | R | ' + ' | '.join(nm(c) for c in cands) + ' |', '|---|---:|' + '---|' * len(cands)]
    for L in layers:
        sub = M[(M.period == per) & (M.layer == L)].set_index('candidate')
        lines.append(f'| {L} | {int(sub.loc[cands[0]].races)} | ' + ' | '.join(cell(sub.loc[c]) for c in cands) + ' |')
    return '\n'.join(lines)
def auc_table(cands, per):
    lines = ['| 層 | ' + ' | '.join(nm(c) for c in cands) + ' |', '|---|' + '---|' * len(cands)]
    for L in LAY:
        sub = M[(M.period == per) & (M.layer == L)].set_index('candidate')
        lines.append(f'| {L} | ' + ' | '.join(f'{sub.loc[c].auc_top3:.4f} / {sub.loc[c].within_race_pair_acc:.4f}' for c in cands) + ' |')
    return '\n'.join(lines)

def get(c, per, L='3層合計'):
    return M[(M.candidate == c) & (M.period == per) & (M.layer == L)].iloc[0]

out = []
w = out.append
w('# ばん馬表 連続水分特徴と4バンド帯別モデルの比較検証（2026年12月28日）')
w('')
w('作業場所: `/home/workdir/banma-hyo/validations/continuous_moisture_feature_20261228/`（隔離）。本番リポジトリと保護モデル3ファイルは読み取りのみ。push・デプロイなし。')
w('再現: `python3 build_features.py && python3 run_continuous_moisture.py && python3 make_report.py`。')
w('')
w('## 結論')
b1 = {p: get('B1_band4_features', p) for p, _ in PER}
c1 = {p: get('C1_kernel', p) for p, _ in PER}
c2 = {p: get('C2_slope_interactions', p) for p, _ in PER}
a = {p: get('A_H_prev_all3', p) for p, _ in PER}
w(f"- **連続水分特徴（C1・C2・C3）は、現行 `H_prev_all3` も4バンド帯別の B1 も上回らない。連続水分を帯分けせず入れる採用候補はなし。**")
w(f"- **B1（4バンド同帯の馬別過去成績を追加）だけが、2025年内部検証・train・2026年test・通算のすべてで基準Aを上回った。** 通算 {int(a['all_2023_2026'].hits)}→{int(b1['all_2023_2026'].hits)}的中（{a['all_2023_2026'].hit_rate_pct:.2f}%→{b1['all_2023_2026'].hit_rate_pct:.2f}%）、回収率 {a['all_2023_2026'].roi_pct:.2f}%→{b1['all_2023_2026'].roi_pct:.2f}%、0頭絡み {int(a['all_2023_2026'].zero)}→{int(b1['all_2023_2026'].zero)}。2026年test は {int(a['test_2026'].hits)}→{int(b1['test_2026'].hits)}的中、回収率 {a['test_2026'].roi_pct:.2f}%→{b1['test_2026'].roi_pct:.2f}%（0頭絡みは {int(a['test_2026'].zero)}→{int(b1['test_2026'].zero)} で +1）。2025年内部検証は {int(a['inner_val_2025'].hits)}→{int(b1['inner_val_2025'].hits)}的中。差はすべて再計算対象の ≤3歳 由来。")
w(f"- C1（連続水分カーネル、h=1.0）は 2025年内部検証 {int(c1['inner_val_2025'].hits)}的中（+1）、train {int(c1['train_2023_2025'].hits)}（+1）、2026年test {int(c1['test_2026'].hits)}（±0、回収率 {c1['test_2026'].roi_pct:.2f}%、0頭絡み {int(c1['test_2026'].zero)}）、通算 {int(c1['all_2023_2026'].hits)}（+1）。改善は小さく、B1 には届かない。")
w(f"- C2（傾き）は選定結果がほぼ基準と同じで、train {int(c2['train_2023_2025'].hits)}（−1）、通算 {int(c2['all_2023_2026'].hits)}（−1）。交互作用を含む variant は2025年内部検証で基準を下回り選ばれなかった。")
w('- B2（4バンド別に重みを学習）は強い正則化が選ばれ、基準とほぼ同じ（通算 +1的中、2026年test ±0）。')
w('- C3（GBDT）は、どの特徴セットでも2025年内部検証で最良が α=0（基準のまま）だった。α>0 に限った参考候補も2025年内部検証ではすべて基準を下回る。帯分け one-hot と連続水分の純粋差も、GBDT では採用につながる差にならなかった。')
w('- 注意: B1 の改善幅は通算 +15的中だが、2025年内部検証では +1的中にとどまる。前回の馬別×含水率4帯の調査でも、train で定義した馬別の帯適性は2026年にほとんど再現しなかった。B1 を採用候補として扱うなら、追加の前向き確認が望ましい。今回は本番へ反映していない。')
w('')
w('## 現行モデルでの水分の使われ方')
w('- `learnCore.js` の `featureVec` は、特徴 `est_moist` に **気象からの推定水分**（`estimateMoisture(date)`、無ければ1.6）を入れる。NAR公式の当日測定値ではない。過去走の水分帯 `same_moist_bucket_*` も同じ推定水分で、`moistBucket` は3分割（<1.5 / 1.5〜3 / ≥3）。表示用の4バンド（`selectionReason.js`、1.5 / 1.8 / 3.0）とは別。')
w('- 交互作用: `moist_x_body = est_moist × 前走公式馬体重`、`moist_x_sled = est_moist × 橇重量`。この2つは馬ごとに変わるのでレース内順位に効く。`est_moist` 単体はレース内で全馬同値。')
w('- モデル切替: `learnScore.js` の `modelFor` は、ゲート水分（公式実測 > v2保存値 > v1推定）が `learned_model_rain.json` の閾値 1.8% 以上なら雨モデル。≤3歳の y-signals p9（`learned_model_y_signals_p9.json`）は ≥3.0% で heavy 交互作用モデル（[x, x] の72列）、≥1.8% で雨モデル、それ以外は通常モデル。追加7信号の `wet_x_class_up` も ≥1.8% の判定を使う。')
w('- **スカラー定数不変性**: 線形スコアは標準化した特徴の加重和なので、レース内で全馬同じ値（当日水分そのもの）を足しても、各馬のスコア差は変わらず順位も変わらない。今回、modeled 3,795R の raw に公式水分 `m_t` をそのまま足して確認したところ、raw の順位が変わったレースは 0R。最終BOXが変わったのは2Rだけで、これは `max(raw, 0.001)` の下限クリップがある26Rに由来する例外。したがって連続水分が順位に効くのは、馬ごとの特徴との積・馬ごとの過去水分プロファイルとの照合を通じてだけ。C1〜C3 はこの形で設計した。')
w(f"- 参考: modeled 行の `est_moist` と公式水分の相関は {pd.read_pickle('_modeled_rows_features.pkl')[['est_moist','m_off']].corr().iloc[0,1]:.3f}、完全一致は {(pd.read_pickle('_modeled_rows_features.pkl').est_moist.sub(pd.read_pickle('_modeled_rows_features.pkl').m_off).abs() < 1e-9).mean()*100:.1f}%。")
w('')
w('## 設計と時系列分離')
w('- 対象: 2023年1月2日〜2026年12月21日の 6,979R。基準A `H_prev_all3` は train 318的中（6.08%）/ 77.74%、2026年test 138的中（7.90%）/ 123.57%、通算 456的中（6.53%）/ 89.21% を完全再現。')
w('- 再計算できるのは ≤3歳 の modeled 3,795R のみ（前回までの検証と同じ engine）。≥4歳平場・重賞、および保存スナップショット等の ≤3歳 151R は基準Aのまま固定。そのため層別の差は ≤3歳 にしか出ない。')
w('- 追加特徴は基準の raw スコアに `Σ β_j z_j` として足し、その後の下限クリップ・連勝ペナルティ・低信頼騎手ペナルティは本番と同じ。β はレース内 Plackett–Luce（1〜3着順）尤度＋L2 で推定。')
w('- 選定: 2023〜2024年で学習し、2025年内部検証（1,656R）の ≤3歳 的中数 → 回収率 → 0頭絡みの少なさ で variant と L2（C1 は帯幅 h、C3 は木の深さと葉の最小件数と α）を選んだ。2026年は選定に使っていない。')
w('- 評価モデル: 2025年以前のレースは内部学習モデル（2023〜2024年学習。2025年は学習外）、2026年は選んだ設定で 2023〜2025年 train により再学習したモデル。通算は両者の合成。train（2023〜2025年）の成績は 2023〜2024年分が学習内。')
w('- Point-in-time: 馬別の過去成績は同一馬の「当該レース日より前の開催日」の出走だけ（同日先行レースも含めない）。馬体重は前走公式馬体重（`H_prev_all3` の設計行列）。当日計量馬体重は不使用。水分は NAR公式の当日測定含水率（前回の馬別×含水率4帯調査と同じ系列、欠損0）。過去走の水分もそのレースの公式測定値。')
w('- 4バンド: dry <1.5%、mid 1.5〜1.8%、wet 1.8〜3.0%、heavy ≥3.0%。')
w('')
w('### 選定された設定')
for k in MAIN[1:]:
    s = SEL.get(k, {})
    w(f'- {k}: ' + json.dumps({kk: s[kk] for kk in s if kk not in ('std', 'cols')}, ensure_ascii=False))
for k in REF:
    s = SEL.get(k, {})
    w(f'- {k}（参考）: ' + json.dumps(s, ensure_ascii=False))
w('')
w('候補の中身:')
w('- B1: 4バンド同帯の過去着順スコア・3着内率（ベイズ平滑化 k=3、事前平均は馬自身の全過去平均）と件数。選定 variant は `fin_top3_n`（平滑化着順スコア・3着内率・件数）、L2=1000。')
w('- B2: 帯ごとに B1 差分特徴（または馬特徴）の重みを別々に PL 学習。選定は `band_feats`、L2=3000。')
w('- C1: 過去全走を `exp(-((m_t − m_i)/h)^2)` で加重した着順スコア・3着内率の、馬全体平均との差。h ∈ {0.5, 1.0, 1.5}。選定 h=1.0、L2=300。')
w('- C2: 馬別の「水分1%あたり着順スコア傾き」（分母リッジ0.5、件数収縮 n/(n+5)）×（m_t − 馬の過去平均水分）、および m_t × 前走馬体重・橇重量・last5平均・年齢。選定は傾きのみ、L2=300。')
w('- C3: HistGradientBoosting の3着内分類。基準スコアと馬特徴に、水分なし / 4バンド one-hot / 連続水分 m_t を加えて比較し、標準化予測 × α を raw に加算。LightGBM は未導入のため sklearn の GBDT を使用。')
w('')
w('指標の表記: 的中数（的中率）/ 参考回収率（600円/R、三連単3頭BOX）/ 0頭絡み数。')
for per, lab in PER:
    w('')
    w(f'## {lab}')
    w('')
    w(table(MAIN, per))
    w('')
    w('AUC（3着内 vs それ以外、全出走馬プール）/ レース内ペア一致率:')
    w('')
    w(auc_table(MAIN, per))
w('')
w('## 参考: C3 で α>0 に限った場合（2025年内部検証で α>0 の中から選定。採用判定には使わない）')
for per, lab in PER:
    w('')
    w(f'### {lab}')
    w('')
    w(table(['A_H_prev_all3'] + REF, per, ['≤3歳', '3層合計']))
w('')
w('## 基準Aとのレース単位の差（合成評価）')
w('')
S = pd.read_csv('race_diff_summary_vs_base.csv')
w('| 候補 | 期間 | 新たに的中 | 的中を失った | 差 | BOX変更R |')
w('|---|---|---:|---:|---:|---:|')
for r in S.itertuples():
    if r.candidate in MAIN[1:]:
        w(f'| {r.candidate} | {r.period} | {r.gained} | {r.lost} | {r.net:+d} | {r.box_changed} |')
w('')
w('## 保護確認')
pa = json.load(open('protected_after.json'))
w('保護モデル3ファイルの sha256 は作業前後で一致し、既知の値とも一致:')
seen = set()
for p, v in pa.items():
    f = p.split('/')[-1]
    if f in seen: continue
    seen.add(f)
    w(f"- `{f}` {v['sha256']}（unchanged={v['unchanged']}）")
w('照合した複製は pipeline_deploy_20261228 / proposal1_prod_20261227 / prev_weight_prod_deploy_20261228 の各 repo（計9ファイル、すべて unchanged）。')
w('')
w('## ファイル')
for f, d in [('build_features.py', '連続水分・4バンド特徴の構築（発走前）'), ('run_continuous_moisture.py', '学習・選定・評価'), ('make_report.py', '本レポート生成'), ('engine.py', '基準 H_prev_all3 の再計算エンジン（前回検証から複製）'), ('candidate_metrics.csv', '全候補の期間×3層別＋合計の成績、AUC'), ('auc_by_candidate.csv', 'AUC とレース内ペア一致率'), ('selection_search_inner_val2025.csv', '2025年内部検証での全探索点'), ('race_boxes_by_candidate.csv', 'レース別BOX・的中・払戻'), ('race_diffs_vs_base.csv', 'レース別の基準との差'), ('race_diff_summary_vs_base.csv', '基準との得失集計'), ('protected_before.json / protected_after.json', '保護ファイルの sha256'), ('run.log', '実行ログ')]:
    w(f'- `{f}`: {d}')
open('report.md', 'w').write('\n'.join(out) + '\n')
print('report written', len(out))
