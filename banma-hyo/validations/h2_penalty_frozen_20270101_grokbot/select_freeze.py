#!/usr/bin/env python3
"""手順1〜2: 定義確認・基準再現、2023年のみで lam と強さを選んで frozen_rule.json に固定。前向き期間の成績は計算しない。"""
import json, time, datetime, os
import numpy as np, pandas as pd
from common import *
T0=time.time()
races,R,F,FR,base,ZB=load()
race_half=np.array([str(R.loc[rc['rid'],'half']) for rc in races])
race_date=np.array([rc['date'] for rc in races])
# ---- baseline reproduction ----
bh,bp,bz,bz2,bbox=evaluate(races,base)
fw=race_date>='2024-01-01'
rep=[]
for lab,m in [('全期間',np.ones(len(races),bool)),('2023年',np.isin(race_half,TRAIN_HALVES)),('前向き',fw)]:
    rep.append(dict(period=lab,races=int(m.sum()),hits=int(bh[m].sum()),roi=round(bp[m].sum()/(m.sum()*600)*100,2),zero_file_def=int(bz[m].sum()),zero_recount_finish=int(bz2[m].sum())))
pd.DataFrame(rep).to_csv(OUT+'baseline_reproduction.csv',index=False); print(rep)
assert bh.sum()==456 and bz.sum()==691 and bh[fw].sum()==362 and fw.sum()==5191
# ---- selection on 2023 only ----
X,names=design(FR)
trm=np.isin(FR.half.to_numpy(),TRAIN_HALVES)
assert FR.date[trm].max()<='2023-12-31'
sel_idx=np.where(np.isin(race_half,TRAIN_HALVES))[0]
sub=[races[k] for k in sel_idx]
grid=[]; best=None; cache={}
for lam in [1.0,10.0,100.0]:
    models=fit_models(FR,X,lam,trm)
    d=raw_delta(FR,X,models); sd=float(np.std(d[trm]))+1e-12
    cache[lam]=(models,sd)
    for s in [0.0,0.1,0.25,0.5,1.0]:
        if s==0 and lam!=1.0: continue
        dd=np.minimum(d/sd*s,0.0)
        sc=assemble(ZB,FR,dd)
        h,p,z,z2,_=evaluate(sub,[sc[k] for k in sel_idx])
        rec=(int(h.sum()),float(p.sum()),-int(z.sum()),-s,-lam)
        grid.append(dict(lam=lam,strength=s,races_2023=len(sub),hits=int(h.sum()),pay=float(p.sum()),roi=round(p.sum()/(len(sub)*600)*100,2),zero=int(z.sum()),penalized_rows_2023=int((dd[trm]<0).sum())))
        if best is None or rec>best[0]: best=(rec,lam,s)
G=pd.DataFrame(grid); G.to_csv(OUT+'selection_grid_2023.csv',index=False); print(G.to_string())
_,lam,s=best
models,sd=cache[lam]
rule=dict(
 name='H2 減点のみ（2019〜2021年走歴補正のマイナス側だけ）固定ルール',
 frozen_at=datetime.datetime.now().strftime('%Y-%m-%d %H:%M:%S JST'),
 criterion='2023年（2023前半+2023後半）のレースで「減点のみ」を当てた結果を、的中数→払戻合計→0頭絡みの少なさ→小さい強さ→小さいlam の順で最良とする。探索 lam∈{1,10,100}、強さ∈{0,0.1,0.25,0.5,1.0}。係数も2023年で1回だけ学習して固定。',
 preregistration_sha256=sha(OUT+'preregistration.md'),
 lam=lam, strength=s, delta_sd_2023=sd,
 features=names, feature_transform='各特徴をレース内でz化（pandas std, ddof=1）、欠損は0＋欠損フラグ（*_miss、全データで欠損がある特徴だけ）。zb=本番スコアのレース内z（numpy std, ddof=0）。',
 formula='delta = pred([zb,X]) - pred([zb,0])、adj = zb + min(delta/delta_sd_2023*strength, 0)',
 models={L:dict(n_train=v['n_train'],merged_with_4up=v['merged_with_4up'],x_mean=v['model'][0].tolist(),x_sd=v['model'][1].tolist(),coef=v['model'][2].tolist(),cols=['zb']+names) for L,v in models.items()},
 train_period='2023-01-02〜2023-12-31', train_rows=int(trm.sum()),
 inputs={k:dict(path=p,sha256=sha(p)) for k,p in INPUTS.items()},
 box_rule='BC.box_idx（本番と同じ。≥4歳平場はPL、メムロボ特例）',
)
assert not os.path.exists(OUT+'frozen_rule.json')
json.dump(rule,open(OUT+'frozen_rule.json','w'),ensure_ascii=False,indent=1)
print('FROZEN lam',lam,'strength',s,'sd',sd, f'{time.time()-T0:.0f}s')
