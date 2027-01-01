#!/usr/bin/env python3
"""3点セット A/B/C の保存BOXから、公式当日水分ゲート版と発走前水分ゲート版を作る（読み取りのみ）。"""
import os, ast, pickle
import numpy as np, pandas as pd
V='/home/workdir/banma-hyo/validations'
OUT=f'{V}/abc_set_check_and_36r_20270101'
def opath(n):
    p=os.path.join(OUT,n)
    if os.path.exists(p):
        i=2
        while os.path.exists(os.path.join(OUT,f'run{i}_{n}')): i+=1
        p=os.path.join(OUT,f'run{i}_{n}')
    return p
def norm_box(b):
    return tuple(sorted(int(x) for x in str(b).strip().replace(',','-').split('-') if x!=''))

base=pd.read_csv(f'{V}/adjusted_time_salvage_20261228/baseline_race_outcomes.csv',encoding='utf-8-sig')
rl=pd.read_csv(f'{V}/one_hit_vs_zero_hit_20261228/race_level_h_prev_all3.csv',encoding='utf-8-sig')
assert (base.rid.values==rl.rid.values).all()
fb=pd.read_csv(f'{V}/fourth_horse_addon_20270101/race_base_outcomes.csv',encoding='utf-8-sig')
assert (fb.rid.values==base.rid.values).all()
base['half']=fb.half.values; base['band_prerace']=fb.band_prerace.values; base['prerace_moist']=fb.prerace_moist.values; base['prerace_src']=fb.prerace_src.values
PAYS=[ast.literal_eval(s) for s in rl.pays]
TOP3=[set(int(x) for x in str(s).split('-')) for s in rl.placed]
DEAD=[len(p)>=2 for p in PAYS]
N=len(base)
def eval_box(bx,i):
    bs=set(bx); hit,pay=0,0.0
    for combo,amt in PAYS[i]:
        if set(combo)==bs: hit=1; pay+=amt
    k=len(bs&TOP3[i]); zero=int(k==0) if not (DEAD[i] and hit==0) else 0
    return hit,pay,zero
BB=[norm_box(x) for x in base.box]
A=pd.read_csv(f'{V}/continuous_moisture_feature_20261228/race_boxes_by_candidate.csv',encoding='utf-8-sig')
C=pd.read_csv(f'{V}/moisture_planC_deep_dive_20261228/race_boxes_by_candidate.csv',encoding='utf-8-sig')
assert (A.rid.values==base.rid.values).all() and (C.rid.values==base.rid.values).all()
AB=[norm_box(x) for x in A['box__B1_band4_features']]
CB=[norm_box(x) for x in C['box__ramp_off_m01.8_m12.2']]
CEst=[norm_box(x) for x in C['box__ramp_est_m01.8_m12.2']] if 'box__ramp_est_m01.8_m12.2' in C else None
hc=pickle.load(open(f'{V}/h2h_feature_trial_20261228/_eval_cache.pkl','rb'))
k=('combo_rank_margin', (('≤3歳', 0.2), ('≥4歳平場', 0.1), ('重賞', 0.0)), None)
d=hc[k]
if (d.rid.values!=base.rid.values).any(): d=d.set_index('rid').loc[base.rid].reset_index()
BBB=[norm_box(x) for x in d.box]

off=base.band.values; pre=base.band_prerace.values
def compose(gate_band, cbox):
    dry = gate_band=='乾<1.8'; rain = gate_band=='雨1.8-2.9'
    A_=list(AB)
    B_=[BBB[i] if dry[i] else BB[i] for i in range(N)]
    C_=[cbox[i] if rain[i] else BB[i] for i in range(N)]
    ABv=[BBB[i] if dry[i] else AB[i] for i in range(N)]
    ABCv=[cbox[i] if rain[i] else ABv[i] for i in range(N)]
    return {'A':A_,'B':B_,'C':C_,'A+B':ABv,'A+B+C':ABCv}
offv=compose(off, CB)
# 発走前: 不明は基準のまま（B/Cを当てない）
prev=compose(pre, CB)
prev_est=compose(pre, CEst) if CEst else None

def outcomes(boxes):
    r=[eval_box(b,i) for i,b in enumerate(boxes)]
    return np.array([x[0] for x in r]), np.array([x[1] for x in r]), np.array([x[2] for x in r])
BH,BP,BZ=outcomes(BB)
assert (BH==base.hit.values).all() and np.allclose(BP,base.pay.values)

race=base[['rid','date','half','layer','band','moisture','band_prerace','prerace_moist','prerace_src']].copy()
race['box|基準']=['-'.join(map(str,b)) for b in BB]
race['hit|基準']=BH; race['pay|基準']=BP; race['zero|基準']=BZ
for tag,cfgs in [('公式',offv),('発走前',prev)]+([('発走前est',prev_est)] if prev_est else []):
    for nm,bx in cfgs.items():
        h,p,z=outcomes(bx)
        race[f'box|{tag}|{nm}']=['-'.join(map(str,b)) for b in bx]
        race[f'hit|{tag}|{nm}']=h; race[f'pay|{tag}|{nm}']=p; race[f'zero|{tag}|{nm}']=z
        print(tag,nm,int(h.sum()),round(p.sum()/(600*N)*100,2),int(z.sum()))
race['top3']=['-'.join(map(str,sorted(s))) for s in TOP3]
race['pays']=[str(p) for p in PAYS]
p=opath('race_level_boxes_outcomes.csv'); race.to_csv(p,index=False,encoding='utf-8-sig'); print(p)
print(pd.crosstab(base.band, base.band_prerace))
