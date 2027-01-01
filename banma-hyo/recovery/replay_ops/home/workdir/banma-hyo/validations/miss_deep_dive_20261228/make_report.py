import pandas as pd, numpy as np
OUT='.'
def md(df):
    cols=list(df.columns)
    s='| '+' | '.join(map(str,cols))+' |\n|'+'|'.join(['---']*len(cols))+'|\n'
    for _,r in df.iterrows(): s+='| '+' | '.join('' if (isinstance(v,float) and np.isnan(v)) else str(v) for v in r.values)+' |\n'
    return s
T1=pd.read_csv('t1_involvement_breakdown.csv', encoding='utf-8-sig')
rows=[]
for _,r in T1.iterrows():
    rows.append({'期間':r.period,'層':r.layer,'区分':r.k,'対象R':r.n_period,'件数':r.n,'割合':f'{r.share*100:.2f}%','的中':r.hits,
                 '平均三連単配当(円)':f'{r.mean_trifecta_pay:,.0f}','参考回収率':f'{r.roi:.2f}%','うち同着例外':r.deadheat_n})
open('_tbl_t1.md','w').write(md(pd.DataFrame(rows)))
Y=pd.read_csv('t1_by_year.csv', encoding='utf-8-sig')
rows=[{'年':int(r.year),'R':int(r.n),'0頭絡み':f'{int(r.k0)} ({r.k0_share*100:.1f}%)','1頭絡み':f'{int(r.k1)} ({r.k1_share*100:.1f}%)','2頭絡み':f'{int(r.k2)} ({r.k2_share*100:.1f}%)','3頭絡み':f'{int(r.k3)} ({r.k3_share*100:.1f}%)','的中率':f'{r.hit_rate*100:.2f}%','参考回収率':f'{r.roi:.2f}%'} for _,r in Y.iterrows()]
open('_tbl_year.md','w').write(md(pd.DataFrame(rows)))
T2=pd.read_csv('t2_race_factors_train_test.csv', encoding='utf-8-sig')
for cn,fn in [('0頭絡み vs それ以外','_tbl_t2a.md'),('0〜1頭絡み vs 2〜3頭絡み','_tbl_t2b.md'),('0頭絡み vs 1頭絡み','_tbl_t2c.md')]:
    d=T2[(T2.layer=='3層合計')&(T2.comparison==cn)].copy()
    d['ab']=(d.train_auc-.5).abs(); d=d.sort_values('ab',ascending=False)
    rows=[{'事前特徴量':r.label,'Train AUC':f'{r.train_auc:.3f}','Train p':f'{r.train_p:.3g}','Train d':f'{r.train_d:.3f}','2026 AUC':f'{r.test_auc:.3f}','2026 p':f'{r.test_p:.3g}','2026 d':f'{r.test_d:.3f}','両期間で再現': '○' if r.replicated else ''} for _,r in d.iterrows()]
    open(fn,'w').write(md(pd.DataFrame(rows)))
