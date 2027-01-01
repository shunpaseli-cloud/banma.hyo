import pandas as pd
pd.set_option('display.width',300); pd.set_option('display.max_columns',50); pd.set_option('display.max_colwidth',200)
B='/home/workdir/banma-hyo/validations/'
r=pd.read_csv(B+'one_hit_vs_zero_hit_20261228/_baseline_race.csv')
h=pd.read_csv(B+'one_hit_vs_zero_hit_20261228/_baseline_horse_scores.csv')
print(r.head(8).T)
print(h.head(12).T)
print(r.modeled.value_counts()); print(r.layer.value_counts()); print(r.date.min(), r.date.max())
print(r.groupby(r.date.str[:4]).size())
print('deadheat', r.deadheat.sum())
print(h.lowj.value_counts(), h.mem.value_counts())
print(h.finish.value_counts(dropna=False).sort_index())
print(r[r.deadheat].head(5)[['rid','pays','top3set','hit','pay','box','zero']])
