import pandas as pd, numpy as np, os
L=pd.read_csv('eval_run_2/race_level_forward.csv.gz')
rng=np.random.default_rng(20270101)
out=[]
for scheme in ['expanding','rolling_1y']:
    g=L[(L.rule=='H2M')&(L.scheme==scheme)]
    for scope,x in [('全体',g),('≥4歳平場',g[g.layer=='≥4歳平場'])]:
        days=np.array(sorted(x.date.unique())); di=np.searchsorted(days,x.date.values)
        pay=np.bincount(di,weights=x.pay.values); st=np.bincount(di,weights=x.stake.values)
        bp=np.bincount(di,weights=x.base_pay.values); cnt=np.bincount(di)
        n=len(days); diffs=[]
        for b in range(2000):
            s=rng.integers(0,n,n)
            diffs.append(pay[s].sum()/st[s].sum()*100 - bp[s].sum()/(cnt[s].sum()*600)*100)
        diffs=np.array(diffs)
        out.append(dict(rule='H2M',scheme=scheme,scope=scope,days=n,diff_roi_pt=round(x.pay.sum()/x.stake.sum()*100 - x.base_pay.sum()/(len(x)*600)*100,2),
            ci_low=round(np.quantile(diffs,.025),2),ci_high=round(np.quantile(diffs,.975),2),share_diff_le_0=round((diffs<=0).mean(),3)))
O=pd.DataFrame(out)
p='bootstrap_H2M_by_meeting_day.csv'
assert not os.path.exists(p)
O.to_csv(p,index=False,encoding='utf-8-sig'); print(O.to_string(index=False))
