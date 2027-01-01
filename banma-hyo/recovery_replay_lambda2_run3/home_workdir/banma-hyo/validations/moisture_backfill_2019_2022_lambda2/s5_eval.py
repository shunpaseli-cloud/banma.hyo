#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""段階5の評価: s5_cache/*.npz の ≤3歳の raw から、本番と同じ後処理（連勝減点・低騎手減点・メムロ強制・上位3頭）でBOXを作り、
既存 H_prev_all3 と比べる（2023年1月2日〜2026年12月21日、既存の層が ≤3歳 のレース。v4b の74.6%と同じ母数）。"""
import os, glob, numpy as np, pandas as pd
OUT=os.path.dirname(os.path.abspath(__file__)); V='/workspace/banma-hyo/recovery_replay_lambda2_run3/home_workdir/banma-hyo/validations'
F=pd.read_pickle(f'{OUT}/B_feat_v5mb.pkl'); RR=pd.read_pickle(f'{OUT}/B_race_v3mb.pkl').set_index('rid')
C5=pd.read_pickle(f'{OUT}/C_horse_scores_v5mb.pkl')
assert (C5.rid.values==F.rid.values).all()
BRC=pd.read_csv(f'{V}/one_hit_vs_zero_hit_20261228/_baseline_race.csv').set_index('rid')
BH=pd.read_csv(f'{V}/one_hit_vs_zero_hit_20261228/_baseline_horse_scores.csv'); BHs={(r,int(u)):s for r,u,s in zip(BH.rid,BH.umaban,BH.score)}
WR=pd.read_csv(f'{V}/feature29_importance_20261227/_wf_rows.csv'); WR=WR[WR.used.fillna('')!='']
ekind=WR.groupby('rid').used.agg(lambda s:s.value_counts().index[0])
erow={(r,int(u)):k for r,u,k in zip(WR.rid,WR.u,WR.used)}
L3=[r for r in BRC.index if BRC.layer[r]=='≤3歳']
grp={r:g for r,g in F.reset_index(drop=True).groupby('rid')}
hs=np.minimum(F.horse_win_streak.fillna(0).values,3.0); mem=C5.mem.values.astype(bool); lowj=C5.lowj.values.astype(bool)
def evaluate(raw,used,name):
    s0=np.maximum(raw,0.001)-np.where(mem,0.0,0.05*hs)
    rows=[]
    for rid in L3:
        g=grp.get(rid)
        if g is None: rows.append(dict(rid=rid,same=0,corr=np.nan)); continue
        ix=g.index.values; s=s0[ix]
        if not np.isfinite(s).all(): rows.append(dict(rid=rid,same=0,corr=np.nan)); continue
        s=s-np.where(lowj[ix]&~mem[ix],0.05*float(np.std(s)),0.0); u=g.umaban.values.astype(int); m=mem[ix]
        order=sorted(range(len(u)),key=lambda k:(-s[k],u[k]))
        if m.any(): mi=int(np.where(m)[0][0]); order=[mi]+[k for k in order if k!=mi]
        box='-'.join(map(str,sorted(int(u[k]) for k in order[:3])))
        e=np.array([BHs.get((rid,int(x)),np.nan) for x in u])
        cr=pd.Series(s).rank().corr(pd.Series(e).rank()) if np.isfinite(e).all() and np.std(e)>0 else np.nan
        rows.append(dict(rid=rid,same=int(box==BRC.box[rid]),corr=cr))
    X=pd.DataFrame(rows); X['year']=X.rid.str[:4]; X['ekind']=X.rid.map(ekind).fillna('なし(保存スナップショット等)')
    mk=[(erow.get((r,int(u))),k) for r,u,k in zip(F.rid.values,F.umaban.values,used) if (r,int(u)) in erow]
    ua=np.mean([a==b for a,b in mk]) if mk else np.nan
    out=dict(variant=name,races=len(X),box_same=int(X.same.sum()),box_same_rate=round(X.same.mean()*100,1),mean_rank_corr=round(X['corr'].mean(),3),submodel_row_agree=round(ua*100,1))
    yr=[dict(variant=name,year=y,races=len(g),rate=round(g.same.mean()*100,1)) for y,g in X.groupby('year')]
    kd=[dict(variant=name,existing_submodel=k,races=len(g),rate=round(g.same.mean()*100,1)) for k,g in X.groupby('ekind')]
    return out,yr,kd,X
if __name__=='__main__':
    A=[];Y=[];K=[]
    base=np.load(f'{OUT}/C_y_raw_v5mb.npz',allow_pickle=True)
    for name,(raw,used) in [('参照: C_y_raw_v5mb（v4b の実物）',(base['raw'],base['used']))]+[(os.path.basename(p)[:-4],(np.load(p)['raw'],np.load(p)['used'])) for p in sorted(glob.glob(f'{OUT}/s5_cache/*.npz'))]:
        a,y,k,_=evaluate(raw,used,name); A.append(a); Y+=y; K+=k; print(a,flush=True)
    pd.DataFrame(A).to_csv(f'{OUT}/s5_variants.csv',index=False,encoding='utf-8-sig')
    YY=pd.DataFrame(Y).pivot(index='variant',columns='year',values='rate'); YY.to_csv(f'{OUT}/s5_variants_by_year.csv',encoding='utf-8-sig')
    KK=pd.DataFrame(K).pivot(index='variant',columns='existing_submodel',values='rate'); KK.to_csv(f'{OUT}/s5_variants_by_kind.csv',encoding='utf-8-sig')
    pd.set_option('display.width',250); print(YY.to_string()); print(KK.to_string())
    print(pd.DataFrame(K).groupby('existing_submodel').races.first().to_dict())
