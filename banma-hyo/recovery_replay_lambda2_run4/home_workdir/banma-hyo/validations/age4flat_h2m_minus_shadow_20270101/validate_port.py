# 移植した特徴量を、検証の _features_age4flat.pkl（2026年3月〜12月21日の≥4歳平場）と突き合わせる。
import sys, json, numpy as np, pandas as pd
sys.path.insert(0,'/home/workdir/banma-hyo/validations/age4flat_h2m_minus_shadow_20270101')
import feats_a4 as FA
V=FA.V; E=V+'/h_pipeline_extend_20270101'
canon=json.load(open(E+'/canonical_races_ext.json'))
tabs=[json.load(open(E+f'/official/obihiro_2026_{m}.json'))['tables'] for m in (11,12)]
rides=pd.read_csv(V+'/jockey_weekly_2023_2026/horse_rides_dataset.csv',encoding='utf-8-sig')
lay=rides.groupby('race_id').layer.first().to_dict()
Hs=FA.History(canon,tabs,lay)
F=pd.read_pickle(V+'/age4flat_specific_features_20270101/_features_age4flat.pkl'); F=F[(F.layer=='≥4歳平場')&(F.rid>='20260301')]
RD=pd.read_csv(V+'/missed_horse_profile_20270101/race_dataset.csv',encoding='utf-8-sig'); pm=dict(zip(RD.rid,RD.prerace_moist))
cm={r['race_id']:r for r in canon}
rows=[]; zr=[]
for rid,g in F.groupby('rid'):
    r=cm.get(rid)
    if r is None: continue
    ents=[dict(umaban=e['umaban'],name=e['name'],age=e['age'],sled_weight=e['sled_weight']) for e in r['entries']]
    P=Hs.features(r['date'],r['name'],ents,pm.get(rid,np.nan)).set_index('umaban')
    g=g.set_index('umaban')
    common=[u for u in g.index if u in P.index]
    if len(common)!=len(g): continue
    P=P.loc[common]; g=g.loc[common]
    zP=FA.zmat(P.reset_index()); zG=FA.zmat(g.reset_index())
    for i,u in enumerate(common):
        rows.append(dict(rid=rid,umaban=u,**{f'p_{f}':P.loc[u,f] for f in FA.FEATS},**{f'g_{f}':g.loc[u,f] for f in FA.FEATS}))
        zr.append(np.concatenate([zP[i],zG[i]]))
D=pd.DataFrame(rows); Z=np.array(zr); n=len(FA.FEATS)
res=[]
for j,f in enumerate(FA.FEATS):
    a=D[f'p_{f}'].astype(float); b=D[f'g_{f}'].astype(float); both=a.notna()&b.notna()
    eq=(np.isclose(a[both],b[both],atol=1e-6)).mean() if both.any() else np.nan
    nanagree=(a.isna()==b.isna()).mean()
    zc=np.corrcoef(Z[:,j],Z[:,n+j])[0,1]
    res.append(dict(feat=f,rows=len(D),nan_agree=round(nanagree,3),exact_eq=round(eq,3),z_corr=round(zc,3)))
R=pd.DataFrame(res); print(R.to_string()); R.to_csv('/home/workdir/banma-hyo/validations/age4flat_h2m_minus_shadow_20270101/port_check_202603_202612.csv',index=False)
print('races',D.rid.nunique())
