import sys, json, numpy as np, pandas as pd
sys.path.insert(0,'/home/workdir/banma-hyo/validations/age4flat_h2m_minus_shadow_20270101')
exec(open('/home/workdir/banma-hyo/validations/age4flat_h2m_minus_shadow_20270101/validate_port.py').read().split("D=pd.DataFrame(rows)")[0])
D=pd.DataFrame(rows)
print(pd.crosstab(D.p_class_up.fillna(-1),D.g_class_up.fillna(-1)))
print(pd.crosstab(D.p_class_drop.fillna(-1),D.g_class_drop.fillna(-1)))
x=D[(D.p_class_up.fillna(-1)!=D.g_class_up)].head(12)
for r in x.itertuples():
    nm=[e['name'] for e in cm[r.rid]['entries'] if e['umaban']==r.umaban][0]
    past=[q for q in Hs.S[FA.N(nm)] if q[0]<cm[r.rid]['date']][-2:]
    print(r.rid,r.umaban,cm[r.rid]['name'],'p',r.p_class_up,'g',r.g_class_up,r.g_class_drop,[(q[0],q[1],Hs.rname.get(q[1]),q[2],q[3]) for q in past])
a=pd.read_csv('/home/workdir/banma-hyo/teammate_data/banei-anauma/anauma/hit_loop/horse_features9.csv',nrows=3); print(a.columns.tolist())
