import pandas as pd, numpy as np
pd.set_option('display.width',250); pd.set_option('display.max_rows',300); pd.set_option('display.max_columns',30)
z=pd.read_pickle("_horses_enriched2.pkl").rename(columns={'cat':'cat_'})
RR=pd.read_pickle("_race_level_features.pkl")
base=RR[RR.cat!='同着例外'].copy()
bx=z[z.in_box]
bad=bx.assign(bad=(bx.best3_adj_time_rank>=6).astype(float).where(bx.best3_adj_time_rank.notna())).groupby('rid').bad.sum()
base['box_clock_bad_n']=base.rid.map(bad)
base['over']=(base.box_clock_top3_n==0)          # 時計上位3にBOX馬が1頭もいない
base['hidden2']=(base.po_clock_top3_n>=2)        # BOX外から来た3着内馬のうち2頭以上が時計上位3
base['hidden1']=(base.po_clock_top3_n>=1)
def typ(r):
    if r.over and r.hidden1: return 'C 複合'
    if r.over: return 'A BOX過大評価型(時計上位3にBOX馬なし)'
    if r.hidden1: return 'B 隠れ実力型(BOX外3着内に時計上位3)'
    return 'D 時計では説明しにくい'
base['ztype2']=base.apply(typ,axis=1)
print(pd.crosstab(base.cat, base.ztype2, normalize='index').round(3))
print(pd.crosstab(base.cat, base.over, normalize='index').round(3))
print(pd.crosstab(base.cat, base.po_clock_top3_n, normalize='index').round(3))
Z=base[base.cat=='0頭絡み']
print(pd.crosstab(Z.layer,Z.ztype2)); print(pd.crosstab(Z.year,Z.ztype2))
print(pd.crosstab([Z.layer],Z.ztype2,normalize='index').round(3))
# lift: P(0-hit | condition) vs base
for c in ['over','hidden1','hidden2']:
    t=base.groupby(c).agg(R=('rid','size'), zero=('is0','sum'), hit=('hit','sum'))
    t['zero_rate']=(t.zero/t.R*100).round(2); print(c); print(t)
# score-controlled: within sd quartile, zero rate by box_clock_top3_n
base['sdq']=pd.qcut(base.sd,4,labels=['sdQ1(平坦)','sdQ2','sdQ3','sdQ4(割れ)'])
print(base.pivot_table(index='sdq',columns='box_clock_top3_n',values='is0',aggfunc='mean',observed=True).round(3))
print(base.pivot_table(index='sdq',columns='box_clock_top3_n',values='is0',aggfunc='size',observed=True))
print(base.groupby('cat').sd.mean())
# correlation of clock features with score rank
zz=z[z.best3_adj_time_rank.notna()]
print("spearman model_rank vs clock rank", zz[['model_rank','best3_adj_time_rank']].corr(method='spearman').iloc[0,1])
print("spearman model_rank vs last5", zz[['model_rank','last5_fs_mean']].corr(method='spearman').iloc[0,1])
base.to_pickle("_race_level_features.pkl")
# unique-to-zero: profile. share of zero races with deep intruder
Z=base[base.cat=='0頭絡み']
print("zero races with >=1 intruder model rank>=7:", (Z.po_model_rank_max>=7).mean(), " >=8:", (Z.po_model_rank_max>=8).mean())
for c in ['1頭絡み','2頭絡み']:
    S=base[base.cat==c]; print(c, ">=1 outsider placed rank>=7:", (S.po_model_rank_max>=7).mean())
