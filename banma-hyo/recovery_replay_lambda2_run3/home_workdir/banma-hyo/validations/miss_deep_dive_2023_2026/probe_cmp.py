import pickle, pandas as pd, numpy as np, json, glob
exec(open('probe_boxes.py').read().split('# involvement')[0])
boxes={}
for i,rid in enumerate(Yo.rids): boxes[rid]=tuple(sorted(int(x) for x in P['bY'][i]))
for rid,bx in b3.items():
    if RMk.layer[rid]!='Y': boxes[rid]=bx
dsj={rid:tuple(sorted(g.loc[g.in_box==1,'umaban'])) for rid,g in df.groupby('race_id')}
same=sum(boxes[r]==dsj.get(r) for r in boxes)
print('replay vs dataset in_box same', same, len(boxes))
# dataset classification
rows=[]
for rid,g in df.groupby('race_id'):
    box=set(g.loc[g.in_box==1,'umaban']); top=set(g.loc[g.finish<=3,'umaban'])
    rows.append((rid,g.date.iloc[0],len(box&top),len(top),g.layer.iloc[0],g.pred_src.iloc[0]))
D=pd.DataFrame(rows,columns=['rid','date','k','ntop','layer','src'])
print(D[D.date<='2026-11-07'].k.value_counts().sort_index())
print(D[D.date>'2026-11-07'].k.value_counts().sort_index())
print(D.k.value_counts().sort_index())
# payouts
p=pd.read_csv(KIT+'payouts.csv'); print(p.columns.tolist(), len(p)); print(p.head(3))
