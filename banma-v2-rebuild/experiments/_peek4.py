import pandas as pd, ast
r=pd.read_csv('/home/workdir/banma-hyo/validations/one_hit_vs_zero_hit_20261228/_baseline_race.csv')
h=pd.read_csv('/home/workdir/banma-hyo/validations/one_hit_vs_zero_hit_20261228/_baseline_horse_scores.csv')
m=r.set_index('rid')
def mk(df):
    t=df.groupby('rid').head(3)
    return t.groupby('rid').umaban.apply(lambda s:'-'.join(map(str,sorted(s)))).reindex(m.index)
b1=mk(h.sort_values(['rid','score','umaban'],ascending=[True,False,True]))
bad=m.index[b1!=m.box]
print('mismatch', list(bad))
for rid in bad:
    print(rid, 'stored', m.loc[rid,'box'])
    print(h[h.rid==rid].sort_values('score',ascending=False).to_string())
def zc(row):
    b=set(map(int,row.box.split('-'))); t=set(ast.literal_eval(row.top3set))
    return int(len(b&t)==0)
zz=r.apply(zc,axis=1)
print(r[zz!=r.zero][['rid','box','top3set','pays','hit','pay','zero','deadheat']])
# mem in box?
memr=h[h.mem]
inbox=[str(u) in m.loc[rid,'box'].split('-') for rid,u in zip(memr.rid,memr.umaban)]
print('mem in stored box', sum(inbox), len(inbox))
