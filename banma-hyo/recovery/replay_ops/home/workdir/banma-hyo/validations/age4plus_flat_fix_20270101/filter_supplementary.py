#!/usr/bin/env python3
# 補助集計: 見送ったレースの基準成績、開催日単位ブートストラップ、参考「≥4歳平場を全部見送る」
import os, numpy as np, pandas as pd
OUT='.'; EV=f'{OUT}/eval_filter_run_1'
for f in ['filter_skipped_races_baseline.csv','filter_bootstrap_by_meeting_day.csv']:
    assert not os.path.exists(f'{OUT}/{f}'), f
D=pd.read_csv(f'{EV}/race_level_filter_forward.csv.gz')
B=D[(D.rule=='基準')].set_index('rid')
rows=[]
for (nm,sch),g in D.groupby(['rule','scheme']):
    if nm=='基準': continue
    a4=g[g.layer=='≥4歳平場']
    sk=a4[a4.bought==0]
    b=B.loc[sk.rid]
    rows.append(dict(rule=nm,scheme=sch,skipped_age4=len(sk),skipped_base_hits=int(b.hit.sum()),skipped_base_roi=round(b.pay.sum()/(len(b)*600)*100,2) if len(b) else None,
                     skipped_base_zero=int(b.zero.sum())))
# 参考: ≥4歳平場を全部見送り
a4=B[B.layer=='≥4歳平場']; oth=B[B.layer!='≥4歳平場']
rows.append(dict(rule='参考_≥4歳平場全部見送り',scheme='both',skipped_age4=len(a4),skipped_base_hits=int(a4.hit.sum()),skipped_base_roi=round(a4.pay.sum()/(len(a4)*600)*100,2),skipped_base_zero=int(a4.zero.sum()),
   overall_hits=int(oth.hit.sum()),overall_roi=round(oth.pay.sum()/(len(oth)*600)*100,2),overall_bought=len(oth)))
S=pd.DataFrame(rows); S.to_csv(f'{OUT}/filter_skipped_races_baseline.csv',index=False,encoding='utf-8-sig'); print(S.to_string(index=False))

rng=np.random.default_rng(20270101)
out=[]
for (nm,sch),g in D.groupby(['rule','scheme']):
    if nm=='基準': continue
    for scope in ['全体','≥4歳平場']:
        x=g if scope=='全体' else g[g.layer=='≥4歳平場']
        bb=B.loc[x.rid]
        days=np.array(sorted(x.date.unique())); di=np.searchsorted(days,x.date.values)
        pay=np.bincount(di,weights=x.pay.values); st=np.bincount(di,weights=x.stake.values)
        bp=np.bincount(di,weights=bb.pay.values); bc=np.bincount(di)
        n=len(days); diffs=[]
        for i in range(2000):
            s=rng.integers(0,n,n)
            if st[s].sum()==0: continue
            diffs.append(pay[s].sum()/st[s].sum()*100 - bp[s].sum()/(bc[s].sum()*600)*100)
        diffs=np.array(diffs)
        out.append(dict(rule=nm,scheme=sch,scope=scope,diff_roi_pt=round(x.pay.sum()/x.stake.sum()*100 - bb.pay.sum()/(len(bb)*600)*100,2),
            ci_low=round(np.quantile(diffs,.025),2),ci_high=round(np.quantile(diffs,.975),2),share_diff_le_0=round((diffs<=0).mean(),3)))
O=pd.DataFrame(out); O.to_csv(f'{OUT}/filter_bootstrap_by_meeting_day.csv',index=False,encoding='utf-8-sig')
print(O[O.rule.isin(['FIELD','SLED','CLASS','MOIST','CONF','FIELD+CONF','例_9頭以上見送り','例_斤量差30kg超見送り','SLED+MOIST','FIELD+SLED','H2M+FIELD+CONF','H2M+SLED','H2M+CLASS','SLED+CLASS+CONF'])].to_string(index=False))
