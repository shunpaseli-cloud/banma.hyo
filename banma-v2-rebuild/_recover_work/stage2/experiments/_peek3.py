import pandas as pd, ast
r=pd.read_csv('/home/workdir/banma-hyo/validations/one_hit_vs_zero_hit_20261228/_baseline_race.csv')
h=pd.read_csv('/home/workdir/banma-hyo/validations/one_hit_vs_zero_hit_20261228/_baseline_horse_scores.csv')
# box from score desc, tie umaban asc
hh=h.sort_values(['rid','score','umaban'],ascending=[True,False,True])
top=hh.groupby('rid').head(3)
box=top.groupby('rid').umaban.apply(lambda s:'-'.join(map(str,sorted(s))))
m=r.set_index('rid')
print('box match score-desc', (box.reindex(m.index)==m.box).mean())
hh=h.sort_values(['rid','score','umaban'],ascending=[True,False,False])
top=hh.groupby('rid').head(3)
box2=top.groupby('rid').umaban.apply(lambda s:'-'.join(map(str,sorted(s))))
print('box match tie umaban desc', (box2.reindex(m.index)==m.box).mean())
# ties at boundary
g=h.groupby('rid').score
# check duplicate scores
print('dup scores within race', h.duplicated(['rid','score']).sum())
# mem horses
print(h[h.mem].head(10))
print('races with mem', h[h.mem].rid.nunique())
# hit check
def hitcalc(row):
    pays=ast.literal_eval(row.pays); b=set(map(int,row.box.split('-')))
    tot=0; hit=0
    for combo,yen in pays:
        if set(combo)==b: hit=1; tot+=yen
    return hit, tot
res=r.apply(hitcalc,axis=1,result_type='expand')
print('hit agree', (res[0]==r.hit).mean(), 'pay agree', (res[1]==r.pay).mean())
# zero
def zc(row):
    b=set(map(int,row.box.split('-'))); t=set(ast.literal_eval(row.top3set))
    return int(len(b&t)==0)
print('zero agree', (r.apply(zc,axis=1)==r.zero).mean())
print('total', len(r), r.hit.sum(), r.pay.sum(), r.zero.sum(), r.pay.sum()/(len(r)*600)*100)
for name,mask in {'2025':r.date.str[:4]=='2025','2026':r.date.str[:4]=='2026','check':(r.date>='2025-01-01')&(r.date<='2026-11-07')}.items():
    s=r[mask]; print(name,len(s),s.hit.sum(),round(s.hit.mean()*100,2),round(s.pay.sum()/(len(s)*600)*100,2),s.zero.sum())
    for L,ss in s.groupby('layer'):
        print('   ',L,len(ss),ss.hit.sum(),round(ss.hit.mean()*100,2),round(ss.pay.sum()/(len(ss)*600)*100,2),ss.zero.sum())
