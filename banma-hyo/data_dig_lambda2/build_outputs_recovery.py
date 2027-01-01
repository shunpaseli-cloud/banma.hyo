#!/usr/bin/env python3
"""復旧: data_dig_lambda2/outputs の主なCSVを公式の月次ZIP（keiba.go.jp）から作り直す。
発走前の列と、レース後の列（post_ 接頭辞）を分ける。既存ファイルがあれば止まる。"""
import json, os, sys, glob, collections
import pandas as pd
DD='/workspace/banma-hyo/data_dig_lambda2'; OUT=DD+'/outputs'
SRC={}
for y in (2019,2020,2021): 
    for m in range(1,13): SRC[(y,m)]=f'{DD}/official/obihiro_{y}_{m:02d}.json'
for m in range(1,13):
    SRC[(2022,m)]=f'/workspace/banma_confidence_backtest_2023_2026/obihiro_2022_{m:02d}.json'
    SRC[(2023,m)]=f'/workspace/banma_confidence_backtest_2023_2026/obihiro_2023_{m:02d}.json'
    SRC[(2024,m)]=f'/workspace/banma_relative_weight_2024_2025/obihiro_2024_{m:02d}.json'
    SRC[(2025,m)]=f'/workspace/banma_relative_weight_2024_2025/obihiro_2025_{m:02d}.json'
for m in range(1,11): SRC[(2026,m)]=f'/workspace/banma_confidence_backtest_2023_2026/obihiro_2026_{m:02d}.json'
A4='/workspace/banma-hyo/validations/h_pipeline_extend_20270101/age4flat_lambda2/official'
SRC[(2026,11)]=f'{A4}/obihiro_2026_11.json'; SRC[(2026,12)]=f'{A4}/obihiro_2026_12.json'
miss=[k for k,p in SRC.items() if not os.path.exists(p)]
if miss: sys.exit(f'missing months {miss}')
H=[]; R=[]; PB=[]; man=[]
for (y,m),p in sorted(SRC.items()):
    d=json.load(open(p)); man.append(dict(ym=f'{y}-{m:02d}',path=p,retrieved_at_jst=d.get('retrieved_at_jst'),zip_sha256=d.get('zip_sha256'),counts=d.get('counts')))
    H+=d['tables']['horselist']; R+=d['tables']['racelist']; PB+=d['tables']['payback']
h=pd.DataFrame(H); r=pd.DataFrame(R); pb=pd.DataFrame(PB)
for df in (h,r,pb):
    df['date']=pd.to_datetime(df['競走年月日']).dt.strftime('%Y-%m-%d'); df['rid']=df['競走年月日']+'-R'+df['レース番号'].astype(int).map('{:02d}'.format)
h['umaban']=h['馬番'].astype(int); h['horse_key']=h['馬名'].str.strip()+'|'+h['生年月日']
h=h.drop_duplicates(['rid','umaban']); r=r.drop_duplicates('rid'); pb=pb.drop_duplicates('rid')
h=h.sort_values(['date','rid','umaban']).reset_index(drop=True)
def rec(s):
    try: a=[int(x) for x in str(s).split('-')]; return a if len(a)==4 else [None]*4
    except Exception: return [None]*4
POST={'着順':'post_finish','タイム':'post_time','着差':'post_margin','上がり3F':'post_last3f','人気':'post_popularity','馬体重':'post_body_weight_sameday','馬体重増減':'post_body_weight_diff_sameday'}
PRE={'枠番':'waku','馬名':'horse_name','性':'sex','齢':'age','毛色':'color','生年月日':'birth','父馬名':'sire','母馬名':'dam','母父馬名':'damsire','騎手名':'jockey','騎手所属':'jockey_aff','負担重量':'weight_carried','騎手成績':'pre_jockey_record_raw','調教師':'trainer','調教師所属':'trainer_aff','馬主氏名':'owner','生産牧場名':'breeder','全成績':'pre_career_raw','当競馬場成績':'pre_course_record_raw','最高タイム':'pre_best_time','最高タイム良馬場':'pre_best_time_good'}
x=h[['rid','date','umaban','horse_key']+list(PRE)+list(POST)].rename(columns={**PRE,**POST})
for pfx,col in (('pre_career','pre_career_raw'),('pre_jockey_record','pre_jockey_record_raw')):
    a=x[col].map(rec); 
    for i,k in enumerate(['1st','2nd','3rd','other']): x[f'{pfx}_{k}']=a.map(lambda v:v[i])
    x[f'{pfx}_starts']=x[[f'{pfx}_{k}' for k in ['1st','2nd','3rd','other']]].sum(axis=1,min_count=4)
os.makedirs(OUT,exist_ok=True)
def save(df,name):
    p=f'{OUT}/{name}'
    if os.path.exists(p): sys.exit(f'exists: {p}')
    df.to_csv(p,index=False); print('saved',name,len(df),flush=True)
