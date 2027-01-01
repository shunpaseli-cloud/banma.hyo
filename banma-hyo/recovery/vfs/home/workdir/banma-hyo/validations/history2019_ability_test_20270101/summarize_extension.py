
import pandas as pd, numpy as np
OUT='/home/workdir/banma-hyo/validations/history2019_ability_test_20270101/'
E=pd.read_csv(OUT+'extension_race_level_forward.csv.gz')
def agg(d):
    n=len(d)
    return pd.Series(dict(R=n, hits=int(d.hit.sum()), hit_rate=round(d.hit.mean()*100,2), roi=round(d.pay.sum()/(600*n)*100,2), zero=int(d.zero.sum()),
        base_hits=int(d.base_hit.sum()), base_roi=round(d.base_pay.sum()/(600*n)*100,2), base_zero=int(d.base_zero.sum())))
sel=E[E.cand.str.endswith('_sel')]
print('== selected, forward concat by scheme ==')
S=sel.groupby(['scheme','cand']).apply(agg).reset_index()
S['d_hits']=S.hits-S.base_hits; S['d_roi']=(S.roi-S.base_roi).round(2); S['d_zero']=S.zero-S.base_zero
print(S.to_string())
print('== by half ==')
H=sel.groupby(['scheme','cand','test_half']).apply(agg).reset_index()
H['d_hits']=H.hits-H.base_hits; H['d_roi']=(H.roi-H.base_roi).round(2)
print(H[['scheme','cand','test_half','R','hits','roi','zero','base_hits','base_roi','base_zero','d_hits','d_roi']].to_string())
print(pd.read_csv(OUT+'extension_selections.csv').to_string())
print('== fixed grid forward ==')
Fx=E[E.cand.str.endswith('_fixed') | E.cand.str.endswith('_standalone')]
G=Fx.groupby(['scheme','cand','lam','scale'], dropna=False).apply(agg).reset_index()
G['d_hits']=G.hits-G.base_hits; G['d_roi']=(G.roi-G.base_roi).round(2)
print(G.to_string())
S.to_csv(OUT+'extension_summary_forward.csv', index=False)
H.to_csv(OUT+'extension_summary_by_half.csv', index=False)
G.to_csv(OUT+'extension_fixed_grid_forward.csv', index=False)
