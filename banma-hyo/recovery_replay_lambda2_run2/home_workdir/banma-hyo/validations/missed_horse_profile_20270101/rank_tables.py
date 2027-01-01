#!/usr/bin/env python3
import pandas as pd, numpy as np
OUT='/home/workdir/banma-hyo/validations/missed_horse_profile_20270101/'
h=pd.read_pickle(OUT+'horse_dataset.pkl')
race=pd.read_csv(OUT+'race_dataset.csv')
h['outside']=1-h.in_box
h['missed_placed']=((h.outside==1)&(h.top3==1)).astype(int)
# race missed?
h['race_miss']=1-h.hit
h['caused_miss']=((h.missed_placed==1)&(h.race_miss==1)).astype(int)
rows=[]
def agg(df, scope, key):
    for rk in range(1,11):
        d=df[df.model_rank==rk]
        if len(d)==0: continue
        rows.append(dict(scope=scope, group=key, rank=rk, n=len(d), placed=int(d.top3.sum()), placed_rate=round(d.top3.mean()*100,2),
                         outside_box=int(d.outside.sum()), missed_placed=int(d.missed_placed.sum()),
                         races_caused_miss=int(d.caused_miss.sum()),
                         win=int((d.finish==1).sum()), second=int((d.finish==2).sum()), third=int((d.finish==3).sum())))
agg(h,'全体','全体')
for L,d in h.groupby('layer'): agg(d,'層',L)
for bnd,d in h.groupby('band_official'): agg(d,'水分帯_公式当日',bnd)
for bnd,d in h.groupby('band_prerace'): agg(d,'水分帯_発走前',bnd)
for y,d in h.groupby('year'): agg(d,'年',str(y))
for (L,y),d in h.groupby(['layer','year']): agg(d,'層×年',f'{L}|{y}')
t=pd.DataFrame(rows)
t.to_csv(OUT+'rank_placed_rates.csv',index=False)
print(t[(t.scope=='全体')].to_string())
for s in ['層','水分帯_公式当日','水分帯_発走前','年']:
    p=t[(t.scope==s)&(t['rank'].between(4,10))].pivot(index='rank',columns='group',values='placed_rate')
    print('== placed_rate', s); print(p.to_string())
    p=t[(t.scope==s)&(t['rank'].between(4,10))].pivot(index='rank',columns='group',values='races_caused_miss')
    print('== caused_miss races', s); print(p.to_string())
    p=t[(t.scope==s)&(t['rank'].between(4,10))].pivot(index='rank',columns='group',values='n')
    print('== n', s); print(p.to_string())
# missed races structure
miss=race[race.hit==0]
mp=h[h.missed_placed==1]
print('missed races', len(miss), 'missed placed horses', len(mp))
print('best (lowest) model rank among missed placed horses per missed race:')
best=mp.groupby('rid').model_rank.min()
print(best.value_counts().sort_index().to_dict(), 'missed races with no missed-placed horse (finish anomalies)', len(miss)-best.index.nunique())
print('count of missed placed horses per missed race', mp.groupby('rid').size().value_counts().sort_index().to_dict())
# how many missed races have a missed placed horse at rank 4-7
for lo,hi in [(4,4),(4,5),(4,7),(5,7),(8,10)]:
    s=mp[mp.model_rank.between(lo,hi)].rid.nunique()
    print(f'missed races with missed-placed horse rank {lo}-{hi}:', s)
# in-box horses by rank
print(h[h.in_box==1].model_rank.value_counts().sort_index().to_dict())
print(h[h.in_box==0].model_rank.value_counts().sort_index().to_dict())