# a: 2019〜2022年の走歴
rr=r.set_index('rid')
a=x[(x.date>='2019-01-01')&(x.date<='2022-12-30')].copy()
a['distance']=a.rid.map(rr['距離']); a['race_name']=a.rid.map(rr['レース名']); a['condition']=a.rid.map(rr['条件']); a['start_time']=a.rid.map(rr['発走時刻'])
a['post_track_moisture_official']=a.rid.map(rr['馬場']); a['post_weather']=a.rid.map(rr['天候'])
save(a,'a_history_2019_2022_v2.csv')
# b: 発走前の属性（2019〜2026年）
b=x.drop(columns=list(POST.values())).copy()
save(b,'b_runner_prerace_attrs_2019_2026_v2.csv')
# c: 転厩・馬主変更（同じ馬の前走と比べる）
c=x[['rid','date','umaban','horse_key','trainer','trainer_aff','owner']].copy().sort_values(['horse_key','date','rid'])
g=c.groupby('horse_key')
c['prev_trainer']=g.trainer.shift(); c['prev_owner']=g.owner.shift(); c['prev_date']=g.date.shift()
c['trainer_changed']=(c.prev_trainer.notna()&(c.trainer!=c.prev_trainer)).astype(int)
c['owner_changed']=(c.prev_owner.notna()&(c.owner!=c.prev_owner)).astype(int)
c=c.sort_values(['date','rid','umaban'])
save(c,'c_trainer_owner_change_2019_2026_v2.csv')
# 払戻（三連単）と水分（発走前に分かる直前レースの公式水分・前の開催日の最終レース）
rm=r[['rid','date','レース番号','発走時刻','レース名','条件','頭数','天候','馬場']].copy()
rm['race_no']=rm['レース番号'].astype(int); rm['moist']=pd.to_numeric(rm['馬場'],errors='coerce'); rm=rm.sort_values(['date','race_no'])
rm['prev_race_moist']=rm.moist.shift()  # 直前レース（同じ日の前のレースを含む）
last=rm.groupby('date').moist.last(); dates=list(last.index); prevd={d:(dates[i-1] if i else None) for i,d in enumerate(dates)}
rm['prev_meeting_date']=rm.date.map(prevd); rm['prev_meeting_last_moist']=rm.prev_meeting_date.map(last)
first=rm[rm.race_no==1].set_index('date').moist; rm['race1_moist_same_day']=rm.date.map(first)
t=pb[['rid','３連単組番馬番1','３連単組番馬番2','３連単組番馬番3','３連単払戻金（円）']].rename(columns={'３連単組番馬番1':'tri1','３連単組番馬番2':'tri2','３連単組番馬番3':'tri3','３連単払戻金（円）':'tri_pay'})
rm=rm.merge(t,on='rid',how='left').rename(columns={'馬場':'post_track_moisture_official_raw','天候':'post_weather'})
save(rm.drop(columns=['レース番号']),'races_moisture_payout_2019_2026_recovery.csv')
json.dump(man,open(f'{OUT}/_sources_manifest_recovery.json','w'),ensure_ascii=False,indent=1)
# 照合
base=b[(b.date>='2023-01-02')&(b.date<='2026-12-21')]
print('CHECK a rows',len(a),'(record 63,779)')
print('CHECK b base-period rows',len(base),'missing pre_career',int(base.pre_career_starts.isna().sum()),'(record 65,063, 0 missing)')
cb=c[(c.date>='2023-01-02')&(c.date<='2026-12-21')]
print('CHECK c base trainer_changed',int(cb.trainer_changed.sum()),'owner_changed',int(cb.owner_changed.sum()),'(record 252 / 250)')
print('CHECK base races',base.rid.nunique(),'(record 6,979)')
# pre_career が発走前であることの確認
s=x.sort_values(['horse_key','date','rid']).copy(); g=s.groupby('horse_key')
nxt={k:g[f'pre_career_{k}'].shift(-1) for k in ['1st','2nd','3rd','other']}
fin=pd.to_numeric(s.post_finish,errors='coerce')
ok=0;tot=0
for i,(f1,f2,f3,fo) in enumerate(zip(nxt['1st'],nxt['2nd'],nxt['3rd'],nxt['other'])): pass
d1=nxt['1st']-s.pre_career_1st; d2=nxt['2nd']-s.pre_career_2nd; d3=nxt['3rd']-s.pre_career_3rd; do=nxt['other']-s.pre_career_other
m=d1.notna()
exp1=(fin==1).astype(int); exp2=(fin==2).astype(int); exp3=(fin==3).astype(int); expo=((fin>3)|fin.isna()).astype(int)
good=(d1==exp1)&(d2==exp2)&(d3==exp3)&(do==expo)
print('CHECK pre_career next-run increments consistent',int(good[m].sum()),'/',int(m.sum()))
hz=a.horse_key.str.split('|').str[0]; dup=a.groupby(hz).horse_key.nunique(); print('CHECK same-name different horses in a',int((dup>1).sum()))
