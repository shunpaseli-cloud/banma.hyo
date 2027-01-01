"use strict";
(async () => {
    const { shell, writeFile } = globalThis.__stub;
    const O = "/home/workdir/banma-hyo/validations/baseline_backfill_2019_2022_lambda2";
    const a = `#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""段階A: NAR公式 月次ZIP（2019年1月〜2026年12月、読むだけ）から帯広ばんえいの全レースを同じ形式で取り出す。
出力: A_races.pkl（レース）, A_horses.pkl（出走馬）, A_payouts.pkl（三連単）。既にあれば作り直さない（再開用）。"""
import os, io, glob, zipfile, json, re
import numpy as np, pandas as pd
OUT=os.path.dirname(os.path.abspath(__file__))
if all(os.path.exists(f'{OUT}/{n}') for n in ['A_races.pkl','A_horses.pkl','A_payouts.pkl']):
    raise SystemExit('段階Aは済み')
OWN='/home/workdir/banma-hyo/data_dig_lambda2/raw/monthly'; CACHE='/workspace/banma_confidence_backtest_2023_2026/cache'
R=[];H=[];P=[];src=[]
def rd(z,key):
    n=[x for x in z.namelist() if key in x][0]
    d=pd.read_csv(io.BytesIO(z.read(n)),encoding='utf-8-sig',dtype=str)
    return d[d['競馬場'].fillna('').str.startswith('帯広')].copy()
for y in range(2019,2027):
    for m in range(1,13):
        ym=f'{y}_{m:02d}'
        f=f'{OWN}/races_{ym}.zip'
        if not os.path.exists(f): f=f'{CACHE}/races_{ym}.download'
        if not os.path.exists(f): src.append((ym,None)); continue
        z=zipfile.ZipFile(f); src.append((ym,f))
        r=rd(z,'racelist'); h=rd(z,'horselist'); p=rd(z,'payback')
        for d in (r,h,p): d['rid']=d['競走年月日'].str.slice(0,8)+'-R'+d['レース番号'].astype(int).map('{:02d}'.format)
        R.append(r); H.append(h); P.append(p)
R=pd.concat(R); H=pd.concat(H); P=pd.concat(P)
races=pd.DataFrame(dict(rid=R.rid.values,date=pd.to_datetime(R['競走年月日']).dt.strftime('%Y-%m-%d').values,race_no=R['レース番号'].astype(int).values,
    name=R['レース名'].values,kind=R['競走種類名称'].values,cond=R['条件'].values,moist=pd.to_numeric(R['馬場'],errors='coerce').values,
    weather=R['天候'].values,field_listed=pd.to_numeric(R['頭数'],errors='coerce').values,post_time=R['発走時刻'].values)).drop_duplicates('rid').sort_values('rid').reset_index(drop=True)
def fin(v):
    try: return float(int(v))
    except: return np.nan
horses=pd.DataFrame(dict(rid=H.rid.values,umaban=H['馬番'].astype(int).values,gate=pd.to_numeric(H['枠番'],errors='coerce').values,name=H['馬名'].str.strip().values,
    sex=H['性'].values,age=pd.to_numeric(H['齢'],errors='coerce').values,birth=H['生年月日'].values,jockey=H['騎手名'].fillna('').str.replace('　','').str.replace(' ','').values,
    sled=pd.to_numeric(H['負担重量'],errors='coerce').values,body_weight=pd.to_numeric(H['馬体重'],errors='coerce').values,
    finish_raw=H['着順'].fillna('').values,owner=H['馬主氏名'].values,breeder=H['生産牧場名'].values,trainer=H['調教師'].values))
horses['finish']=[fin(v) for v in horses.finish_raw]
horses['key']=horses.name+'_'+horses.birth.fillna('')
fr=horses.finish_raw
horses['status']=np.where(horses.finish.notna(),'finished',np.where(fr.str.contains('中止|失格'),'did_not_finish',np.where(fr.str.contains('取消|除外')|(fr==''),'scratched','other')))
horses['starter']=horses.status.isin(['finished','did_not_finish'])
horses=horses.drop_duplicates(['rid','umaban']).sort_values(['rid','umaban']).reset_index(drop=True)
pays=[]
for r in P.itertuples(index=False):
    d=r._asdict()
for _,r in P.iterrows():
    try:
        c=[int(r['３連単組番馬番1']),int(r['３連単組番馬番2']),int(r['３連単組番馬番3'])]; y=int(r['３連単払戻金（円）'])
        pays.append((r['rid'],c,y))
    except Exception: pass
payouts=pd.DataFrame(pays,columns=['rid','combo','yen'])
races.to_pickle(f'{OUT}/A_races.pkl'); horses.to_pickle(f'{OUT}/A_horses.pkl'); payouts.to_pickle(f'{OUT}/A_payouts.pkl')
json.dump(src,open(f'{OUT}/A_sources.json','w'),ensure_ascii=False,indent=0)
print('races',len(races),'horses',len(horses),'pays',len(payouts),'missing months',[s for s,f in src if f is None])
print(races.groupby(races.date.str[:4]).size().to_dict())
print(horses.status.value_counts().to_dict(), horses.finish_raw[~horses.finish_raw.str.fullmatch(r'\\d+')].value_counts().head(10).to_dict())
print('payback dup rids',payouts.rid.duplicated().sum())
`;
    await writeFile({ path: O + "/stageA_build_data.py", contents: a });
    const r = await shell({ command: `cd ${O} && PYTHONDONTWRITEBYTECODE=1 python3 stageA_build_data.py 2>&1 | tail -15`, block_until_ms: 600000 });
    console.log(r.stdout.slice(-4000));
})().catch(e => { console.error("CELLERR", e && e.message); });
