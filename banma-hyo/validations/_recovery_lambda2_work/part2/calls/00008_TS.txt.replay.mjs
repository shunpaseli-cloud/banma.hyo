"use strict";
(async () => {
    const { writeFile } = globalThis.__stub;
    const O = "/home/workdir/banma-hyo/validations/adjusted_time_salvage_20270101_lambda2";
    const verify = `#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""補正係数と補正持ち時計特徴量の point-in-time 検証（読み取り専用入力、出力は本フォルダのみ）。
1) adjustment_coefs_monthly.json の各エントリについて、「その月の初日（2023年1月は当日）より前」のデータだけで
   最小二乗を独立に再推定し、n_train と係数が一致するかを確認する。
2) 一致を確認した係数で adj_time を作り直し、馬ごとに当日より前の近3走から w3/best3/pmargin を再計算し、
   _time_features.pkl の値と全行比較する。
3) 参考: 並行ベース再建 phase4_time_components の列と被覆を確認（prev_adj_time 等は使わない）。
"""
import json, numpy as np, pandas as pd
V='/home/workdir/banma-hyo/validations'
SRC=f'{V}/adjusted_time_salvage_20261228'
OUT=f'{V}/adjusted_time_salvage_20270101_lambda2'
H=pd.read_pickle(f'{V}/zero_hit_structure_deep_dive_20261228/_horses_enriched2.pkl')
z=H[['rid','date','layer','umaban','horse','status','time_sec','moisture','sled']].copy()
z['umaban']=z.umaban.astype(int); z['month']=z.date.str[:7]
LAYERS=['≤3歳','≥4歳平場','重賞']
def design(df,fill):
    m=df.moisture.fillna(fill['m']).values.astype(float); s=df.sled.fillna(fill['s']).values.astype(float)
    X=[np.ones(len(df)),m,m**2,s]+[(df.layer==L).values.astype(float) for L in LAYERS[1:]]
    return np.c_[tuple(X)]
ok=z.time_sec.notna()&z.status.isin(['finished'])
J=json.load(open(f'{SRC}/adjustment_coefs_monthly.json'))
rows=[]; z['adj_time']=np.nan
ji=0
for mth,g in z.groupby('month',sort=True):
    groups=[(d,gd) for d,gd in g.groupby('date',sort=True)] if mth=='2023-01' else [(mth+'-01',g)]
    for d,gd in groups:
        e=J[ji]; ji+=1
        tr=z[ok&(z.date<d)&z.moisture.notna()&z.sled.notna()]
        assert e['month']==mth and (mth!='2023-01' or e['date']==d)
        max_train_date=tr.date.max() if len(tr) else None
        if len(tr)<60:
            z.loc[gd.index,'adj_time']=z.loc[gd.index,'time_sec']
            rows.append(dict(month=mth,cutoff=d,n_train_json=e['n_train'],n_train_recalc=len(tr),coef_maxabsdiff=np.nan if e['coef'] is None else 'json_has_coef',max_train_date=max_train_date,pit_ok=(e['coef'] is None and e['n_train']==len(tr))))
            continue
        fill=dict(m=tr.moisture.mean(),s=tr.sled.mean())
        coef,*_=np.linalg.lstsq(design(tr,fill),tr.time_sec.values,rcond=None)
        diff=float(np.max(np.abs(coef-np.array(e['coef']))))
        z.loc[gd.index,'adj_time']=z.loc[gd.index,'time_sec'].values-design(z.loc[gd.index],fill)@coef
        rows.append(dict(month=mth,cutoff=d,n_train_json=e['n_train'],n_train_recalc=len(tr),coef_maxabsdiff=diff,max_train_date=max_train_date,
                         pit_ok=(e['n_train']==len(tr) and diff<1e-6 and (max_train_date is None or max_train_date<d))))
assert ji==len(J)
z.loc[~ok,'adj_time']=np.nan
C=pd.DataFrame(rows); C.to_csv(f'{OUT}/pit_check_coefs.csv',index=False,encoding='utf-8-sig')
print('coef entries',len(C),'pit_ok all:',bool(C.pit_ok.all()),'max coef diff',pd.to_numeric(C.coef_maxabsdiff,errors='coerce').max())
z['margin_sec']=z.time_sec-z.groupby('rid').time_sec.transform('min')
z=z.sort_values(['horse','date','rid']).reset_index(drop=True)
res={k:np.full(len(z),np.nan) for k in ['w3','best3','pmargin']}
for horse,g in z.groupby('horse',sort=False):
    past=[]
    for d,gd in g.groupby('date',sort=True):
        timed=[p for p in past if not np.isnan(p[1])]; last3=timed[-3:][::-1]
        for i in gd.index:
            if last3:
                w=np.array([0.5,0.3,0.2][:len(last3)]); w=w/w.sum()
                res['w3'][i]=float(np.sum(w*np.array([p[1] for p in last3]))); res['best3'][i]=float(min(p[1] for p in last3))
            if past and not np.isnan(past[-1][2]): res['pmargin'][i]=float(np.clip(past[-1][2],0,30))
            assert all(p[0]<d for p in past)
        for i in gd.index: past.append((d,z.at[i,'adj_time'],z.at[i,'margin_sec']))
for k,v in res.items(): z[k+'_re']=v
T=pd.read_pickle(f'{SRC}/_time_features.pkl')
M=T.merge(z[['rid','umaban','w3_re','best3_re','pmargin_re']],on=['rid','umaban'],how='left')
out={}
for k in ['w3','best3','pmargin']:
    a=M[k].values; b=M[k+'_re'].values
    both=~np.isnan(a)&~np.isnan(b); nan_mismatch=int((np.isnan(a)!=np.isnan(b)).sum())
    out[k]=dict(rows=len(M),nonnull=int(both.sum()),maxabsdiff=float(np.max(np.abs(a[both]-b[both]))) if both.any() else None,nan_mismatch=nan_mismatch)
print('feature recompute',out)
# phase4 参考
P=pd.read_csv('/home/workdir/banma-v2-rebuild/share_for_lambda/phase4_time_components.csv.gz')
print('phase4 cols',list(P.columns)[:40],'rows',len(P))
json.dump(dict(coef_entries=len(C),coef_pit_ok=bool(C.pit_ok.all()),feature_recompute=out,phase4_cols=list(P.columns),phase4_rows=len(P)),open(f'{OUT}/pit_check_summary.json','w'),ensure_ascii=False,indent=1,default=str)
`;
    await writeFile({ path: O + "/verify_pit.py", contents: verify });
    const r6 = await shell({ command: `cd ${O} && PYTHONDONTWRITEBYTECODE=1 python3 verify_pit.py 2>&1 | tail -20`, block_until_ms: 600000 });
    console.log(r6.stdout);
})().catch(e => { console.error("CELLERR", e && e.message); });
