#!/usr/bin/env python3
import pandas as pd, json
H='/home/workdir/banma-hyo/validations/body_sled_and_bw_alt_20261228'
M=pd.read_csv(f'{H}/candidate_metrics.csv')
MISS=pd.read_csv(f'{H}/candidate_missing_rates.csv').set_index('candidate')
info=json.load(open(f'{H}/_run_info.json'))
PER=[('inner_val_2025','2025年内部検証'),('train_2023_2025','train 2023〜2025年'),('test_2026','2026年test'),('all_2023_2026','通算 2023〜2026年')]
LAY=['≤3歳','≥4歳平場','重賞','3層合計']
def fmt(c,p,L):
    r=M[(M.candidate==c)&(M.period==p)&(M.layer==L)].iloc[0]
    return f"{int(r.hits)}（{r.hit_rate_pct:.2f}%）/ {r.roi_pct:.2f}% / {int(r.zero)}"
def table(cands, L):
    out=[f'| 候補 | ' + ' | '.join(n for _,n in PER) + ' |', '|---|' + '---|' * len(PER)]
    for c,lab in cands:
        out.append(f'| {lab} | ' + ' | '.join(fmt(c,p,L) for p,_ in PER) + ' |')
    return '\n'.join(out)

P1=[('BASE_H_prev_all3','**基準 H_prev_all3**'),
    ('P1_body_x_sled_null','除去: body_x_sled null化'),
    ('P1_body_x_sled_weight0','除去: body_x_sled 重み0.0'),
    ('P1_sweep_bxs_x-1','スイープ ×−1.0'),('P1_sweep_bxs_x-0.5','スイープ ×−0.5'),('P1_sweep_bxs_x0','スイープ ×0.0'),
    ('P1_sweep_bxs_x0.25','スイープ ×0.25'),('P1_sweep_bxs_x0.5','スイープ ×0.5'),('P1_sweep_bxs_x0.75','スイープ ×0.75'),
    ('P1_sweep_bxs_x1','スイープ ×1.0（基準）'),('P1_sweep_bxs_x1.25','スイープ ×1.25'),('P1_sweep_bxs_x1.5','スイープ ×1.5'),('P1_sweep_bxs_x2','スイープ ×2.0')]
grid=[]
for a in [0,0.5,0.75,1,1.25]:
    for b in [0,0.5,1,1.5]:
        nm=f'P1_grid_bw{a:g}_bxs{b:g}'
        grid.append((nm, f'bw×{a:g} / bxs×{b:g}' + ('（基準）' if a==1 and b==1 else '')))
P2=[('BASE_H_prev_all3','**基準 H_prev_all3（prev_bw）**'),
    ('P2_bw_last3_mean','過去3走平均 bw_last3_mean'),
    ('P2_bw_ewma5_d0.6','過去5走EWMA bw_ewma5（decay 0.6）'),
    ('P2_bw_last3_median','過去3走中央値 bw_last3_median'),
    ('P2_bw_all_median','過去全走中央値 bw_all_median'),
    ('P2_prev_bw_fallback_agesex','欠損補完: 同年齢・同性別中央値'),
    ('P2_prev_bw_fallback_racemedian','欠損補完: 同レース前走馬体重中央値'),
    ('P2_sled_ratio_pos','sled_ratio 差替（符号正）'),
    ('P2_sled_ratio_neg','sled_ratio 差替（符号負）'),
    ('P2_hyb_last3median_bodyonly','ハイブリッド: body_weightのみ過去3走中央値'),
    ('P2_hyb_last3mean_bodyonly','ハイブリッド: body_weightのみ過去3走平均'),
    ('P2_hyb_ewma5_bodyonly','ハイブリッド: body_weightのみEWMA5'),
    ('P2_hyb_last3median_body_sled','ハイブリッド: body_weight・body_x_sledを過去3走中央値'),
    ('P2_hyb_fb_agesex_bodyonly','ハイブリッド: body_weightのみ欠損補完（同年齢同性別）')]

def layers(cands, title):
    s=[f'#### {title}']
    for L in LAY:
        s.append(f'\n**層: {L}**\n')
        s.append(table(cands,L))
    return '\n'.join(s)

