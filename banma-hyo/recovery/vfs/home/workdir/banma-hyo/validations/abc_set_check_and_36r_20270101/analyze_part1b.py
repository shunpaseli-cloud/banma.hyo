#!/usr/bin/env python3
import os, numpy as np, pandas as pd
V='/home/workdir/banma-hyo/validations'; OUT=f'{V}/abc_set_check_and_36r_20270101'
def opath(n):
    p=os.path.join(OUT,n)
    if os.path.exists(p):
        i=2
        while os.path.exists(os.path.join(OUT,f'run{i}_{n}')): i+=1
        p=os.path.join(OUT,f'run{i}_{n}')
    return p
r=pd.read_csv(f'{OUT}/race_level_boxes_outcomes.csv',encoding='utf-8-sig')
D=pd.read_pickle(f'{V}/continuous_moisture_feature_20261228/_modeled_rows_features.pkl')
ST=pd.read_pickle(f'{V}/horse_moisture_band_20261228/_starts.pkl')
amin=ST.groupby('rid').age.min()
r['age_min']=r.rid.map(amin)
r['age_sub']=np.where(r.layer!='≤3歳','',np.where(r.age_min.isna(),'不明',np.where(r.age_min<=2,'2歳戦','3歳戦')))
print(pd.crosstab(r.layer,r.age_sub))
VARS=['A','B','C','A+B','A+B+C']; S=600
def col(tag,nm,k):
    return r[f'{k}|基準'] if nm=='基準' else r[f'{k}|{tag}|{nm}']
# ---- 半期別 ≤3歳
rows=[]
for tag in ['公式','発走前']:
  for h in r.half.unique():
    for L,m0 in [('≤3歳',r.layer=='≤3歳'),('≥4歳平場',r.layer=='≥4歳平場'),('全体',pd.Series(True,index=r.index))]:
      m=(r.half==h)&m0; df=r[m]; n=len(df)
      bh=df['hit|基準'].sum(); bp=df['pay|基準'].sum()
      for nm in VARS:
        hh=col(tag,nm,'hit')[m].sum(); pp=col(tag,nm,'pay')[m].sum(); zz=col(tag,nm,'zero')[m].sum()
        rows.append(dict(gate=tag,half=h,layer=L,variant=nm,races=n,hits=int(hh),roi=round(pp/(S*n)*100,2),zero=int(zz),base_hits=int(bh),base_roi=round(bp/(S*n)*100,2),base_zero=int(df['zero|基準'].sum()),d_hits=int(hh-bh),d_pay=pp-bp,d_roi=round((pp-bp)/(S*n)*100,2)))
H=pd.DataFrame(rows); H.to_csv(opath('part1_half_breakdown.csv'),index=False,encoding='utf-8-sig')
for tag in ['公式','発走前']:
  for L in ['≤3歳','≥4歳平場']:
    t=H[(H.gate==tag)&(H.layer==L)]
    print('==',tag,L)
    print(t.pivot(index='half',columns='variant',values='d_hits').to_string())
    print(t.pivot(index='half',columns='variant',values='d_roi').to_string())
# ---- ブートストラップ（開催日単位）
rng=np.random.default_rng(20270101)
days=r.date.values
rows=[]
for tag in ['公式','発走前']:
  for scope,sm in [('全期間',np.ones(len(r),bool)),('前向き期間',~r.half.isin(['2023前半','2023後半']))]:
    for L in ['≤3歳','≥4歳平場','全体']:
      m=sm & ((r.layer==L).values if L!='全体' else True)
      ud=np.unique(days[m]); idx_by_day={d:np.where(m&(days==d))[0] for d in ud}
      for nm in VARS:
        dh=(col(tag,nm,'hit')-r['hit|基準']).values; dp=(col(tag,nm,'pay')-r['pay|基準']).values
        n=m.sum()
        bs_h=[];bs_r=[]
        for b in range(4000):
            pick=rng.choice(ud,len(ud),replace=True)
            ii=np.concatenate([idx_by_day[d] for d in pick])
            bs_h.append(dh[ii].sum()); bs_r.append(dp[ii].sum()/(S*len(ii))*100)
        rows.append(dict(gate=tag,scope=scope,layer=L,variant=nm,races=int(n),days=len(ud),d_hits=int(dh[m].sum()),d_hits_lo=float(np.percentile(bs_h,2.5)),d_hits_hi=float(np.percentile(bs_h,97.5)),
            d_roi=round(dp[m].sum()/(S*n)*100,2),d_roi_lo=round(float(np.percentile(bs_r,2.5)),2),d_roi_hi=round(float(np.percentile(bs_r,97.5)),2),
            p_hits_le0=float(np.mean(np.array(bs_h)<=0)),p_roi_le0=float(np.mean(np.array(bs_r)<=0))))
