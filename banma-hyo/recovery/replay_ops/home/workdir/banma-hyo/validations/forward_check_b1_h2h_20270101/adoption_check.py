#!/usr/bin/env python3
"""補助分析（結果を見た後に追加）: 12月28日の固定構成を、各テスト半期より前のデータで主ルールR1の条件
（的中数・回収率がともに基準以上）を満たすときだけ採用し、満たさなければ基準のままにする。"""
import os, numpy as np, pandas as pd
OUT=os.path.dirname(os.path.abspath(__file__))
r=pd.read_csv(os.path.join(OUT,'race_level_outcomes.csv'),encoding='utf-8-sig')
order=['2023H1','2023H2','2024H1','2024H2','2025H1','2025H2','2026H1','2026H2']
rng=np.random.default_rng(7)
rows=[]; races=r[['rid','date','half','layer','band']].copy()
for s in ['固定 A: B1全体','固定 B: 対戦歴 乾のみ','固定 A+B','固定 A+B+C']:
    H=r['hit|基準'].values.astype(float).copy(); P=r['pay|基準'].values.astype(float).copy(); Z=r['zero|基準'].values.astype(float).copy()
    dec={}
    for th in order[2:]:
        pr=r[r.half.isin(order[:order.index(th)])]
        dh=pr[f'hit|{s}'].sum()-pr['hit|基準'].sum(); dp=pr[f'pay|{s}'].sum()-pr['pay|基準'].sum()
        ok=bool(dh>=0 and dp>=-1e-9); dec[th]=ok
        if ok:
            t=(r.half==th).values
            H[t]=r.loc[t,f'hit|{s}']; P[t]=r.loc[t,f'pay|{s}']; Z[t]=r.loc[t,f'zero|{s}']
    races[f'hit|採用判定付き {s}']=H.astype(int); races[f'pay|採用判定付き {s}']=P
    for per,mask in [(h,(r.half==h).values) for h in order[2:]]+[('前向き期間通算',r.half.isin(order[2:]).values),('2025年前半以降',r.half.isin(order[4:]).values)]:
        n=mask.sum()
        rec=dict(series=s,period=per,decision=('採用' if dec[per] else '基準') if per in dec else '',races=int(n),
                 hits=int(H[mask].sum()),roi=P[mask].sum()/(600*n)*100,zero=int(Z[mask].sum()),
                 base_hits=int(r.loc[mask,'hit|基準'].sum()),base_roi=r.loc[mask,'pay|基準'].sum()/(600*n)*100,base_zero=int(r.loc[mask,'zero|基準'].sum()))
        rec.update(d_hits=rec['hits']-rec['base_hits'],d_roi=rec['roi']-rec['base_roi'],d_zero=rec['zero']-rec['base_zero'])
        rows.append(rec)
    oos=r.half.isin(order[2:]).values
    dh=(H-r['hit|基準'].values)[oos]; dp=(P-r['pay|基準'].values)[oos]
    days=r.date.values[oos]; ud=np.unique(days)
    dayh=np.array([dh[days==d].sum() for d in ud]); dayp=np.array([dp[days==d].sum() for d in ud]); dayn=np.array([(days==d).sum() for d in ud])
    bh=[];br=[]
    for _ in range(5000):
        j=rng.integers(0,len(ud),len(ud)); bh.append(dayh[j].sum()); br.append(dayp[j].sum()/(600*dayn[j].sum())*100)
    bh=np.array(bh); br=np.array(br)
    rows.append(dict(series=s,period='開催日ブートストラップ(前向き期間)',d_hits=dh.sum(),boot_d_hits_p025=np.percentile(bh,2.5),boot_d_hits_p975=np.percentile(bh,97.5),boot_p_d_hits_le0=(bh<=0).mean(),boot_d_roi_p025=np.percentile(br,2.5),boot_d_roi_p975=np.percentile(br,97.5),boot_p_d_roi_le0=(br<=0).mean()))
p=os.path.join(OUT,'adoption_check_fixed_rules.csv'); assert not os.path.exists(p)
pd.DataFrame(rows).to_csv(p,index=False,encoding='utf-8-sig')
p=os.path.join(OUT,'adoption_check_race_level.csv'); assert not os.path.exists(p)
races.to_csv(p,index=False,encoding='utf-8-sig')
print(pd.DataFrame(rows).round(3).to_string())