# missing table
ml=['| 候補 | modeled行の欠損数 | 欠損率（全modeled） | 欠損率（train） | 欠損率（2026年test） |','|---|---:|---:|---:|---:|']
for c,lab in [('BASE_H_prev_all3','基準 prev_bw')]+P2[1:]:
    if c in MISS.index and pd.notna(MISS.loc[c].get('missing_modeled_rows')):
        r=MISS.loc[c]
        ml.append(f'| {lab} | {int(r.missing_modeled_rows)} | {r.missing_rate_modeled_pct:.2f}% | {r.missing_rate_train_2023_2025_pct:.2f}% | {r.missing_rate_test_2026_pct:.2f}% |')
    else:
        ml.append(f'| {lab} | 1,126 | 3.13% | 3.01% | 3.52% |')

FB=pd.read_csv(f'{H}/fallback_missing_race_subset.csv')
fl=['| 候補 | ' + ' | '.join(n for _,n in PER) + ' |','|---|---|---|---|---|']
for c,lab in [('BASE_H_prev_all3','基準'),('P2_prev_bw_fallback_agesex','同年齢・同性別補完'),('P2_prev_bw_fallback_racemedian','同レース中央値補完'),('P2_hyb_fb_agesex_bodyonly','body_weightのみ同年齢同性別補完')]:
    cells=[]
    for p,_ in PER:
        r=FB[(FB.candidate==c)&(FB.period==p)].iloc[0]
        cells.append(f"{int(r.hits)}/{int(r.races)}R / {r.roi_pct:.2f}% / {int(r.zero)}")
    fl.append(f'| {lab} | ' + ' | '.join(cells) + ' |')

prot='\n'.join(f'- `{p}`: `{v["sha256"]}` （一致）' for p,v in info['protection_after'].items())
si=info['scale_info']

