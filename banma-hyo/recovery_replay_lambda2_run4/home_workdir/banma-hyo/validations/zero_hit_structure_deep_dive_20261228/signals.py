import pandas as pd, numpy as np
from scipy import stats
pd.set_option('display.width',250); pd.set_option('display.max_rows',300); pd.set_option('display.max_columns',30)
z=pd.read_pickle("_horses_enriched2.pkl").rename(columns={'cat':'cat_'})
RR=pd.read_pickle("_race_level_features.pkl")
# pre-race race-level signals
g=z.groupby('rid')
def feats(df):
    box=df[df.in_box]; out=df[~df.in_box]
    d={}
    d['clock_top3_outside_n']=int(((df.best3_adj_time_rank<=3)&(~df.in_box)).sum())
    d['box_clock_top3_n']=int(((df.best3_adj_time_rank<=3)&(df.in_box)).sum())
    d['box_clock_rank_mean']=box.best3_adj_time_rank.mean()
    d['box_clock_rank_max']=box.best3_adj_time_rank.max()
    d['out_best_clock_rank']=out.best3_adj_time_rank.min()
    # clock-best horse not in box
    best=df.loc[df.best3_adj_time_rank.idxmin()] if df.best3_adj_time_rank.notna().any() else None
    d['clock_best_outside']=float(not best.in_box) if best is not None else np.nan
    # outsiders with clock rank better than the worst box clock rank
    wb=box.best3_adj_time_rank.max()
    d['out_clock_better_than_worst_box']=int((out.best3_adj_time_rank<wb).sum()) if pd.notna(wb) else np.nan
    # h2h: outsiders that beat box historically
    d['out_h2h_beat_n']=int((out.h2h_vs_box>=0.5).sum())
    d['out_h2h_max']=out.h2h_vs_box.max()
    # trainer: outsiders with strong trainer
    d['out_trainer_strong_n']=int((out.trainer_30d_rel>0.05).sum())
    d['box_trainer_rel']=box.trainer_30d_rel.mean()
    d['out_trainer_rel_max']=out.trainer_30d_rel.max()
    # thin
    d['thin_share']=(df.career_starts<=2).mean()
    d['noprev_share']=df.prev_rid.isna().mean()
    d['box_thin_n']=int((box.career_starts<=2).sum())
    d['out_opp_weaker_n']=int((out.opp_diff< -0.02).sum())
    d['box_opp_diff']=box.opp_diff.mean()
    d['box_prev_margin']=box.prev_margin.mean()
    d['out_prev_close_n']=int((out.prev_margin<=5).sum())
    d['box_age']=box.age.mean()
    return pd.Series(d)
F=z.groupby('rid').apply(feats, include_groups=False).reset_index()
RR=RR.drop(columns=[c for c in F.columns if c!='rid' and c in RR.columns]).merge(F,on='rid',how='left')
RR.to_pickle("_race_signals.pkl")
base=RR[RR.cat!='同着例外'].copy()
base['is0']=(base.cat=='0頭絡み').astype(int)
SIG=['clock_top3_outside_n','box_clock_top3_n','box_clock_rank_mean','box_clock_rank_max','clock_best_outside','out_clock_better_than_worst_box',
     'out_h2h_beat_n','out_h2h_max','out_trainer_strong_n','box_trainer_rel','thin_share','noprev_share','box_thin_n','out_opp_weaker_n','box_opp_diff',
     'box_prev_margin','out_prev_close_n','sd','top3_mass','gap12_sd','gap34_sd','n_runners','race_no','box_age','post_hour']
def auc(x,y):
    m=x.notna(); x=x[m]; y=y[m]
    if y.sum()<5 or (1-y).sum()<5: return np.nan
    r=stats.rankdata(x); n1=y.sum(); n0=len(y)-n1
    return (r[y==1].sum()-n1*(n1+1)/2)/(n1*n0)
rows=[]
for s,df in [('全期間',base),('2023',base[base.year==2023]),('2024',base[base.year==2024]),('2025',base[base.year==2025]),('2026',base[base.year==2026]),
             ('≤3歳',base[base.layer=='≤3歳']),('≥4歳平場',base[base.layer=='≥4歳平場']),('≤3歳ゲート通過',base[(base.layer=='≤3歳')&base.gate3]),
             ('≥4歳平場推奨',base[(base.layer=='≥4歳平場')&base.prod_reco.astype(bool)])]:
    for f in SIG:
        a0=auc(df[f], df.is0)
        # 0 vs 1/2 only
        sub=df[df.cat.isin(['0頭絡み','1頭絡み','2頭絡み'])]
        a012=auc(sub[f], sub.is0)
        rows.append(dict(scope=s, signal=f, auc_zero_vs_rest=a0, auc_zero_vs_12=a012, n=len(df)))
T=pd.DataFrame(rows); T.to_csv("t4_prerace_signal_auc.csv",index=False)
print(T.pivot(index='signal',columns='scope',values='auc_zero_vs_rest').round(3).sort_values('全期間').to_string())
print(T.pivot(index='signal',columns='scope',values='auc_zero_vs_12').round(3).sort_values('全期間').to_string())
# binned zero rates for key signals
for f in ['clock_top3_outside_n','box_clock_top3_n','out_clock_better_than_worst_box','out_h2h_beat_n','thin_share','n_runners']:
    t=base.groupby(f).agg(R=('rid','size'),zero=('is0','sum'),hit=('hit','sum'),pay=('pay','sum'))
    t['zero_rate']=(t.zero/t.R*100).round(2); t['hit_rate']=(t.hit/t.R*100).round(2); t['roi']=(t.pay/(600*t.R)*100).round(1)
    print("==",f); print(t.to_string())
