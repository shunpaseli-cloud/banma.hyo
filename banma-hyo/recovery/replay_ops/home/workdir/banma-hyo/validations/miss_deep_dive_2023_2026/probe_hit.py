import pickle, pandas as pd, numpy as np, json, glob
exec(open('probe_boxes.py').read().split('# involvement')[0])
boxes={}
for i,rid in enumerate(Yo.rids): boxes[rid]=tuple(sorted(int(x) for x in P['bY'][i]))
for rid,bx in b3.items():
    if RMk.layer[rid]!='Y': boxes[rid]=bx
p=pd.read_csv(KIT+'payouts.csv')
pay={}
for rid,cs,y in p.itertuples(index=False):
    pay.setdefault(rid,{})[frozenset(int(x) for x in str(cs).split('-'))]=y
print('payout rids', len(pay), 'multi', sum(len(v)>1 for v in pay.values()))
rows=[]
for rid,bx in boxes.items():
    g=df[df.race_id==rid] if False else None
rows=[]
GG=dict(tuple(df.groupby('race_id')))
for rid,bx in boxes.items():
    g=GG[rid]
    top=set(g.loc[g.finish<=3,'umaban'])
    k=len(set(bx)&top)
    hit = frozenset(bx) in pay.get(rid,{})
    rows.append((rid,g.date.iloc[0],g.layer.iloc[0],k,len(top),int(hit), '-'.join(map(str,bx))))
R=pd.DataFrame(rows,columns=['rid','date','layer','k','ntop','hit','box'])
print(pd.crosstab([R.k,R.ntop],R.hit))
print('hits', R.hit.sum(), 'payout missing', sum(r not in pay for r in boxes))
print(R.groupby('layer').agg(n=('rid','size'),hit=('hit','sum'),k0=('k',lambda s:(s==0).sum())))
# v3 hit arrays check
C=pickle.load(open('/workspace/banma_moisture_4band/outputs/chosen.pkl','rb')); ARR=C['ARR']['OB_PREV_t2.5_w0.5']
hY=dict(zip(Yo.rids, ARR[0])); hK=dict(zip(kr.rid, ARR[2]))
agree=0; tot=0
for _,r in R.iterrows():
    exp = hY[r.rid] if r.rid in hY and r.layer=='≤3歳' else hK.get(r.rid)
    if r.rid in hY and r.layer=='≤3歳': exp=hY[r.rid]
    elif r.rid in hK: exp=hK[r.rid]
    else: continue
    tot+=1; agree+= (exp==r.hit)
print('agree with v3 hit arrays', agree, tot)
R.to_csv('probe_replay_races.csv', index=False)