B=pd.DataFrame(rows); B.to_csv(opath('part1_bootstrap_by_meeting_day.csv'),index=False,encoding='utf-8-sig')
print(B.round(3).to_string())
# ---- 大口上位3レース除外（≤3歳、払戻増分の上位3レース）
rows=[]
for tag in ['公式','発走前']:
  for scope,sm in [('全期間',np.ones(len(r),bool)),('前向き期間',~r.half.isin(['2023前半','2023後半']))]:
    m=sm&(r.layer=='≤3歳').values
    for nm in VARS:
      dp=(col(tag,nm,'pay')-r['pay|基準']).values; dh=(col(tag,nm,'hit')-r['hit|基準']).values
      ii=np.where(m)[0]; top=ii[np.argsort(-dp[ii])[:3]]; top=top[dp[top]>0]
      keep=np.setdiff1d(ii,top); n=len(ii)
      pos=dp[ii][dp[ii]>0].sum()
      rows.append(dict(gate=tag,scope=scope,variant=nm,races=n,d_hits=int(dh[ii].sum()),d_pay=dp[ii].sum(),d_roi=round(dp[ii].sum()/(S*n)*100,2),
        top3_rids=' '.join(r.rid.values[top]),top3_dpay=dp[top].sum(),top3_share_of_positive=round(dp[top].sum()/pos,3) if pos>0 else np.nan,
        d_hits_ex3=int(dh[keep].sum()),d_pay_ex3=dp[keep].sum(),d_roi_ex3=round(dp[keep].sum()/(S*len(keep))*100,2)))
T=pd.DataFrame(rows); T.to_csv(opath('part1_top3_exclusion_age3.csv'),index=False,encoding='utf-8-sig')
print(T.to_string())
# ---- 2歳戦/3歳戦
rows=[]
for tag in ['公式','発走前']:
  for scope,sm in [('全期間',np.ones(len(r),bool)),('前向き期間',~r.half.isin(['2023前半','2023後半']))]:
    for a in ['2歳戦','3歳戦']:
      m=sm&(r.age_sub==a).values; df=r[m]; n=len(df)
      bh=df['hit|基準'].sum(); bp=df['pay|基準'].sum()
      for nm in VARS:
        hh=col(tag,nm,'hit')[m].sum(); pp=col(tag,nm,'pay')[m].sum()
        # 上位3除外
        dpv=(col(tag,nm,'pay')-r['pay|基準']).values; ii=np.where(m)[0]; top=ii[np.argsort(-dpv[ii])[:3]]; top=top[dpv[top]>0]; keep=np.setdiff1d(ii,top)
        rows.append(dict(gate=tag,scope=scope,age=a,variant=nm,races=n,box_changed=int((df[f'box|{tag}|{nm}']!=df['box|基準']).sum()),hits=int(hh),roi=round(pp/(S*n)*100,2),base_hits=int(bh),base_roi=round(bp/(S*n)*100,2),d_hits=int(hh-bh),d_pay=pp-bp,d_roi=round((pp-bp)/(S*n)*100,2),d_roi_ex_top3=round(dpv[keep].sum()/(S*len(keep))*100,2),zero=int(col(tag,nm,'zero')[m].sum()),base_zero=int(df['zero|基準'].sum())))
A2=pd.DataFrame(rows); A2.to_csv(opath('part1_age2_age3_breakdown.csv'),index=False,encoding='utf-8-sig')
print(A2.to_string())
# ---- 水分帯別（発走前水分 主、公式 参考）≤3歳
rows=[]
for tag in ['公式','発走前']:
  for bcol in ['band_prerace','band']:
    for b in sorted(r[bcol].unique()):
      m=(r.layer=='≤3歳').values&(r[bcol]==b).values; df=r[m]; n=len(df)
      if n==0: continue
      bh=df['hit|基準'].sum(); bp=df['pay|基準'].sum()
      for nm in VARS:
        hh=col(tag,nm,'hit')[m].sum(); pp=col(tag,nm,'pay')[m].sum()
        rows.append(dict(gate=tag,band_axis='発走前水分' if bcol=='band_prerace' else '公式当日水分',band=b,variant=nm,races=n,box_changed=int((df[f'box|{tag}|{nm}']!=df['box|基準']).sum()),hits=int(hh),roi=round(pp/(S*n)*100,2),base_hits=int(bh),base_roi=round(bp/(S*n)*100,2),d_hits=int(hh-bh),d_pay=pp-bp,d_roi=round((pp-bp)/(S*n)*100,2),zero=int(col(tag,nm,'zero')[m].sum()),base_zero=int(df['zero|基準'].sum())))
MB=pd.DataFrame(rows); MB.to_csv(opath('part1_moisture_band_age3.csv'),index=False,encoding='utf-8-sig')
print(MB.to_string())
# ---- BOX変更レース一覧
for tag in ['公式','発走前']:
  out=r[['rid','date','half','layer','age_sub','band','moisture','band_prerace','prerace_moist','prerace_src','top3','box|基準','hit|基準','pay|基準','zero|基準']].copy()
  anyc=np.zeros(len(r),bool)
  for nm in VARS:
    out[f'box|{nm}']=r[f'box|{tag}|{nm}']; out[f'changed|{nm}']=(r[f'box|{tag}|{nm}']!=r['box|基準']).astype(int)
    out[f'hit|{nm}']=r[f'hit|{tag}|{nm}']; out[f'pay|{nm}']=r[f'pay|{tag}|{nm}']; out[f'zero|{nm}']=r[f'zero|{tag}|{nm}']
    anyc|=out[f'changed|{nm}'].values.astype(bool)
  out=out[anyc]
  p=opath(f'part1_changed_box_races_{tag}ゲート.csv'); out.to_csv(p,index=False,encoding='utf-8-sig'); print(p,len(out))
