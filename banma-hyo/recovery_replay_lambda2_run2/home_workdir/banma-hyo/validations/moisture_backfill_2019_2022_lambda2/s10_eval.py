#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""長い履歴の診断（≥4歳平場）評価。≤3歳は v4e のまま、O層だけ s10_cache の各版に替えて、≥4歳平場レースの BOX（v4e と同じ: class_up 雨補正＋PL最尤BOX）を出す。
あわせて馬の入れ替わり（2019〜2021年の履歴を持つ馬の割合）と、長い履歴と前年起点で特徴量が違う馬の割合を年別に出し、レースを層別する。
出力: s10_results.csv, s10_race_level.csv, s10_turnover.csv, s10_coldiff.csv, s10_strata.csv"""
import os, numpy as np, pandas as pd
OUT=os.path.dirname(os.path.abspath(__file__))
src=open(f'{OUT}/s9_eval.py',encoding='utf-8').read().split('VAR={')[0]
G={'__file__':f'{OUT}/s9_eval.py','__name__':'s10lib'}; exec(compile(src,'s9_defs','exec'),G)
evaluate=G['evaluate']; C=G['C']; yl=G['yl']; RR=G['RR']
base=C.score.values.astype(float)
def L(nm): return np.load(f'{OUT}/s10_cache/{nm}.npz')['so']
def comp(prefix):
    v=np.full(len(C),np.nan)
    for yr in range(2021,2027):
        s=L(f'{prefix}_{yr}'); m=np.isfinite(s); v[m]=s[m]
    return v
VERS={'P 前年起点（v4e型の分割）':comp('P'),'A22 2022年起点固定（=v4e）':L('A22'),'A21 2021年起点':L('A21'),'A20 2020年起点':L('A20'),'L19 2019年起点（拡大型）':L('L19'),
 'L19 学習行の半減期1年':L('L19_half1'),'L19 学習行の半減期2年':L('L19_half2'),'L19 学習行の半減期3年':L('L19_half3'),
 'L19 季節重みなし':L('L19_noseason'),'P 季節重みなし':comp('P_noseason'),'L19 Eloなし':L('L19_noelo'),'P Eloなし':comp('P_noelo'),
 'L19 学習は直前2年':L('L19_roll2y'),'L19 学習は直前3年':L('L19_roll3y')}
# 確認: A22 は v4e の O（s7_cache/O_a22）と同じか、L19 は s9 L_exp と同じか
oa=np.load(f'{OUT}/s7_cache/O_a22.npz')['score']; le=np.load(f'{OUT}/s9_cache2/L_exp.npz')['so']; d=C.date.astype(str).values; ok=~yl
m=ok&(d>='2023-01-01')&np.isfinite(VERS['A22 2022年起点固定（=v4e）']); print('A22 vs O_a22 最大差',np.nanmax(np.abs(VERS['A22 2022年起点固定（=v4e）'][m]-oa[m])))
m=ok&(d>='2021-01-01')&np.isfinite(VERS['L19 2019年起点（拡大型）']); print('L19 vs L_exp 最大差',np.nanmax(np.abs(VERS['L19 2019年起点（拡大型）'][m]-le[m])))
RL=[]
for vn,v in VERS.items():
    sc=np.where(yl,base,v)
    X=evaluate(sc,'2021-01-01','2026-12-21',vn); X=X[(X.miss==0)&(X.layer=='≥4歳平場')]; RL.append(X)
RL=pd.concat(RL); RL['year']=RL.date.str[:4]; RL.to_csv(f'{OUT}/s10_race_level.csv',index=False,encoding='utf-8-sig')
def agg(x):
    n=len(x)
    if n==0: return dict(races=0)
    pp=np.sort(x.pay.values)[::-1]
    return dict(races=n,hits=int(x.hit.sum()),hit_rate=round(x.hit.mean()*100,2),roi=round(x.pay.sum()/(n*600)*100,2),roi_ex_top3=round((x.pay.sum()-pp[:3].sum())/((n-3)*600)*100,2) if n>3 else None,zero=int(x.zero.sum()))
PER={'2021-2023':('2021','2023'),'2024-2026':('2024','2026'),**{y:(y,y) for y in ['2021','2022','2023','2024','2025','2026']}}
res=[]
for vn in VERS:
    x0=RL[RL.tag==vn]
    for pn,(a,b) in PER.items():
        x=x0[(x0.year>=a)&(x0.year<=b)]
        if len(x)==0: continue
        res.append(dict(version=vn,period=pn,slice='≥4歳平場',**agg(x)))
        if len(pn)>4:
            for bd in ['乾<1.8','雨1.8-2.9','重≥3.0']: res.append(dict(version=vn,period=pn,slice=bd,**agg(x[x.band==bd])))
R=pd.DataFrame(res); R.to_csv(f'{OUT}/s10_results.csv',index=False,encoding='utf-8-sig')
pd.set_option('display.width',250); pd.set_option('display.max_rows',400)
print(R[R.slice=='≥4歳平場'].pivot_table(index='version',columns='period',values=['hits','roi'],aggfunc='first')[[('hits','2021-2023'),('roi','2021-2023'),('hits','2024-2026'),('roi','2024-2026')]].to_string())
# ---- 入れ替わりと特徴量の違い ----
F=pd.read_pickle(f'{OUT}/B_feat_v5mb.pkl'); F['date']=F.rid.map(RR.date).astype(str); F['layer']=F.rid.map(RR.layer)
first=F[F.finish.notna()|True].groupby('key').date.min()
F['first']=F.key.map(first)
FO=['w_rel','w_delta_prev','w_minus_best_top3','best_top3_missing','female','age_months','c_form_last1','form_avg3','win_rate5','top3_rate5','log_starts','log_days_since','no_history','last_dnf','class_change','class_unknown_or_switch','scratch_hist','elo_0','elo_1']
tv=[]; cd=[]; rowdiff=pd.Series(np.nan,index=F.index); anyold=pd.Series(np.nan,index=F.index)
for yr in range(2021,2027):
    tag='a%02d'%(yr-2001); anc=f'{yr-1}-01-02'
    P=pd.read_pickle(f'{OUT}/B_feat_v5mb_{tag}.pkl').set_index(['rid','umaban'])
    m=(F.date.str[:4]==str(yr))&(F.layer=='≥4歳平場'); Fy=F[m]
    Pv=P.reindex(list(zip(Fy.rid,Fy.umaban)))[FO].values.astype(float); Lv=Fy[FO].values.astype(float)
    dif=~np.isclose(np.nan_to_num(Lv,nan=-999),np.nan_to_num(Pv,nan=-999),atol=1e-9)
    rowdiff[Fy.index]=dif.any(1).astype(float); anyold[Fy.index]=(Fy['first']<'2022-01-01').astype(float).values
    tv.append(dict(year=yr,runners=len(Fy),share_hist_2019_2021=round((Fy['first']<'2022-01-01').mean()*100,1),share_hist_before_anchor=round((Fy['first']<anc).mean()*100,1),
                   share_feat_differs=round(dif.any(1).mean()*100,1),share_hist_5y_plus=round((Fy['first']<f'{yr-5}-01-01').mean()*100,1)))
    for k,c in enumerate(FO):
        dd=Lv[:,k]-Pv[:,k]; cd.append(dict(year=yr,col=c,differ_pct=round(dif[:,k].mean()*100,1),mean_L=round(np.nanmean(Lv[:,k]),3),mean_P=round(np.nanmean(Pv[:,k]),3),mean_abs_diff=round(np.nanmean(np.abs(dd)),3)))
TV=pd.DataFrame(tv); TV.to_csv(f'{OUT}/s10_turnover.csv',index=False,encoding='utf-8-sig'); print(TV.to_string(index=False))
CD=pd.DataFrame(cd); CD.to_csv(f'{OUT}/s10_coldiff.csv',index=False,encoding='utf-8-sig')
print(CD.pivot_table(index='col',columns='year',values='differ_pct').to_string())
print(CD[CD.col.isin(['log_starts','elo_0','elo_1','win_rate5','class_change'])].pivot_table(index='col',columns='year',values=['mean_L','mean_P']).round(2).to_string())
# レース層別: 特徴量が違う馬の割合（レース内）
F['rowdiff']=rowdiff; F['old']=anyold
rs=F[F.rowdiff.notna()].groupby('rid').agg(diff_share=('rowdiff','mean'),old_share=('old','mean'))
a=RL[RL.tag=='L19 2019年起点（拡大型）'].set_index('rid'); b=RL[RL.tag=='P 前年起点（v4e型の分割）'].set_index('rid')
J=a[['year','hit','pay','zero','band']].join(b[['hit','pay','zero']],rsuffix='_P').join(rs,how='left')
J['period']=np.where(J.year<='2023','2021-2023','2024-2026')
J['bin']=pd.cut(J.diff_share,[-0.01,0.5,0.8,1.0],labels=['違う馬<50%','50〜80%','≥80%'])
st=[]
for (pn,bn),g in J.groupby(['period','bin'],observed=True):
    n=len(g); st.append(dict(period=pn,bin=str(bn),races=n,L_hits=int(g.hit.sum()),P_hits=int(g.hit_P.sum()),L_roi=round(g.pay.sum()/n/6,2),P_roi=round(g.pay_P.sum()/n/6,2),L_zero=int(g.zero.sum()),P_zero=int(g.zero_P.sum())))
for pn,g in J.groupby('period'):
    gain=g[(g.hit==1)&(g.hit_P==0)]; loss=g[(g.hit==0)&(g.hit_P==1)]
    st.append(dict(period=pn,bin='効いた（L的中・P外れ）',races=len(gain),L_roi=round(gain.pay.sum()/600*100/max(len(g),1),2),mean_diff_share=round(gain.diff_share.mean()*100,1),mean_old_share=round(gain.old_share.mean()*100,1)))
    st.append(dict(period=pn,bin='外れた（P的中・L外れ）',races=len(loss),P_roi=round(loss.pay_P.sum()/600*100/max(len(g),1),2),mean_diff_share=round(loss.diff_share.mean()*100,1),mean_old_share=round(loss.old_share.mean()*100,1)))
    st.append(dict(period=pn,bin='全レース平均',races=len(g),mean_diff_share=round(g.diff_share.mean()*100,1),mean_old_share=round(g.old_share.mean()*100,1)))
ST=pd.DataFrame(st); ST.to_csv(f'{OUT}/s10_strata.csv',index=False,encoding='utf-8-sig'); print(ST.to_string(index=False))
