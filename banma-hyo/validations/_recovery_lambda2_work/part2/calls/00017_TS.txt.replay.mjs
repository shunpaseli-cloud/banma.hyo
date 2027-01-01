"use strict";
(async () => {
    const { writeFile } = globalThis.__stub;
    const build = `#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""補正持ち時計（2019〜2022年走歴で補った版）。12月28日 build_time_features.py と同じ定義で、
過去データに data_dig_lambda2/outputs/a_history_2019_2022_v2.csv（読むだけ）を前置する。
- 補正係数: 走破タイム ~ 水分 + 水分^2 + 橇重量 + 層ダミー を、各月初日より前の全データ（2019年〜）で毎月推定（2019年1月は当日より前の日のみ）。
- 2019〜2022年の層は近似: レース名が「第◯回」で始まる→重賞、出走馬の最高年齢≤3→≤3歳、それ以外→≥4歳平場。
- 過去走の水分は過去レースの公式水分（post_moisture_pct、対象レースより前の確定情報なので発走前に既知）。
- 馬の識別は「馬名|生年月日」（2023年以降は horse_key、2019〜2022年は horse_key の _ を | に変換）。
出力は本フォルダのみ。"""
import numpy as np, pandas as pd, json
V='/home/workdir/banma-hyo/validations'
OUT=f'{V}/adjusted_time_salvage_20270101_lambda2'
H=pd.read_pickle(f'{V}/zero_hit_structure_deep_dive_20261228/_horses_enriched2.pkl')
z1=H[['rid','date','layer','umaban','horse_key','status','time_sec','moisture','sled']].copy()
z1['ok']=z1.time_sec.notna()&z1.status.isin(['finished']); z1['src']='2023+'
A=pd.read_csv('/home/workdir/banma-hyo/data_dig_lambda2/outputs/a_history_2019_2022_v2.csv')
A=A[A.date<'2023-01-01'].copy()
g=A.groupby('rid')
grade=g.pre_race_name.first().fillna('').str.match(r'^第[０-９0-9]+回')
maxage=g.pre_age.max()
lay=np.where(grade,'重賞',np.where(maxage<=3,'≤3歳','≥4歳平場'))
A['layer']=A.rid.map(dict(zip(grade.index,lay)))
z0=pd.DataFrame(dict(rid=A.rid,date=A.date,layer=A.layer,umaban=A.umaban.astype(int),horse_key=A.horse_key.str.replace('_','|',n=1,regex=False),
    status=np.where(A.post_time_sec.notna(),'finished','other'),time_sec=A.post_time_sec,moisture=A.post_moisture_pct,sled=A.pre_sled_kg,ok=A.post_time_sec.notna(),src='2019-2022'))
z=pd.concat([z0,z1],ignore_index=True); z['umaban']=z.umaban.astype(int); z['month']=z.date.str[:7]
LAYERS=['≤3歳','≥4歳平場','重賞']
def design(df,fill):
    m=df.moisture.fillna(fill['m']).values.astype(float); s=df.sled.fillna(fill['s']).values.astype(float)
    return np.c_[tuple([np.ones(len(df)),m,m**2,s]+[(df.layer==L).values.astype(float) for L in LAYERS[1:]])]
ok=z.ok.values; z['adj_time']=np.nan; log=[]
first=z.month.min()
for mth,gm in z.groupby('month',sort=True):
    groups=[(d,gd) for d,gd in gm.groupby('date',sort=True)] if mth==first else [(mth+'-01',gm)]
    for d,gd in groups:
        tr=z[ok&(z.date<d)&z.moisture.notna()&z.sled.notna()]
        if len(tr)<60:
            z.loc[gd.index,'adj_time']=z.loc[gd.index,'time_sec']; log.append(dict(month=mth,cutoff=d,n_train=len(tr),max_train_date=None,coef=None)); continue
        assert tr.date.max()<d
        fill=dict(m=tr.moisture.mean(),s=tr.sled.mean())
        coef,*_=np.linalg.lstsq(design(tr,fill),tr.time_sec.values,rcond=None)
        z.loc[gd.index,'adj_time']=z.loc[gd.index,'time_sec'].values-design(z.loc[gd.index],fill)@coef
        log.append(dict(month=mth,cutoff=d,n_train=len(tr),max_train_date=tr.date.max(),coef=coef.tolist()))
z.loc[~ok,'adj_time']=np.nan
json.dump(log,open(f'{OUT}/adjustment_coefs_monthly_hist2019.json','w'),ensure_ascii=False,indent=1)
z['margin_sec']=z.time_sec-z.groupby('rid').time_sec.transform('min')
z=z.sort_values(['horse_key','date','rid']).reset_index(drop=True)
res={k:np.full(len(z),np.nan) for k in ['w3','best3','pmargin','n_prev_timed']}
for hk,gh in z.groupby('horse_key',sort=False):
    past=[]
    for d,gd in gh.groupby('date',sort=True):
        timed=[p for p in past if not np.isnan(p[1])]; last3=timed[-3:][::-1]
        for i in gd.index:
            if last3:
                w=np.array([0.5,0.3,0.2][:len(last3)]); w=w/w.sum()
                res['w3'][i]=float(np.sum(w*np.array([p[1] for p in last3]))); res['best3'][i]=float(min(p[1] for p in last3)); res['n_prev_timed'][i]=len(last3)
            if past and not np.isnan(past[-1][2]): res['pmargin'][i]=float(np.clip(past[-1][2],0,30))
        for i in gd.index: past.append((d,z.at[i,'adj_time'],z.at[i,'margin_sec']))
for k,v in res.items(): z[k]=v
BH=pd.read_csv(f'{V}/one_hit_vs_zero_hit_20261228/_baseline_horse_scores.csv'); BH['umaban']=BH.umaban.astype(int)
T=BH.merge(z[z.src=='2023+'][['rid','umaban','w3','best3','pmargin','n_prev_timed']],on=['rid','umaban'],how='left')
assert len(T)==len(BH)
cover={}
for src,dst in [('w3','z_time_w3'),('best3','z_time_best3'),('pmargin','z_prev_margin')]:
    cover[dst]=float(T[src].notna().mean())
    v=T[src].fillna(T.groupby('rid')[src].transform('median')); v=v.fillna(v.median())
    T[dst+'_raw']=-v; gr=T.groupby('rid')[dst+'_raw']; mu=gr.transform('mean'); sd=gr.transform('std').fillna(0)
    T[dst]=np.where(sd>1e-9,(T[dst+'_raw']-mu)/sd.where(sd>1e-9,1),0.0); T[dst+'_missing']=T[src].isna().astype(int)
T.to_pickle(f'{OUT}/_time_features_hist2019.pkl'); T.to_csv(f'{OUT}/time_features_hist2019.csv',index=False,encoding='utf-8-sig')
O=pd.read_pickle(f'{V}/adjusted_time_salvage_20261228/_time_features.pkl')
T['half']=T.date.str[:4]+np.where(T.date.str[5:7]<='06','前半','後半')
cov=pd.DataFrame({'hist_w3':T.w3.notna(),'orig_w3':O.w3.notna(),'half':T.half}).groupby('half').mean().round(3)
cov.to_csv(f'{OUT}/coverage_hist_vs_orig.csv',encoding='utf-8-sig')
print('coverage',cover); print(cov.to_string())
`;
    await writeFile({ path: O + "/build_time_features_hist2019.py", contents: build });
    const r3 = await shell({ command: `cd ${O} && PYTHONDONTWRITEBYTECODE=1 python3 build_time_features_hist2019.py 2>&1 | tail -20; tail -3 run_partial_adoption.log`, block_until_ms: 800000 });
    console.log(r3.stdout);
})().catch(e => { console.error("CELLERR", e && e.message); });
