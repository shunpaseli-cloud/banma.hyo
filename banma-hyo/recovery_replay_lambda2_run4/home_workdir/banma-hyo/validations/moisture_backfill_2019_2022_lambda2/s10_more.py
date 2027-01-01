#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""長い履歴の診断 追加集計（再計算なし、s10 の出力とキャッシュを読むだけ）: 年別表、2019〜2021年の履歴を持つ馬の割合での層別、Elo の差の大きさ。
出力: s10_year_table.csv, s10_strata_old.csv, s10_elo_gap.csv"""
import os, numpy as np, pandas as pd
OUT=os.path.dirname(os.path.abspath(__file__))
R=pd.read_csv(f'{OUT}/s10_results.csv',dtype={'period':str}); RL=pd.read_csv(f'{OUT}/s10_race_level.csv',dtype={'year':str})
K=['P 前年起点（v4e型の分割）','A22 2022年起点固定（=v4e）','A21 2021年起点','A20 2020年起点','L19 2019年起点（拡大型）','L19 学習行の半減期3年','L19 Eloなし','P Eloなし','L19 季節重みなし','L19 学習は直前3年']
y=R[(R.slice=='≥4歳平場')&R.period.str.len().eq(4)&R.version.isin(K)]
Y=y.assign(cell=y.hits.astype(int).astype(str)+'/'+y.roi.map('{:.1f}'.format)).pivot_table(index='version',columns='period',values='cell',aggfunc='first').reindex(K)
Y.to_csv(f'{OUT}/s10_year_table.csv',encoding='utf-8-sig'); pd.set_option('display.width',250); print(Y.to_string())
# 層別: レース内の「2019〜2021年の履歴を持つ馬」の割合
RR=pd.read_pickle(f'{OUT}/B_race_v3mb.pkl').set_index('rid'); F=pd.read_pickle(f'{OUT}/B_feat_v5mb.pkl'); F['date']=F.rid.map(RR.date).astype(str)
F['first']=F.key.map(F.groupby('key').date.min()); F['old']=(F['first']<'2022-01-01').astype(float)
os_=F.groupby('rid').old.mean()
def strat(va,vb,lab):
    a=RL[RL.version==va] if 'version' in RL else RL[RL.tag==va]
    a=RL[RL.tag==va].set_index('rid'); b=RL[RL.tag==vb].set_index('rid')
    J=a[['year','hit','pay','zero']].join(b[['hit','pay','zero']],rsuffix='_B',how='inner'); J['old']=os_.reindex(J.index).values
    J=J[J.year>='2024']; J['bin']=pd.cut(J.old,[-0.01,0.4,0.7,1.0],labels=['<40%','40〜70%','≥70%'])
    out=[]
    for bn,g in J.groupby('bin',observed=True):
        n=len(g); out.append(dict(compare=lab,bin=str(bn),races=n,L_hits=int(g.hit.sum()),B_hits=int(g.hit_B.sum()),L_roi=round(g.pay.sum()/n/6,2),B_roi=round(g.pay_B.sum()/n/6,2),L_zero=int(g.zero.sum()),B_zero=int(g.zero_B.sum())))
    return out
S=pd.DataFrame(strat('L19 2019年起点（拡大型）','P 前年起点（v4e型の分割）','L19 対 P（2024〜2026年）')+strat('L19 2019年起点（拡大型）','A22 2022年起点固定（=v4e）','L19 対 A22（2024〜2026年）'))
S.to_csv(f'{OUT}/s10_strata_old.csv',index=False,encoding='utf-8-sig'); print(S.to_string(index=False))
# 年別の 2019〜2021年の履歴の割合（レース平均）と、上の層ごとのレース数
# Elo の差: L と 前年起点 / 2022年起点
eg=[]
for yr in range(2021,2027):
    m=(F.date.str[:4]==str(yr))&(F.rid.map(RR.layer)=='≥4歳平場'); Fy=F[m]
    for tag,lab in [('a%02d'%(yr-2001),'前年起点'),('a22','2022年起点')]:
        if tag=='a22' and yr<2023: continue
        P=pd.read_pickle(f'{OUT}/B_feat_v5mb_{tag}.pkl').set_index(['rid','umaban']).reindex(list(zip(Fy.rid,Fy.umaban)))
        d1=Fy.elo_1.values-P.elo_1.values; ls=Fy.log_starts.values-P.log_starts.values
        c=pd.Series(Fy.elo_1.values).corr(pd.Series(P.elo_1.values))
        eg.append(dict(year=yr,compare=lab,elo1_corr=round(c,3),elo1_mean_abs_diff=round(np.nanmean(np.abs(d1)),3),log_starts_mean_diff=round(np.nanmean(ls),2)))
EG=pd.DataFrame(eg); EG.to_csv(f'{OUT}/s10_elo_gap.csv',index=False,encoding='utf-8-sig'); print(EG.to_string(index=False))
