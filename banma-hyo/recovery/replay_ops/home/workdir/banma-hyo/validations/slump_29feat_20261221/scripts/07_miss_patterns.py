#!/usr/bin/env python3
"""Miss-race patterns: per missed race, main deviation factors; flown vs surging production-score gaps."""
import json, numpy as np, pandas as pd
from scipy import stats
B='/home/workdir/banma-hyo/validations/slump_29feat_20261221/'
D='/home/workdir/banma-hyo/validations/sel_pick_deploy_20261217/repo/frontend/src/data/'
LAY={'Y':'≤3歳','O_normal':'≥4歳平場','O_graded':'重賞'}
PN={'P0':'10月','P1':'11月1日〜11月15日','P2':'11月16日〜12月19日','P3':'12月20日〜12月21日'}
def jp(d):
    y,m,dd=str(d).split('-'); return f'{int(m)}月{int(dd)}日'
feat=json.load(open(D+'learned_model_rain.json'))['features']
rl=pd.read_csv(B+'work/race_level_env.csv').set_index('rid')
INFO=[f for f in feat if f not in ('est_moist','field','race_no','is_grade','jockey_win_streak','jockey_win_rate_100')]
out={}
for v in ['aspred','full']:
    A=pd.read_csv(B+f'work/axis_{v}_act.csv')
    h=pd.read_csv(B+f'work/horse_{v}_with_finish.csv')
    C=pd.read_csv(B+f'work/race_corr2_{v}.csv')
    base={f:C[C.per=='P0'][f].mean() for f in feat}
    rows=[]
    for _,a in A.iterrows():
        r=rl.loc[a.rid]
        g=h[h.rid==a.rid]
        box=set(int(x) for x in a.box.split('-'))
        fl=g[g.no.isin([int(x) for x in str(a.flown).split('-') if x and x!='nan'])] if isinstance(a.flown,str) else g.iloc[0:0]
        su=g[g.no.isin([int(x) for x in str(a.surging).split('-') if x and x!='nan'])] if isinstance(a.surging,str) else g.iloc[0:0]
        row={'race_id':a.rid,'日付':jp(a.date),'R':int(a.rid[-2:]),'層':LAY[a.layer],'期間':PN[a.per],'系列':'公開保存版(11月6日以降)' if isinstance(r.box_pub,str) else '再現(公開保存なし)',
             '的中':'○' if a.hit==1 else '×','予想BOX':a.box,'飛び馬(BOX内4着以下)':a.flown if isinstance(a.flown,str) else '','激走馬(BOX外1〜3着)':a.surging if isinstance(a.surging,str) else '',
             'BOX内の1〜3着頭数':int(a.n_box_in_top3),'公式水分%':r.official,'前日帯yhat':round(r.yhat,2) if pd.notna(r.yhat) else None,'三連単配当(円)':int(r.tri_yen) if pd.notna(r.tri_yen) else None,
             '再現BOX':r.box_repro,'再現的中':'○' if r.hit_repro==1 else '×'}
        if len(fl) and len(su):
            row['飛び馬の本番スコア平均']=round(fl.prod_score_dump.mean(),4); row['激走馬の本番スコア平均']=round(su.prod_score_dump.mean(),4)
            row['本番スコア差(飛び−激走)']=round(fl.prod_score_dump.mean()-su.prod_score_dump.mean(),4)
            # deviation vs October sign: positive => surging had the 'better by October standard' value
            dev={f:(a['dz_'+f]*np.sign(base[f])) for f in INFO if pd.notna(a['dz_'+f]) and pd.notna(base[f]) and abs(base[f])>=0.03}
            srt=sorted(dev.items(), key=lambda kv:-kv[1])
            row['10月基準で激走馬が優位だった特徴上位3']=', '.join(f'{k}({vv:+.2f})' for k,vv in srt[:3])
            push=sorted(((f,a['dc_'+f]) for f in INFO if pd.notna(a['dc_'+f])), key=lambda kv:-kv[1])
            row['基礎29特徴の寄与で飛び馬を押し上げた特徴上位3']=', '.join(f'{k}({vv:+.3f})' for k,vv in push[:3])
            row['過去成績系(horse_prev_fin_mean)激走−飛びz差']=round(a['dz_horse_prev_fin_mean'],2)
            row['馬番 激走−飛びz差']=round(a['dz_umaban'],2)
            row['斤量 激走−飛びz差']=round(a['dz_sled_weight'],2)
        rows.append(row)
    M=pd.DataFrame(rows)
    out[v]=M
M=out['aspred'].copy()
# attach full-history columns for comparison
Mf=out['full'][['race_id','過去成績系(horse_prev_fin_mean)激走−飛びz差']].rename(columns={'過去成績系(horse_prev_fin_mean)激走−飛びz差':'同z差(最新履歴full)'})
M=M.rename(columns={'過去成績系(horse_prev_fin_mean)激走−飛びz差':'同z差(公開時点履歴aspred)'})
M=M.merge(Mf,on='race_id',how='left')
M.to_csv(B+'miss_race_patterns.csv',index=False,encoding='utf-8-sig')
print(len(M), M.groupby(['期間','的中']).size().to_dict())
# summary of miss types
mm=M[M['的中']=='×']
print(mm.groupby('期間')['BOX内の1〜3着頭数'].value_counts().unstack().fillna(0).astype(int))
print(mm.groupby('期間')[['本番スコア差(飛び−激走)','同z差(公開時点履歴aspred)','同z差(最新履歴full)','馬番 激走−飛びz差','斤量 激走−飛びz差']].mean().round(3))
print(mm.groupby(['期間','層'])[['本番スコア差(飛び−激走)','同z差(公開時点履歴aspred)','同z差(最新履歴full)']].mean().round(3))
# frequency of top push features in slump misses
from collections import Counter
for p in PN.values():
    c=Counter()
    for s in mm[mm['期間']==p]['基礎29特徴の寄与で飛び馬を押し上げた特徴上位3'].dropna():
        c[s.split(',')[0].split('(')[0]]+=1
    print(p, c.most_common(6))
