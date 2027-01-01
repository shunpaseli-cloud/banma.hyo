import pickle, pandas as pd, numpy as np
D=pickle.load(open('stage2_features.pkl','rb')); EV=D['EV']
B=EV['baseline_H_prev_all3']
PER={'val2025':lambda d:'2025-01-01'<=d<='2025-12-31','train':lambda d:d<='2025-12-31','test2026':lambda d:d>='2026-01-01','confirm':lambda d:'2025-01-01'<=d<='2026-11-07','all':lambda d:True}
def met(E,pn):
    m=E.date.map(PER[pn]).values
    n=m.sum(); return int(E.hit[m].sum()), E.pay[m].sum()/(n*600)*100, int(E.zero[m].sum())
rows=[]
for nm,E in EV.items():
    r={'cand':nm}
    for pn in PER:
        h,roi,z=met(E,pn); hb,rb,zb=met(B,pn)
        r[pn]=f"{h-hb:+d}/{roi-rb:+.1f}/{z-zb:+d}"
    rows.append(r)
T=pd.DataFrame(rows)
pd.set_option('display.width',250); pd.set_option('display.max_rows',200); pd.set_option('display.max_colwidth',40)
print(T.to_string(index=False))
