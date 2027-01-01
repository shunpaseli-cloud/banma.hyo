import pandas as pd, numpy as np
pd.set_option('display.width',250); pd.set_option('display.max_rows',300); pd.set_option('display.max_columns',30)
z=pd.read_pickle("_horses_enriched2.pkl").rename(columns={'cat':'cat_'})
R=pd.read_pickle("_race_level_features.pkl")
# clock rank of placed horses & box horses per race
def ragg(g):
    pl=g[g.placed_]; bx=g[g.in_box]; ob=g[~g.in_box]; po=ob[ob.placed_]
    c=g.best3_adj_time_rank
    top3clock=set(g.loc[g.best3_adj_time_rank<=3,'umaban'])
    boxset=set(bx.umaban)
    return pd.Series(dict(
        placed_clock_rank=pl.best3_adj_time_rank.mean(),
        placed_clock_top3_n=int((pl.best3_adj_time_rank<=3).sum()),
        box_clock_top3_n=len(top3clock & boxset),
        clock_top3_outside_n=len(top3clock - boxset),
        po_clock_top3_n=int((po.best3_adj_time_rank<=3).sum()),
        po_clock_rank=po.best3_adj_time_rank.mean(),
        po_h2h=po.h2h_vs_box.mean(),
        box_h2h_na=np.nan,
        po_model_rank_mean=po.model_rank.mean(), po_model_rank_max=po.model_rank.max(), po_model_rank_min=po.model_rank.min(),
        po_n=len(po),
        box_failed_finish=bx.loc[~bx.placed_,'finish'].mean(),
        box_failed_n=int((~bx.placed_).sum()),
        placed_prev_margin=pl.prev_margin.mean(),
        # model rank of clock top3
    ))
A=z.groupby('rid').apply(ragg, include_groups=False).reset_index()
RR=R.merge(A,on='rid',how='left',suffixes=('','_x'))
RR.to_pickle("_race_level_features.pkl")
base=RR[RR.cat!='同着例外']
cols=['placed_clock_rank','placed_clock_top3_n','box_clock_top3_n','clock_top3_outside_n','po_clock_top3_n','po_clock_rank','po_h2h','po_model_rank_mean','po_model_rank_max','box_failed_finish','placed_prev_margin']
print(base.groupby('cat')[cols].mean().round(3).T.to_string())
for L in ['≤3歳','≥4歳平場']:
    print("==",L); print(base[base.layer==L].groupby('cat')[cols].mean().round(3).T.to_string())
# distribution of clock_top3_outside_n
print(pd.crosstab(base.cat, base.clock_top3_outside_n, normalize='index').round(3))
print(pd.crosstab(base.cat, base.box_clock_top3_n, normalize='index').round(3))

# ---- classification of zero races ----
Z=base[base.cat=='0頭絡み'].copy()
# hidden strength: placed outsider whose clock rank <=3 (clock says top) -> hidden
Z['hidden_n']=Z.po_clock_top3_n
# box overrated by clock: box horses with clock rank >=6 ?
bx=z[z.in_box]
bx_bad_clock=bx.assign(bad=bx.best3_adj_time_rank>=6).groupby('rid').bad.sum()
Z['box_clock_bad_n']=Z.rid.map(bx_bad_clock)
def typ(r):
    hidden = r.hidden_n>=1
    over = r.box_clock_bad_n>=1
    if hidden and over: return 'C 複合(BOX過大評価＋隠れ時計上位)'
    if hidden: return 'B 隠れ実力型(BOX外3着内に時計上位)'
    if over: return 'A BOX過大評価型(BOXに時計下位)'
    return 'D どちらでもない(時計でも説明不可)'
Z['ztype']=Z.apply(typ,axis=1)
print(Z.ztype.value_counts()); print((Z.ztype.value_counts(normalize=True)*100).round(1))
print(pd.crosstab(Z.layer,Z.ztype))
print(pd.crosstab(Z.year,Z.ztype))
# alternative structural classification by intruder depth
def depth(r):
    if r.po_model_rank_max<=6: return '僅差型(侵入馬すべて6位以内)'
    if r.po_model_rank_min>=6: return '深部総崩れ型(侵入馬すべて6位以下)'
    return '混合型(浅い侵入＋深い侵入)'
Z['depth']=Z.apply(depth,axis=1)
print(Z.depth.value_counts()); print(pd.crosstab(Z.depth,Z.ztype))
print(pd.crosstab(Z.layer,Z.depth,normalize='index').round(3))
# compare with 1-hit and 2-hit races: same typology
O=base[base.cat.isin(['1頭絡み','2頭絡み','的中'])].copy()
O['hidden_n']=O.po_clock_top3_n; O['box_clock_bad_n']=O.rid.map(bx_bad_clock)
O['ztype']=O.apply(typ,axis=1)
print(pd.crosstab(O.cat,O.ztype,normalize='index').round(3))
Z.to_csv("t3_zero_race_typology.csv",index=False)
# box failed finish distribution by type
print(Z.groupby('ztype').box_failed_finish.mean().round(2))
