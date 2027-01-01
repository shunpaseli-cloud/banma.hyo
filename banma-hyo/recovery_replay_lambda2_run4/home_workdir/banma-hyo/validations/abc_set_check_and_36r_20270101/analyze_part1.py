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
N=len(r); STAKE=600
LAYERS=['≤3歳','≥4歳平場','重賞']
VARS=['A','B','C','A+B','A+B+C']
# 2歳戦/3歳戦
D=pd.read_pickle(f'{V}/continuous_moisture_feature_20261228/_modeled_rows_features.pkl')
amin=D.groupby('rid').age.min()
ST=pd.read_pickle(f'{V}/horse_moisture_band_20261228/_starts.pkl')
print('starts cols', ST.columns.tolist())
r['age_min']=r.rid.map(amin)
if 'age' in ST.columns:
    am2=ST.groupby('rid').age.min()
    r['age_min']=r.age_min.fillna(r.rid.map(am2))
def sub(row):
    if row.layer!='≤3歳': return ''
    if pd.isna(row.age_min): return '不明'
    return '2歳戦' if row.age_min<=2 else '3歳戦'
r['age_sub']=r.apply(sub,axis=1)
print(r[r.layer=='≤3歳'].age_sub.value_counts())

def metrics(df, tag, nm):
    n=len(df); h=df[f'hit|{tag}|{nm}'].sum() if nm!='基準' else df['hit|基準'].sum()
    p=df[f'pay|{tag}|{nm}'].sum() if nm!='基準' else df['pay|基準'].sum()
    z=df[f'zero|{tag}|{nm}'].sum() if nm!='基準' else df['zero|基準'].sum()
    return n,int(h),p,int(z)
rows=[]
for tag in ['公式','発走前']:
  for scope,mask in [('全期間',np.ones(N,bool)),('前向き期間2024H1-2026H2',~r.half.isin(['2023前半','2023後半','2023H1','2023H2']))]:
    for L in ['全体']+LAYERS:
        m=mask & ((r.layer==L) if L!='全体' else True)
        df=r[m]
        n,bh,bp,bz=metrics(df,tag,'基準')
        for nm in VARS:
            _,h,p,z=metrics(df,tag,nm)
            bx=f'box|{tag}|{nm}'
            ch=int((df[bx]!=df['box|基準']).sum())
            rows.append(dict(gate=tag,scope=scope,layer=L,variant=nm,races=n,box_changed=ch,hits=h,hit_rate=round(h/n*100,2) if n else np.nan,roi=round(p/(STAKE*n)*100,2) if n else np.nan,zero=z,
                base_hits=bh,base_roi=round(bp/(STAKE*n)*100,2) if n else np.nan,base_zero=bz,d_hits=h-bh,d_pay=p-bp,d_roi=round((p-bp)/(STAKE*n)*100,2) if n else np.nan,d_zero=z-bz))
L1=pd.DataFrame(rows); L1.to_csv(opath('part1_layer_breakdown.csv'),index=False,encoding='utf-8-sig')
print(r.half.unique())
print(L1[L1.scope=='全期間'].to_string())
print(L1[(L1.scope!='全期間')].to_string())
