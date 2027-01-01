
import pandas as pd, numpy as np
pd.set_option('display.width', 250); pd.set_option('display.max_rows', 400); pd.set_option('display.max_columns', 40)
OUT='/home/workdir/banma-hyo/validations/rebuild_data_usability_20270101/'
A=pd.read_pickle(OUT+'_model_race_level.pkl')
R=pd.read_csv('/home/workdir/banma-hyo/validations/fourth_horse_addon_20270101/race_base_outcomes.csv')
A['m_zero']=((A.m_k==0)&(~A.deadheat.astype(bool))).astype(int)
fw=R[R.rid.isin(A.rid.unique())].copy()
A['year']=A.date.str[:4]
def agg(d, hit,pay,zero):
    return dict(n=len(d), hits=int(d[hit].sum()), hit_rate=round(d[hit].mean()*100,2), roi=round(d[pay].sum()/(600*len(d))*100,2), zero=int(d[zero].sum()))
rows=[]
for lay in ['≤3歳','≥4歳平場','重賞','合計']:
    d=fw if lay=='合計' else fw[fw.layer==lay]
    rows.append(dict(model='本番 H_prev_all3', layer=lay, **agg(d,'hit','pay','zero')))
for m,g in A.groupby('model'):
    for lay in ['≤3歳','≥4歳平場','重賞','合計']:
        d=g if lay=='合計' else g[g.layer==lay]
        rows.append(dict(model=m, layer=lay, **agg(d,'m_hit','m_pay','m_zero')))
T=pd.DataFrame(rows); print(T.to_string()); T.to_csv(OUT+'model_compare_forward_by_layer.csv',index=False)
rows=[]
for y in ['2024','2025','2026']:
    d=fw[fw.date.str[:4]==y]; rows.append(dict(model='本番 H_prev_all3', year=y, **agg(d,'hit','pay','zero')))
    for m,g in A.groupby('model'):
        d=g[g.year==y]; rows.append(dict(model=m, year=y, **agg(d,'m_hit','m_pay','m_zero')))
T=pd.DataFrame(rows); print(T.pivot(index='model',columns='year',values=['hits','roi','zero']).to_string()); T.to_csv(OUT+'model_compare_forward_by_year.csv',index=False)
rows=[]
for bd in ['乾<1.8','雨1.8-2.9','重≥3.0','不明']:
    d=fw[fw.band_prerace==bd]
    if len(d)==0: continue
    rows.append(dict(model='本番 H_prev_all3', band_prerace=bd, **agg(d,'hit','pay','zero')))
    for m,g in A.groupby('model'):
        dd=g[g.band_prerace==bd]; rows.append(dict(model=m, band_prerace=bd, **agg(dd,'m_hit','m_pay','m_zero')))
T=pd.DataFrame(rows); print(T.to_string()); T.to_csv(OUT+'model_compare_forward_by_prerace_moisture_band.csv',index=False)
# layer x year for key models
rows=[]
for m in ['P2_gate_bag_rankblend','P4_layer_rule','NP_P2_gate']:
    g=A[A.model==m]
    for y in ['2024','2025','2026']:
        for lay in ['≤3歳','≥4歳平場','重賞']:
            d=g[(g.year==y)&(g.layer==lay)]; b=fw[(fw.date.str[:4]==y)&(fw.layer==lay)]
            rb=agg(b,'hit','pay','zero'); rm=agg(d,'m_hit','m_pay','m_zero')
            rows.append(dict(model=m, year=y, layer=lay, n=rb['n'], base_hits=rb['hits'], base_roi=rb['roi'], base_zero=rb['zero'], m_hits=rm['hits'], m_roi=rm['roi'], m_zero=rm['zero'], d_roi=round(rm['roi']-rb['roi'],2)))
T=pd.DataFrame(rows); print(T.to_string()); T.to_csv(OUT+'model_compare_layer_by_year.csv',index=False)
# overlap: model hits vs production hits, payout profile
rows=[]
fb=fw.set_index('rid')
for m,g in A.groupby('model'):
    g=g.set_index('rid')
    both=(g.m_hit==1)&(fb.hit==1); onlym=(g.m_hit==1)&(fb.hit==0); onlyb=(g.m_hit==0)&(fb.hit==1)
    same_box=g.mbox.apply(set)==fb.box.apply(lambda x: set(int(v) for v in str(x).split('-')))
    rows.append(dict(model=m, both_hit=int(both.sum()), model_only_hit=int(onlym.sum()), prod_only_hit=int(onlyb.sum()),
        model_only_avg_pay=round(g.m_pay[onlym].mean(),0), prod_only_avg_pay=round(fb.pay[onlyb].mean(),0),
        same_box_rate=round(same_box.mean(),4),
        avg_pay_when_hit_model=round(g.m_pay[g.m_hit==1].mean(),0), avg_pay_when_hit_prod=round(fb.pay[fb.hit==1].mean(),0)))
T=pd.DataFrame(rows); print(T.to_string()); T.to_csv(OUT+'model_vs_prod_hit_overlap.csv',index=False)
# bootstrap CI of ROI diff by meeting day for P4 and NP_P2_gate and P2
rng=np.random.default_rng(42)
rows=[]
days=np.array(sorted(fw.date.unique()))
for m in A.model.unique():
    g=A[A.model==m].set_index('rid')
    d=pd.DataFrame({'date':fb.date,'mp':g.m_pay,'bp':fb.pay})
    grp=d.groupby('date').agg(mp=('mp','sum'),bp=('bp','sum'),n=('mp','size'))
    obs=(grp.mp.sum()-grp.bp.sum())/(600*grp.n.sum())*100
    idx=rng.integers(0,len(grp),size=(2000,len(grp)))
    bs=[]
    MP=grp.mp.values; BP=grp.bp.values; N=grp.n.values
    for i in idx:
        bs.append((MP[i].sum()-BP[i].sum())/(600*N[i].sum())*100)
    bs=np.array(bs)
    rows.append(dict(model=m, d_roi_pt=round(obs,2), ci_lo=round(np.percentile(bs,2.5),2), ci_hi=round(np.percentile(bs,97.5),2), p_model_better=round((bs>0).mean(),3)))
T=pd.DataFrame(rows); print(T.to_string()); T.to_csv(OUT+'model_vs_prod_roi_diff_bootstrap.csv',index=False)
