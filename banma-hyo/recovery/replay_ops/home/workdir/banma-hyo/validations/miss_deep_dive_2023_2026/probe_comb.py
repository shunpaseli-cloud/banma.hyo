import pandas as pd, json, glob
R=pd.read_csv('probe_replay_races.csv')
df=pd.read_csv('/home/workdir/banma-hyo/validations/jockey_weekly_2023_2026/horse_rides_dataset.csv', encoding='utf-8-sig')
GG=dict(tuple(df.groupby('race_id')))
S='/home/workdir/banma-hyo/validations/pred_20261228_draft/prod_snapshot/frontend/src/data/'
snap=json.load(open(S+'prediction_snapshot.json'))['races']
prod={}
for x in snap: prod[x['race_id']]=(x,'snap')
for f in sorted(glob.glob(S+'posthoc/posthoc_*.json')):
    for x in json.load(open(f))['races']: prod.setdefault(x['race_id'],(x,'posthoc'))
ver=json.load(open(S+'verified_results.json'))['races']
v=next(iter(ver.values())); print(list(v.keys()))
print(json.dumps({k:v[k] for k in v if k not in ('finishes',)}, ensure_ascii=False)[:1500])
rows=[]
for rid,(x,kind) in prod.items():
    if rid not in GG or rid <= '20261107': continue
    t=x.get('tickets') or []
    box=sorted(set(int(q) for tk in t for q in tk))
    g=GG[rid]; top=set(g.loc[g.finish<=3,'umaban'])
    rows.append(dict(rid=rid,date=g.date.iloc[0],layer=g.layer.iloc[0],k=len(set(box)&top),ntop=len(top),box='-'.join(map(str,box)),kind=kind))
L=pd.DataFrame(rows)
print(len(L))
A=pd.concat([R.assign(kind='replay'), L])
print(len(A), A.rid.nunique())
print(A.k.value_counts().sort_index())
print(pd.crosstab(A.k,A.ntop))
print(A.groupby('layer').k.value_counts().unstack())
print(A.groupby('layer').size())
