#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""ydecay 評価（preregistered_ydecay.json）。evaluate_v2.py の写し。evaluate は s9_eval.py のものに BOX 出力だけ足した版。
出力: ydecay_results.csv, ydecay_race_level.csv, ydecay_selection.json, ydecay_box_agreement.csv（新規名）"""
import os, json, numpy as np, pandas as pd
N=os.path.dirname(os.path.abspath(__file__)); OLD='/workspace/banma-hyo/recovery_replay_lambda2_run2/home_workdir/banma-hyo/validations/moisture_backfill_2019_2022_lambda2'; V='/workspace/banma-hyo/recovery_replay_lambda2_run2/home_workdir/banma-hyo/validations'
src=open(f'{OLD}/s9_eval.py',encoding='utf-8').read().split('VAR={')[0]
_k="zero=int((not hp) and (not dh) and len(bb&t3)==0))"
assert src.count(_k)==1
src=src.replace(_k,"zero=int((not hp) and (not dh) and len(bb&t3)==0),box='-'.join(map(str,sorted(bb))))")
G={'__file__':f'{OLD}/s9_eval.py','__name__':'ydE'}; exec(compile(src,'s9_defs','exec'),G)
evaluate=G['evaluate']; C=G['C']; yl=G['yl']; RR=G['RR']; rebuild=G['rebuild']; band=G['band']
F=pd.read_pickle(f'{OLD}/B_feat_v5mb.pkl'); hs=np.minimum(F.horse_win_streak.fillna(0).values,3.0); d=C.date.astype(str).values
def Y(nm): return rebuild(np.load(f'{N}/cache/{nm}.npz',allow_pickle=True)['raw'],hs)
def Oo(nm): return np.load(f'{N}/cache/{nm}.npz')['so']
base=C.score.values.astype(float)
m=(d>='2021-01-01')
for nm in ['ydecay_Y_d092','ydecay_Y_d090','ydecay_Y_d088']: print('確認',nm,'vs v4e ≤3歳 最大差',np.nanmax(np.abs(Y(nm)[m&yl]-base[m&yl])))
print('確認 ydecay_Y_d092 vs Y_base 最大差',np.nanmax(np.abs(Y('ydecay_Y_d092')[m&yl]-Y('Y_base')[m&yl])))
M={'v4e相当':('Y_base','O_base'),'D092（確認用 0.92^n）':('ydecay_Y_d092','O_base'),'D090（0.90^n）':('ydecay_Y_d090','O_base'),'D088（0.88^n）':('ydecay_Y_d088','O_base')}
CAND=['D090（0.90^n）','D088（0.88^n）']
RL=[]
for vn,(yn,on) in M.items():
    X=evaluate(np.where(yl,Y(yn),Oo(on)),'2021-01-01','2026-12-21',vn); miss=int(X.miss.sum()); X=X[X.miss==0]; X['version']=vn; X['missing']=miss; RL.append(X)
BR=pd.read_csv(f'{V}/one_hit_vs_zero_hit_20261228/_baseline_race.csv')
BR=BR[(BR.date>='2023-01-02')&(BR.date<='2026-12-21')].copy()
BR['band']=[band(RR.pre_moist[r]) if r in RR.index else 'unk' for r in BR.rid]; BR['version']='H_prev_all3'; BR['missing']=0
RL.append(BR[['rid','date','layer','band','hit','pay','zero','version','missing','box']])
HB=BR[BR.layer=='≤3歳'].set_index('rid').box
AG=[]
for X in RL[:-1]:
    x=X[(X.layer=='≤3歳')&(X.date>='2023-01-02')&(X.date<='2026-12-21')&X.rid.isin(HB.index)].copy()
    x['agree']=(x.box.values==HB.reindex(x.rid).values); x['year']=x.date.astype(str).str[:4]
    row=dict(version=x.version.iloc[0],races=len(x),agree_pct=round(x.agree.mean()*100,1))
    for yy,g in x.groupby('year'): row[yy]=round(g.agree.mean()*100,1)
    AG.append(row)
AG=pd.DataFrame(AG); AG.to_csv(f'{N}/ydecay_box_agreement.csv',index=False,encoding='utf-8-sig'); print(AG.to_string())
# D092 と v4e の買い目一致
a=RL[0].set_index('rid').box; b=RL[1].set_index('rid').box; print('D092 vs v4e 買い目一致',int((a==b.reindex(a.index)).sum()),'/',len(a))
RL=pd.concat(RL); RL['year']=RL.date.astype(str).str[:4]; RL.to_csv(f'{N}/ydecay_race_level.csv',index=False,encoding='utf-8-sig')
def agg(x):
    n=len(x)
    if n==0: return dict(races=0)
    pp=np.sort(x.pay.values)[::-1]
    return dict(races=n,hits=int(x.hit.sum()),hit_rate=round(x.hit.mean()*100,2),roi=round(x.pay.sum()/(n*600)*100,2),roi_ex_top3=round((x.pay.sum()-pp[:3].sum())/((n-3)*600)*100,2) if n>3 else None,zero=int(x.zero.sum()))
PER={'2021-2023（選択）':('2021','2023'),'2024-2026（確認）':('2024','2026'),**{y:(y,y) for y in ['2021','2022','2023','2024','2025','2026']}}
res=[]
for vn,g0 in RL.groupby('version',sort=False):
    for pn,(a,b) in PER.items():
        g=g0[(g0.year>=a)&(g0.year<=b)]
        if len(g)==0: continue
        res.append(dict(version=vn,period=pn,slice='全体',missing=int(g0.missing.iloc[0]),**agg(g)))
        for L in ['≤3歳','≥4歳平場','重賞']: res.append(dict(version=vn,period=pn,slice=L,**agg(g[g.layer==L])))
        for bd in ['乾<1.8','雨1.8-2.9','重≥3.0']: res.append(dict(version=vn,period=pn,slice='水分帯 '+bd,**agg(g[g.band==bd])))
R=pd.DataFrame(res); R.to_csv(f'{N}/ydecay_results.csv',index=False,encoding='utf-8-sig')
# 事前登録の選択と本命判定
T=R[R.slice=='全体'].set_index(['version','period'])
b=T.loc[('v4e相当','2021-2023（選択）')]
cand=[]
for vn in CAND:
    x=T.loc[(vn,'2021-2023（選択）')]
    if x.hits>=b.hits and x.roi>=b.roi: cand.append((x.roi,vn))
chosen=max(cand)[1] if cand else None
def conf(vn):
    out={}
    for y in ['2024','2025','2026']:
        x=T.loc[(vn,y)]; e=T.loc[('v4e相当',y)]; h=T.loc[('H_prev_all3',y)]
        out[y]=dict(hits=int(x.hits),roi=float(x.roi),v4e=[int(e.hits),float(e.roi)],H=[int(h.hits),float(h.roi)],ok=bool(x.hits>=e.hits and x.roi>=e.roi and x.hits>=h.hits and x.roi>=h.roi))
    return out
summary={}
for vn in M:
    if vn=='v4e相当': continue
    x=T.loc[(vn,'2021-2023（選択）')]; c=conf(vn); nok=sum(v['ok'] for v in c.values())
    sel_ok=bool(x.hits>=b.hits and x.roi>=b.roi); roi_only=bool(x.roi>=b.roi and x.hits<b.hits)
    summary[vn]=dict(sel_hits=int(x.hits),sel_roi=float(x.roi),sel_ok=sel_ok,roi_only_in_selection=roi_only,confirm=c,confirm_years_ok=nok,
                     verdict=('本命' if (sel_ok and nok>=2) else ('回収率改善のみ' if roi_only else ('選択期間は基準以上・確認で不成立' if sel_ok else '不採用'))))
json.dump(dict(chosen=chosen,candidates=[v for _,v in sorted(cand,reverse=True)],baseline_selection=dict(hits=int(b.hits),roi=float(b.roi)),methods=summary),open(f'{N}/ydecay_selection.json','w',encoding='utf-8'),ensure_ascii=False,indent=1)
pd.set_option('display.width',250); pd.set_option('display.max_rows',200)
x=R[R.slice.isin(['全体'])]
print(x.pivot_table(index='version',columns='period',values=['hits','roi'],aggfunc='first').round(2).to_string())
print('chosen',chosen,'cand',cand)
for vn,s in summary.items(): print(vn,s['sel_hits'],s['sel_roi'],s['confirm_years_ok'],s['verdict'])
