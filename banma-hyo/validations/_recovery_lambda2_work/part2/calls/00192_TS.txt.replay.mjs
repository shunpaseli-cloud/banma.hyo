"use strict";
(async () => {
    const { writeFile, shell } = globalThis.__stub;
    const s = `import json,numpy as np,pandas as pd,math
V='/home/workdir/banma-hyo/validations'
W=json.load(open('/workspace/banma-moisture-v2-runtime/frontend/analysis/moisture_v2/training_weather_daily.json'))['days']
def sh(d,k): return (pd.Timestamp(d)+pd.Timedelta(days=k)).strftime('%Y-%m-%d')
def v1(t):
    a,b,c=W.get(t),W.get(sh(t,-1)),W.get(sh(t,-2))
    if None in (a,b,c): return np.nan
    v=2.330+.036*a['precipitation_sum']+.038*b['precipitation_sum']+.002*a['relative_humidity_2m_mean']-.132*sum(x['et0_fao_evapotranspiration'] for x in (a,b,c))
    return math.floor(max(.5,min(8,v))*10+.5)/10
P2=np.load(f'{V}/feature29_importance_20261227/_wf_models.npz'); IDX=pd.read_csv('/workspace/banma_age_models/outputs/horse_index.csv')
IDX['est']=P2['design'][:,0]; g=IDX.groupby('rid').agg(date=('date','first'),est=('est','first')).reset_index()
g['v1']=[v1(d) for d in g.date]; m=g.v1.notna()
print('races',len(g),'v1あり',m.sum(),'完全一致率',round((np.isclose(g.est[m],g.v1[m])).mean(),3),'corr',round(g.est[m].corr(g.v1[m]),3),'MAE',round((g.est[m]-g.v1[m]).abs().mean(),3))
print(g[m&~np.isclose(g.est,g.v1)].head(8).to_string())
print('est の値の例',g.est.describe().to_dict())
L=json.load(open('/workspace/banma-moisture-state/moisture_prediction_log.json'))
rs=L['races']; ks=sorted(rs); print('log races',len(ks),ks[0],ks[-1]); r0=rs[ks[-1]]; print({k:(str(v)[:120]) for k,v in r0.items()})
RD=pd.read_csv(f'{V}/missed_horse_profile_20270101/race_dataset.csv',encoding='utf-8-sig'); print([c for c in RD.columns if 'moist' in c]); print(RD[['rid','date']+[c for c in RD.columns if 'moist' in c]].head(3).to_string())
`;
    await writeFile({ path: O + "/_chk_est.py", contents: s });
    const r = await shell({ command: `cd ${O} && python3 _chk_est.py`, block_until_ms: 200000 });
    console.log(r.stdout.slice(-6000), r.stderr.slice(-1500));
})().catch(e => { console.error("CELLERR", e && e.message); });
