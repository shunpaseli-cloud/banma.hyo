#!/usr/bin/env python3
# 復旧の再実行用入力（消えた外部入力の代わり）。どれも公式データか /workspace の既存ファイルから決まるもの。
import os, json, glob, re, shutil
import pandas as pd, numpy as np
ROOT='/workspace/banma-hyo/recovery_replay_lambda2_run4/home_workdir/banma-hyo'
MON=ROOT+'/data_dig_lambda2/raw/monthly'; os.makedirs(MON,exist_ok=True); os.makedirs(ROOT+'/data_dig_lambda2/outputs',exist_ok=True)
src={}
for y in (2019,2020,2021):
    for m in range(1,13): src[(y,m)]=f'/workspace/banma-hyo/data_dig_lambda2/official/cache/races_{y}_{m:02d}.download'
for y in (2022,2023):
    for m in range(1,13): src[(y,m)]=f'/workspace/banma_confidence_backtest_2023_2026/cache/races_{y}_{m:02d}.download'
for y in (2024,2025):
    for m in range(1,13): src[(y,m)]=f'/workspace/banma_relative_weight_2024_2025/cache/races_{y}_{m:02d}.download'
for m in range(1,11): src[(2026,m)]=f'/workspace/banma_confidence_backtest_2023_2026/cache/races_2026_{m:02d}.download'
A4='/workspace/banma-hyo/validations/h_pipeline_extend_20270101/age4flat_lambda2/official/cache'
src[(2026,11)]=f'{A4}/races_2026_11.download'; src[(2026,12)]=f'{A4}/races_2026_12.download'
man=[]
for (y,m),p in sorted(src.items()):
    assert os.path.exists(p),p
    dst=f'{MON}/races_{y}_{m:02d}.zip'
    if not os.path.exists(dst): shutil.copyfile(p,dst)
    man.append(dict(ym=f'{y}-{m:02d}',source=p))
json.dump(man,open(ROOT+'/data_dig_lambda2/raw/monthly/_replay_sources.json','w'),indent=1)
# horselist from the same JSON conversions
H=[]
for p in json.load(open('/workspace/banma-hyo/data_dig_lambda2/outputs/_sources_manifest_recovery.json')):
    H+=json.load(open(p['path']))['tables']['horselist']
h=pd.DataFrame(H); h['rid']=h['競走年月日']+'-R'+h['レース番号'].astype(int).map('{:02d}'.format); h['umaban']=h['馬番'].astype(int)
h=h.drop_duplicates(['rid','umaban']); h['date']=pd.to_datetime(h['競走年月日']).dt.strftime('%Y-%m-%d')
h['horse']=h['馬名'].str.strip(); h['birth_date']=h['生年月日']; h['horse_key']=h.horse+'|'+h.birth_date
ST={'競走中止':'dnf','競走取止め':'race_cancelled','競走除外':'excluded','出走取消':'scratch','失格':'disqualified'}
h['post_status_raw']=np.where(h['着順'].str.strip().str.isdigit(),'',h['着差'])
h['post_status']=[('finished' if f.strip().isdigit() else ST.get(d.strip(),'unknown')) for f,d in zip(h['着順'],h['着差'])]
h['post_finish']=pd.to_numeric(h['着順'],errors='coerce')
d=h[['rid','date','umaban','horse','birth_date','horse_key','post_status','post_status_raw','post_finish']].sort_values(['date','rid','umaban'])
d.to_csv(ROOT+'/data_dig_lambda2/outputs/d_status_history_v4.csv',index=False)
print('d_status',len(d),d.post_status.value_counts().to_dict())
b=h[['rid','date','umaban','horse','horse_key']].copy()
b['pre_burden_raw']=h['負担重量'].values
b['pre_sled_kg']=pd.to_numeric(h['負担重量'].str.extract(r'(\d+(?:\.\d+)?)')[0],errors='coerce').values
b['pre_sire']=h['父馬名'].values; b['pre_dam']=h['母馬名'].values; b['pre_damsire']=h['母父馬名'].values; b['pre_age']=pd.to_numeric(h['齢'],errors='coerce').values
def starts(s):
    try: return sum(int(x) for x in str(s).split('-'))
    except: return np.nan
b['pre_career_starts']=[starts(s) for s in h['全成績']]
b.sort_values(['date','rid','umaban']).to_csv(ROOT+'/data_dig_lambda2/outputs/b_runner_prerace_attrs_2019_2026_v2.csv',index=False)
print('b',len(b),'sled missing',b.pre_sled_kg.isna().mean())
# race_dataset の代わり（prerace_moist のみ）: キットの pred_prevday_moisture、12月13日〜21日は記録に残る保存値、他は空（stageD は直前開催にフォールバック）
K=pd.read_csv('/workspace/banma_band_winner_profiles/prevday_v2/kit/races.csv')
rm=pd.read_csv('/workspace/banma-hyo/data_dig_lambda2/outputs/races_moisture_payout_2019_2026_recovery.csv')
rr=rm[(rm.date>='2023-01-02')&(rm.date<='2026-12-21')][['rid','date']].copy()
pm=dict(zip(K.rid,K.pred_prevday_moisture))
SAVED={'2026-12-13':2.232959,'2026-12-14':2.135899,'2026-12-19':2.069561,'2026-12-20':1.972502,'2026-12-21':1.844720}
rr['pred_prevday_moisture']=rr.rid.map(pm)
rr['prerace_moist']=[SAVED.get(dd, v) for dd,v in zip(rr.date,rr.pred_prevday_moisture)]
rr['prerace_src']=np.where(rr.date.isin(list(SAVED)),'saved_band_prevday(record)',np.where(rr.pred_prevday_moisture.notna(),'kit_pred_prevday','none->stageD fallback'))
os.makedirs(ROOT+'/validations/missed_horse_profile_20270101',exist_ok=True)
rr.to_csv(ROOT+'/validations/missed_horse_profile_20270101/race_dataset.csv',index=False,encoding='utf-8-sig')
print('race_dataset',len(rr),rr.prerace_src.value_counts().to_dict())