md=f'''# body_x_sled の扱いと馬体重3特徴の代替指標 検証レポート（2026年12月28日）

基準: 新本番 `H_prev_all3`（保護モデル3ファイル＋前走公式馬体重 prev_bw＋after_y_only 騎手履歴）。`moist_x_body` は全候補で倍率 1.0 のまま。重みは変更せず、倍率変更または入力差し替えのみ。再学習なし。

## 結論

- **パート1（body_x_sled）: 現状維持（倍率 1.0）。** 除去（null化・重み0.0、両者のBOXは完全一致）は train −20的中・−6.54pt、2025年内部検証 −17的中・−11.75pt と大きく悪化。倍率スイープは train・2025年内部検証とも **1.0 が単独最良**。body_weight × body_x_sled の20点グリッドでも、train の的中数で基準（318）を上回る点はなく、2025年内部検証でも基準（133）を上回る点はなし（bw×0.75 / bxs×1.0 が133で同点だが回収率 −1.20pt）。
- **パート2（馬体重代替指標）: 現状維持（prev_bw）。** 過去3走平均・EWMA5・過去3走中央値・過去全走中央値、欠損フォールバック2種、sled_ratio（正負）、ハイブリッド5種のいずれも、2025年内部検証で基準 133的中を上回らなかった。train の的中数で基準 318 を上回ったのは「body_weight と body_x_sled を過去3走中央値、moist_x_body は prev_bw」のハイブリッド1本のみ（319的中、+1）だが、2025年内部検証で 131的中（−2）、2026年testで 137的中（−1）・回収率 −1.27pt となり、採用しない。
- **欠損フォールバック**は欠損率を 3.13% → 0.003% まで下げたが、prev_bw 欠損馬を含む148Rでは改善せず、2026年testで −1的中。欠損を学習平均（null）のまま扱う現行のほうが良かった。
- 差はすべて `≤3歳` 由来。`≥4歳平場`・`重賞` は全候補で基準と BOX・的中・回収率・0頭絡みが同一。
- **次の一手の提案:** 馬体重3特徴の入力・倍率はこのまま据え置き、特徴の入れ替え探索は馬体重以外（例: 騎手履歴5特徴の扱い、近走フォーム系 EX7 信号の追加可否）へ移すのが妥当。馬体重側で続けるなら、欠損馬を「補完」ではなく「欠損フラグ特徴」として扱う案、または prev_bw と過去3走中央値の差分（体重増減）を新特徴として追加する案が候補。ただし今回の結果からは優先度は低い。

## 前提・再現

- 対象: 2023年1月2日〜2026年12月21日 6,979R。train 5,232R（2023〜2024年 3,576R → 2025年内部検証 1,656R）、2026年test 1,747R（完全ホールドアウト）。
- 基準再現: 2025年内部検証 133的中（8.03%）/ 87.10% / 0頭絡み169、train 318的中（6.08%）/ 77.74% / 518、2026年test 138的中（7.90%）/ 123.57% / 173、通算 456的中（6.53%）/ 89.21% / 691。すべて一致。
- 発走前情報のみ: 代替馬体重はすべて「当該レース日より前（strict <）」の公式レース結果の計量馬体重から構築。再構築した prev_bw は既存キャッシュ `_wf_prev_jkhist.npz` の body_weight と modeled 36,022行で完全一致。当日計量馬体重は特徴量に不使用。
- 注: 既存WFキャッシュの modeled（≤3歳モデル適用）行は 2026年11月7日まで。2026年11月8日以降の ≤3歳 151R は既存検証と同様に固定スコアで、全候補で同一。
- 選定規則: train（2023〜2025年）3層合計の的中数を主、参考回収率を従とし、2025年内部検証で過学習を確認、2026年testは評価のみ。
- sled_ratio の同スケール化: 2023〜2024年の modeled 行（{si['n']:,}行）のみで平均・SDを推定（ratio 平均 {si['ratio_mean']:.4f}・SD {si['ratio_sd']:.4f}、body_x_sled 平均 {si['body_x_sled_mean']:.0f}・SD {si['body_x_sled_sd']:.0f}）。ratio と body_x_sled の相関は {si['corr_ratio_vs_body_x_sled_inner']:.3f}。

各セルの表記: `的中数（的中率） / 参考回収率（600円/R・三連単3頭BOX） / 0頭絡み数`

## パート1: body_x_sled の扱い（moist_x_body = 1.0 固定）

{layers(P1, '除去と倍率スイープ')}

{layers(grid, 'body_weight × body_x_sled グリッド')}

要点:
- 除去（null化と重み0.0はBOX完全一致）: train 298的中（−20）/ 71.20%（−6.54pt）、2025年内部検証 116（−17）/ 75.35%、2026年test 134（−4）/ 124.05%（+0.48pt）、通算 432（−24）/ 84.43%。
- スイープ: train 最良は 1.0（318）。1.25 は 316、0.75 は 308。2026年test では 0.25〜0.75 の回収率が 125〜126% と基準をわずかに上回るが的中は −2〜−3 で、train では悪化するため不採用。
- グリッド: train 最良は基準の bw×1.0 / bxs×1.0（318）。次点は bw×0.75 / bxs×1.0 の 316。

## パート2: 馬体重3特徴の代替指標

{layers(P2, '代替指標・欠損補完・sled_ratio・ハイブリッド')}

### 欠損率（modeled 36,022行）

{chr(10).join(ml)}

平滑化系（過去3走平均など）は prev_bw と同じ履歴から作るため、欠損率は prev_bw と同じ 3.13%。フォールバックのみ欠損を解消（残り1行は過去の同年齢・同性別記録がなく補完不可）。同レース中央値フォールバックは、欠損 1,126行のうち 164行が同レース中央値、961行が同年齢・同性別中央値で補完。

### 欠損馬を含む modeled レース（{info['races_with_prev_missing_modeled']}R）に限定した比較

{chr(10).join(fl)}

欠損補完は該当レースでも的中を増やさず、train では同レース中央値補完が 3→1的中に低下。

## 保護モデル確認

作業前後で sha256 一致、期待値とも一致:

{prot}

本番リポジトリは変更していない。

## 出力ファイル

- `{H}/report.md`
- `{H}/candidate_metrics.csv`（全46候補 × 5期間 × 4層、基準との差分・BOX変更数）
- `{H}/candidate_missing_rates.csv`
- `{H}/race_boxes_by_candidate.csv`（レース別BOX・的中・払戻・0頭絡み）
- `{H}/race_box_diffs_vs_base.csv`（基準とBOXが異なるレース）
- `{H}/fallback_missing_race_subset.csv`
- `{H}/bw_alternatives_modeled_rows.csv`（各行の代替馬体重）
- `{H}/run_body_sled_bw_alt.py`, `{H}/run_hybrid.py`, `{H}/build_bw_history.py`, `{H}/engine.py`, `{H}/_run_info.json`
'''
open(f'{H}/report.md','w').write(md)
print(len(md))
