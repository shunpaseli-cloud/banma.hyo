import pandas as pd, numpy as np
M=pd.read_csv('candidate_metrics.csv'); BS=pd.read_csv('bootstrap_vs_base.csv')
PN=[('inner_val_2025','2025内部検証'),('train_2023_2025','train 2023〜2025'),('test_2026','2026年test'),('confirm_2025_to_20261107','確認期間'),('all_2023_2026','通算')]
def cell(c,pn,L):
    r=M[(M.candidate==c)&(M.period==pn)&(M.layer==L)].iloc[0]
    s=f"{r.hits}（{r.hit_rate_pct:.2f}%）/ {r.roi_pct:.2f}% / {r.zero}"
    if c!='baseline_H_prev_all3':
        s+=f" / {r.d_hits:+d} / {r.box_changed}"
    return s
def table(cands, L):
    h="| 候補 | "+" | ".join(n for _,n in PN)+" |
|---|"+"---|"*len(PN)
    lines=[h]
    for c,lab in cands:
        lines.append(f"| {lab} | "+" | ".join(cell(c,pn,L) for pn,_ in PN)+" |")
    return "
".join(lines)
def btable(cands):
    lines=["| 候補 | 期間 | 新規的中 | 失った的中 | 差 | レース単位95%CI | 両側p | 開催日ブロック95%CI |","|---|---|---:|---:|---:|---|---:|---|"]
    for c,lab in cands:
        if c=='baseline_H_prev_all3': continue
        for pn,n in PN:
            r=BS[(BS.candidate==c)&(BS.period==pn)].iloc[0]
            lines.append(f"| {lab} | {n} | {r.gained} | {r.lost} | {r.net:+d} | {r.race_ci_low:+.0f}〜{r.race_ci_high:+.0f} | {r.p_two_sided:.3f} | {r.dayblock_ci_low:+.0f}〜{r.dayblock_ci_high:+.0f} |")
    return "
".join(lines)
main=[('baseline_H_prev_all3','現行 H_prev_all3'),('B_smooth_orig','元の案B B_smooth（混合あり）'),('B_smooth_pure_wfix','元の案B・純粋（w現行固定、倍率のみ）'),('B_smooth_w_only','元の案Bの混合のみ（倍率1.0）'),
 ('B_global_all25','(a) B_global_all25'),('B_bw_only','(b) B_bw_only（選択=1.0）'),('B_bw_only_nontrivial','(b) B_bw_only 変更あり最良（1.05）'),
 ('B_band_diff_only','(c) B_band_diff_only'),('B_orig_clip_0.8_1.2_mixed','参考: 元の案B倍率を[0.8,1.2]にクリップ（混合あり）'),('B_orig_clip_0.85_1.15_mixed','参考: 同 [0.85,1.15]（混合あり）'),
 ('LOO_mixed__jockey_count','参考: 元の案Bから jockey_count を除外（混合あり）')]
out=[]
out.append("### 3層合計

セル = 的中数（的中率）/ 参考回収率 / 0頭絡み / 基準との的中差 / 変更BOX数

"+table(main,'3層合計'))
out.append("### ≤3歳

"+table(main,'≤3歳'))
out.append("### ≥4歳平場・重賞（全候補で基準と同一・固定）

"+table([('baseline_H_prev_all3','≥4歳平場')],'≥4歳平場')+"

"+table([('baseline_H_prev_all3','重賞')],'重賞'))
out.append("### ブートストラップ（3層合計、5,000回）

"+btable(main))
diag=[('diag_bw_1.2','前走馬体重のみ 1.2'),('diag_bw_1.4','前走馬体重のみ 1.4'),('diag_bw_1.58','前走馬体重のみ 1.58'),('diag_bw_1.66','前走馬体重のみ 1.66'),('diag_bw_1.8','前走馬体重のみ 1.8'),
 ('diag_global_lam3_pure','全体25特徴 lam=3'),('diag_global_lam10_pure','全体25特徴 lam=10'),('diag_global_lam30_pure','全体25特徴 lam=30'),
 ('diag_origmult_allbins_pure','元の案Bの倍率を全帯に適用（w固定）'),('diag_origmult_allbins_with_origw','元の案Bの倍率を全帯に適用（元の混合）'),
 ('B_orig_clip_0.7_1.3_mixed','クリップ[0.7,1.3] 混合あり'),('B_orig_clip_0.7_1.3_pure','クリップ[0.7,1.3] w固定'),('B_orig_clip_0.8_1.2_pure','クリップ[0.8,1.2] w固定'),('B_orig_clip_0.85_1.15_pure','クリップ[0.85,1.15] w固定'),
 ('B_orig_pure_shrink_0.25','元の案B倍率の偏差×0.25 w固定'),('B_orig_pure_shrink_0.5','同 ×0.5'),('B_orig_pure_shrink_0.75','同 ×0.75'),
 ('LOO_mixed__same_jockey_n','元の案Bから same_jockey_n 除外（混合あり）'),('LOO_mixed__last5_fin_std','元の案Bから last5_fin_std 除外（混合あり）'),('SOLO_pure__umaban','umaban のみ元の案B倍率（w固定）')]
out.append("### 参考候補（3層合計）

"+table(diag,'3層合計'))
open('tables.md','w').write("

".join(out))

# feature table
FT=pd.read_csv('origB_feature_multipliers.csv')
rows=[]
for _,f in FT.iterrows():
    fe=f.feature
    r=dict(feature=fe, inner=f.inner_mult, final=f.final_mult)
    for tag,pre in [('loo_mixed','LOO_mixed__'),('loo_pure','LOO_pure__'),('solo','SOLO_pure__')]:
        c=pre+fe
        for pn,_ in PN:
            q=M[(M.candidate==c)&(M.period==pn)&(M.layer=='3層合計')]
            if len(q):
                q=q.iloc[0]; r[f'{tag}_{pn}_dhits']=q.d_hits; r[f'{tag}_{pn}_droi']=q.d_roi_pt; r[f'{tag}_{pn}_dzero']=q.d_zero
    rows.append(r)
F=pd.DataFrame(rows); F.to_csv('feature_decomposition.csv',index=False,encoding='utf-8-sig')
lines=["| 特徴量 | 元の案B倍率（2023〜24 / 2023〜25） | 除外・混合あり: 2025 / 2026 / 通算 の Δ的中 | 除外・混合あり 通算 Δ回収率 / Δ0頭 | 単独適用（w固定）: 2025 / 2026 / 通算 の Δ的中 | 単独適用 通算 Δ回収率 / Δ0頭 |","|---|---|---|---|---|---|"]
for _,r in F.iterrows():
    lines.append(f"| {r.feature} | {r.inner:.3f} / {r.final:.3f} | {r.loo_mixed_inner_val_2025_dhits:+d} / {r.loo_mixed_test_2026_dhits:+d} / {r.loo_mixed_all_2023_2026_dhits:+d} | {r.loo_mixed_all_2023_2026_droi:+.2f}pt / {r.loo_mixed_all_2023_2026_dzero:+d} | {r.solo_inner_val_2025_dhits:+d} / {r.solo_test_2026_dhits:+d} / {r.solo_all_2023_2026_dhits:+d} | {r.solo_all_2023_2026_droi:+.2f}pt / {r.solo_all_2023_2026_dzero:+d} |")
open('feature_table.md','w').write("
".join(lines))
print(open('tables.md').read())
print(open('feature_table.md').read())
