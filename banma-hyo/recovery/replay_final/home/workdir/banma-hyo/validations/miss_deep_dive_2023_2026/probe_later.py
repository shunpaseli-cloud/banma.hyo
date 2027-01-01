import pandas as pd, json, glob
df=pd.read_csv('/home/workdir/banma-hyo/validations/jockey_weekly_2023_2026/horse_rides_dataset.csv', encoding='utf-8-sig')
G={rid:g for rid,g in df.groupby('race_id')}
S='/home/workdir/banma-hyo/validations/pred_20261228_draft/prod_snapshot/frontend/src/data/'
snap=json.load(open(S+'prediction_snapshot.json'))['races']
prod={}
for x in snap: prod[x['race_id']]=(x,'snap')
for f in sorted(glob.glob(S+'posthoc/posthoc_*.json')):
    for x in json.load(open(f))['races']: prod.setdefault(x['race_id'],(x,'posthoc'))
rows=[]
for rid,(x,kind) in prod.items():
    if rid not in G: continue
    t=x.get('tickets') or []
    box=sorted(set(int(v) for tk in t for v in tk))
    g=G[rid]; top=set(g.loc[g.finish<=3,'umaban'])
    rows.append((rid,g.date.iloc[0],kind,len(box),len(set(box)&top),len(top), g.layer.iloc[0]))
L=pd.DataFrame(rows, columns=['rid','date','kind','nbox','k','ntop','layer'])
print(L.date.min(), L.date.max(), len(L)); print(L.nbox.value_counts())
for lab,sub in [('all',L),('after1107',L[L.date>'2026-11-07']), ('from1106', L[L.date>='2026-11-06'])]:
    print(lab, len(sub)); print(pd.crosstab(sub.k, sub.ntop))
