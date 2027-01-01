#!/usr/bin/env python3
"""前向き選択: 各半期について、それより前の半期だけで型を選ぶ（的中差が最大、同数なら回収率差、それでも同じなら基準のまま）。
選択候補には「基準のまま」を含める。参考版は通算で最良の型。"""
import pandas as pd, numpy as np, json, ast
OUT='/home/workdir/banma-hyo/validations/missed_horse_profile_20270101/'
R=pd.read_csv(OUT+'swap_race_level.csv')
race=pd.read_csv(OUT+'race_dataset.csv')
placed={r.rid:set(int(x) for x in str(r.top3set).strip('[]').replace(' ','').split(',') if x) for r in race.itertuples()}
def z_off(row):
    bs=set(int(x) for x in row.box.split('-'))
    return int(len(bs & placed[row.rid])==0)
R['zero_finish']=R.zero
R['zero']=R.apply(z_off,axis=1)
base=R[R.type=='T00_基準のまま']
print('baseline zero placed-set', base.zero.sum(), 'finish<=3', base.zero_finish.sum())
R.to_csv(OUT+'swap_race_level_zero_placedset.csv',index=False)

halves=sorted(R.half.unique(), key=lambda s:(s[:4], 0 if s.endswith('前半') else 1))
print(halves)
types=[t for t in R.type.unique()]
def score(d, b):
    return (int(d.hit.sum()-b.hit.sum()), float(d.pay.sum()-b.pay.sum()))
sel=[]
fwd_rows=[]
for i,hf in enumerate(halves):
    if i==0:
        sel.append(dict(half=hf,chosen='T00_基準のまま',reason='前期間なし',prior_d_hits=np.nan)); continue
    prior=halves[:i]
    best=None
    for t in types:
        d=R[(R.type==t)&R.half.isin(prior)]; b=R[(R.type=='T00_基準のまま')&R.half.isin(prior)]
        dh,dp=score(d,b)
        key=(dh,dp, 1 if t=='T00_基準のまま' else 0)
        if best is None or key>best[0]: best=(key,t,dh)
    sel.append(dict(half=hf,chosen=best[1],reason='前期間の的中差最大',prior_d_hits=best[2]))
S=pd.DataFrame(sel)
print(S.to_string(index=False))
S.to_csv(OUT+'forward_selections.csv',index=False)
parts=[]
for s in sel:
    parts.append(R[(R.type==s['chosen'])&(R.half==s['half'])].assign(chosen=s['chosen']))
F=pd.concat(parts)
F.to_csv(OUT+'forward_race_level.csv',index=False)

def metrics(d):
    n=len(d)
    return dict(races=n,hits=int(d.hit.sum()),hit_rate=round(d.hit.mean()*100,2),roi=round(d.pay.sum()/(600*n)*100,2),zero=int(d.zero.sum()))
# reference: best type on full sample
full=[]
for t in types:
    d=R[R.type==t]; full.append((int(d.hit.sum()), float(d.pay.sum()), t))
full.sort(reverse=True)
print('full-sample ranking', full[:5])
ref=full[0][2]
eval_halves=halves[1:]
rows=[]
for name,d in [('基準',base[base.half.isin(eval_halves)]),('前向き版',F[F.half.isin(eval_halves)]),('参考_通算最良_'+ref,R[(R.type==ref)&R.half.isin(eval_halves)])]:
    for scope,grp,sub in [('前向き評価期間','全体',d)]+ [('層',L,d[d.layer==L]) for L in ['≤3歳','≥4歳平場','重賞']]+[('年',str(y),d[d.year==y]) for y in sorted(d.year.unique())]+[('半期',h,d[d.half==h]) for h in eval_halves]+[('水分帯_公式当日',b,d[d.band_official==b]) for b in d.band_official.unique()]+[('水分帯_発走前',b,d[d.band_prerace==b]) for b in d.band_prerace.unique()]:
        m=metrics(sub); m.update(series=name,scope=scope,group=grp); rows.append(m)
M=pd.DataFrame(rows)
M.to_csv(OUT+'forward_vs_reference_metrics.csv',index=False)
print(M[M.scope.isin(['前向き評価期間','層','年','半期'])][['series','scope','group','races','hits','hit_rate','roi','zero']].to_string(index=False))

# recompute slice metrics with official zero definition for all types
agg=[]
B=base.set_index('rid')
for t,d in R.groupby('type'):
    slices=[('全体','全体',d)]+[('層',L,s) for L,s in d.groupby('layer')]+[('年',str(y),s) for y,s in d.groupby('year')]+[('半期',x,s) for x,s in d.groupby('half')]+[('水分帯_公式当日',x,s) for x,s in d.groupby('band_official')]+[('水分帯_発走前',x,s) for x,s in d.groupby('band_prerace')]+[('層×水分帯_公式当日',f'{L}|{x}',s) for (L,x),s in d.groupby(['layer','band_official'])]+[('層×水分帯_発走前',f'{L}|{x}',s) for (L,x),s in d.groupby(['layer','band_prerace'])]+[('層×年',f'{L}|{y}',s) for (L,y),s in d.groupby(['layer','year'])]
    for scope,grp,s in slices:
        m=metrics(s); b=metrics(B.loc[s.rid].reset_index())
        si=s.set_index('rid')
        m.update(type=t,scope=scope,group=grp,d_hits=m['hits']-b['hits'],d_roi=round(m['roi']-b['roi'],2),d_zero=m['zero']-b['zero'],
                 gained=int(((si.hit==1)&(B.loc[s.rid].hit==0)).sum()),lost=int(((si.hit==0)&(B.loc[s.rid].hit==1)).sum()),swapped=int(s.swapped.sum()))
        agg.append(m)
A=pd.DataFrame(agg)
A.to_csv(OUT+'swap_metrics_by_slice_officialzero.csv',index=False)
# paired bootstrap CI for d_hits and roi diff for top types
rng=np.random.default_rng(20270101)
ci=[]
for t in types:
    if t=='T00_基準のまま': continue
    d=R[R.type==t].set_index('rid').loc[B.index]
    dh=(d.hit-B.hit).values; dp=(d.pay-B.pay).values
    n=len(dh); idx=rng.integers(0,n,(2000,n))
    bh=dh[idx].sum(1); br=dp[idx].sum(1)/(600*n)*100
    ci.append(dict(type=t,d_hits=int(dh.sum()),d_hits_lo=np.percentile(bh,2.5),d_hits_hi=np.percentile(bh,97.5),
                   d_roi=round(dp.sum()/(600*n)*100,2),d_roi_lo=round(np.percentile(br,2.5),2),d_roi_hi=round(np.percentile(br,97.5),2)))
C=pd.DataFrame(ci); C.to_csv(OUT+'swap_bootstrap_ci.csv',index=False)
print(C.sort_values('d_hits',ascending=False).to_string(index=False))