T3=pd.read_csv('t3_intruder_types.csv', encoding='utf-8-sig')
d=T3[(T3.k!='3頭絡み')]
rows=[{'期間':r.period,'層':r.layer,'区分':r.k,'類型':r.type,'頭数':r.n,'構成比':f'{r.share*100:.1f}%','1Rあたり':f'{r.per_race:.3f}','平均モデル順位':f'{r.mean_rank:.2f}','7位以下比率':f'{r.share_rank_ge7*100:.1f}%'} for _,r in d.iterrows()]
open('_tbl_t3.md','w').write(md(pd.DataFrame(rows)))
D=pd.read_csv('t3_D_flags_vs_base.csv', encoding='utf-8-sig')
rows=[{'類型':r.type,'期間':r.split,'D条件':r.flag,'飛込馬n':r.intruder_n,'飛込馬の該当率':f'{r.intruder_rate*100:.1f}%','BOX外・馬券外n':r.out_unplaced_n,'同該当率':f'{r.out_unplaced_rate*100:.1f}%','Fisher p':f'{r.fisher_p:.3g}'} for _,r in D.iterrows()]
open('_tbl_t3d.md','w').write(md(pd.DataFrame(rows)))
P=pd.read_csv('t3b_contrib_pivot.csv', encoding='utf-8-sig')
rows=[{'特徴量':r.feature,'Train 寄与差':f'{r.mean_gap_B_placed_train:+.4f}','Train p':f'{r.t_p_train:.3g}','2026 寄与差':f'{r.mean_gap_B_placed_test2026:+.4f}','2026 p':f'{r.t_p_test2026:.3g}','Train 押し下げ寄与シェア':f'{r.share_of_total_deficit_train*100:.1f}%','両期間で一貫して押し下げ':'○' if r.consistent_drag else ''} for _,r in P.iterrows()]
open('_tbl_t3b.md','w').write(md(pd.DataFrame(rows)))
G=pd.read_csv('t3b_feature_gap_vs_box.csv', encoding='utf-8-sig')
d=G[G.group=='B 3着内']
rows=[]
for (lay,lab),g in d.groupby(['layer','label'], sort=False):
    a=g[g.split=='train'].iloc[0]; b=g[g.split=='test2026'].iloc[0]
    rows.append({'層':lay,'特徴量':lab,'Train 差(B−BOX平均)':f'{a.mean_gap_vs_box:+.4f}','Train p':f'{a.p:.3g}','2026 差':f'{b.mean_gap_vs_box:+.4f}','2026 p':f'{b.p:.3g}'})
open('_tbl_t3bgap.md','w').write(md(pd.DataFrame(rows)))
E=pd.read_csv('t4_gate_metrics_by_period_layer.csv', encoding='utf-8-sig')
rows=[{'ゲート':r.gate,'期間':r.period,'層':r.layer,'対象R':r.n_all,'購入R':r.n_kept,'維持率':f'{r.retention*100:.1f}%','的中':r.hits,'的中率':f'{r.hit_rate:.2f}%','参考回収率':f'{r.roi:.2f}%','0頭絡み':f'{r.zero} ({r.zero_rate:.2f}%)','基準 的中率':f'{r.base_hit_rate:.2f}%','基準 回収率':f'{r.base_roi:.2f}%','基準 0頭絡み':f'{r.base_zero} ({r.base_zero_rate:.2f}%)','見送った的中':r.hits_skipped,'見送り側の回収率':'' if np.isnan(r.skipped_roi) else f'{r.skipped_roi:.2f}%'} for _,r in E.iterrows()]
EE=pd.DataFrame(rows)
EE.to_csv('t4_gate_metrics_formatted.csv', index=False, encoding='utf-8-sig')
open('_tbl_t4.md','w').write(md(EE[EE['層']=='3層合計']))
open('_tbl_t4layer.md','w').write(md(EE[(EE['層']!='3層合計') & EE['期間'].isin(['2025年内部検証','2026年テスト','確認期間 2025年1月1日〜2026年11月7日','全期間 2023–2026'])]))
B=pd.read_csv('t4_gate_bootstrap.csv', encoding='utf-8-sig')
rows=[{'ゲート':r.gate,'期間':r.period,'ブートストラップ': 'レース単位' if r.bootstrap=='race' else '日別ブロック','Δ的中率 95%CI(pt)':f'{r.d_hit_lo:+.2f}〜{r.d_hit_hi:+.2f}','Δ回収率 95%CI(pt)':f'{r.d_roi_lo:+.2f}〜{r.d_roi_hi:+.2f}','Δ0頭絡み率 95%CI(pt)':f'{r.d_zero_lo:+.2f}〜{r.d_zero_hi:+.2f}','P(Δ的中率≤0)':f'{r.p_hit_le0:.3f}','P(Δ回収率≤0)':f'{r.p_roi_le0:.3f}'} for _,r in B.iterrows()]
open('_tbl_t4boot.md','w').write(md(pd.DataFrame(rows)))
print('ok')
