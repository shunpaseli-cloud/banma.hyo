import pandas as pd, ast
r=pd.read_csv('/home/workdir/banma-hyo/validations/one_hit_vs_zero_hit_20261228/_baseline_race.csv')
h=pd.read_csv('/home/workdir/banma-hyo/validations/one_hit_vs_zero_hit_20261228/_baseline_horse_scores.csv')
rf=pd.read_pickle('/home/workdir/banma-hyo/validations/miss_deep_dive_20261228/_race_features.pkl')
mm=r.merge(rf[['rid','k_placed','cat','placed','k','n_placed']],on='rid')
d=mm[mm.deadheat]
for _,row in d.iterrows():
    g=h[h.rid==row.rid]
    bx=list(map(int,row.box.split('-')))
    fins={int(u):f for u,f in zip(g.umaban,g.finish)}
    pays=ast.literal_eval(row.pays)
    print(row.rid, 'box',bx,'boxfin',[fins[u] for u in bx],'top3set',row.top3set,'pays',[p[0] for p in pays],'k',row.k,'k_placed',row.k_placed,'n_placed',row.n_placed,'cat',row['cat'],'zero',row.zero,'hit',row.hit, 'placed',row.placed)
