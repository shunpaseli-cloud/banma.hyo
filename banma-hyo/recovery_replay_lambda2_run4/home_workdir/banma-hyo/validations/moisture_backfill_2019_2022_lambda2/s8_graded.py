#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""段階8(a): 重賞（既存の層が「重賞」の106R）を段階ごとに切り分ける。読むだけ。
既存の作り方（/workspace/banma_third_horse/scripts/01_build_horse_rows.py ほかを読んで確認）:
  O_graded 60R: graded5_recon 46R = 0.5·z(card M1 効用) + 0.5·z(graded ロジット: banma_age4_graded_analysis、2023年4月30日以降の重賞・4歳以上の出走で学習、MIN_TRAIN=40走)、上位3頭
                card_fallback 14R（2023年4月30日〜7月16日、ロジット未学習）= card M1 の上位3頭
  O_normal 扱い 6R（2023年1〜3月の重賞）= ≥4歳平場と同じ（PL＋class_up 補正、PL質量最大）
  Y 扱い 37R（3歳以下を含む重賞）= ≤3歳のスコア（低騎手減点なし）の上位3頭
v4e の作り方は stageD_evaluate_v4e.py の score_of / box_of（定義部分だけ読み込んで実行。書き出しはしない）。
出力: s8_graded_variants.csv, s8_graded_races.csv"""
import os, sys, json, re, numpy as np, pandas as pd
OUT=os.path.dirname(os.path.abspath(__file__)); V='/workspace/banma-hyo/recovery_replay_lambda2_run4/home_workdir/banma-hyo/validations'
src=open(f'{OUT}/stageD_evaluate_v4e.py',encoding='utf-8').read().split('# ---- BOX ----')[0]
src='\n'.join(l for l in src.split('\n') if 'raise SystemExit' not in l)
G={'__file__':f'{OUT}/stageD_evaluate_v4e.py','__name__':'s8lib'}; exec(compile(src,'stageD_v4e_defs','exec'),G)
src2=open(f'{OUT}/stageD_evaluate_v4e.py',encoding='utf-8').read().split('# ---- BOX ----')[1].split('CFG=')[0]
exec(compile(src2,'stageD_v4e_box','exec'),G)
RR=G['RR']; grp=G['grp']; WF=G['WF']; GX=G['GX']; GY=G['GY']; z=G['z']; plbox=G['plbox']; topbox=G['topbox']; A=G['A']; gfeatsrc=G['gfeat']; fit_logit=G['fit_logit']; is_graded=G['is_graded']
BR=pd.read_csv(f'{V}/one_hit_vs_zero_hit_20261228/_baseline_race.csv').set_index('rid'); T=[r for r in BR.index if BR.layer[r]=='重賞']
pays=G['pays']
# ---- card M1（F1 17特徴、全頭4歳以上レースで月次 PL、重みなし）: a22 特徴（履歴2022年1月2日起点）で自作 ----
from scipy.optimize import minimize
FA=pd.read_pickle(f'{OUT}/B_feat_v5mb_a22.pkl'); RA=pd.read_pickle(f'{OUT}/B_race_v3mb_a22.pkl').set_index('rid')
F1=['w_rel','w_delta_prev','w_minus_best_top3','best_top3_missing','female','age_months','c_form_last1','form_avg3','win_rate5','top3_rate5','log_starts','log_days_since','no_history','last_dnf','class_change','class_unknown_or_switch','scratch_hist']
p_=f'{OUT}/s8_cache_m1.npz'
def pl_negll(beta,X,M,O,lam):
    U=X@beta; ll=0.0; Gd=np.zeros_like(beta); avail=M.copy(); R=np.arange(len(X))
    for k in range(3):
        Ua=np.where(avail,U,-1e9); mx=Ua.max(1,keepdims=True); E=np.exp(Ua-mx)*avail; S=E.sum(1,keepdims=True); Pp=E/S; ch=O[:,k]
        ll+=(U[R,ch]-(mx[:,0]+np.log(S[:,0]))).sum(); Gd+=X[R,ch].sum(0)-np.einsum('ri,rif->f',Pp,X); avail[R,ch]=False
    return -ll+lam*beta@beta, -Gd+2*lam*beta
if os.path.exists(p_): M1=dict(np.load(p_,allow_pickle=True)['M1'].item())
else:
    FA['date']=FA.rid.map(RA.date).astype(str); FA['sub']=FA.rid.map(RA['sub'])
    races=[dict(rid=rid,date=g.date.iloc[0],sub=g['sub'].iloc[0],u=g.umaban.values.astype(int),Xf=np.nan_to_num(g[F1].values.astype(float)),fin=g.finish.values) for rid,g in FA.groupby('rid',sort=True)]
    M1={}
    for mo in sorted({r['date'][:7] for r in races if r['date']>='2023-01-01'}):
        start=mo+'-01'; trr=[r for r in races if r['date']<start and r['sub']=='pure_O']
        ev=[r for r in races if r['date'][:7]==mo and r['rid'] in T]
        if not ev: continue
        Aall=np.vstack([r['Xf'] for r in trr]); mu=Aall.mean(0); sd=Aall.std(0); sd[sd<1e-9]=1.0
        X=[];M=[];Oo=[]
        for r in trr:
            fin=r['fin']; o=[i for _,i in sorted((f,i) for i,f in enumerate(fin) if f==f)]
            if len(o)<3: continue
            x=np.zeros((10,len(F1))); m=np.zeros(10,bool); k=min(len(fin),10); x[:k]=(r['Xf'][:k]-mu)/sd; m[:k]=True; o=[i for i in o if i<10]
            if len(o)<3: continue
            X.append(x);M.append(m);Oo.append(o[:3])
        beta=minimize(pl_negll,np.zeros(len(F1)),args=(np.array(X),np.array(M),np.array(Oo),1.0),jac=True,method='L-BFGS-B',options=dict(maxiter=500)).x
        for r in ev: M1[r['rid']]=dict(zip(r['u'].tolist(),(((r['Xf']-mu)/sd)@beta).tolist()))
    np.savez(p_,M1=np.array(M1,dtype=object))
# 既存 M1（診断用に読むだけ）
WP=json.load(open('/workspace/banma_card_horse_score_experiment/walkforward_preds.json'))['M1']['preds']
FJ={r['rid']:[int(x['no']) for x in r['rows']] for r in json.load(open('/workspace/banma_card_horse_score_experiment/features.json')) if r['rid'] in set(T)}
# ---- graded ロジット a22 版: 履歴は2022年1月2日から、学習は2023年1月1日以降の重賞（全頭4歳以上）の出走、40走以上で学習 ----
A2=A[A.date.astype(str)>='2022-01-02']
hist2={}
for k,g in A2[A2.starter].sort_values(['date','rid']).groupby('key'):
    fin=g.finish.values.astype(float); ok=(g.status.values=='finished')&np.isfinite(fin)
    hist2[k]=(g.date.values,fin,ok,np.where(ok,(fin-1)/np.maximum(g.n.values-1,1),np.nan),g.gr.values)
G['hist_rows']=hist2
GR=[rid for rid in GX]  # 全頭4歳以上の重賞
GX2={rid:np.array([gfeatsrc(k,RR.date[rid]) for k in grp[rid].key],float) for rid in GR}
def wf_logit(GXd,train_from,min_starts):
    out={}; byday={}
    for rid in GR: byday.setdefault(RR.date[rid],[]).append(rid)
    for D in sorted(byday):
        prior=[r for r in GR if train_from<=RR.date[r]<D]
        n=sum(len(GY[r]) for r in prior)
        if n<min_starts: continue
        mu,sd,b=fit_logit(np.vstack([GXd[r] for r in prior]),np.concatenate([GY[r] for r in prior]))
        for rid in byday[D]: out[rid]=b[0]+((GXd[rid]-mu)/sd)@b[1:]
    return out
WF2=wf_logit(GX2,'2023-01-01',40); WF3=wf_logit(GX2,'2022-01-02',40)
# ---- 変種 ----
def cls_delta(rid,g):
    m=RR.pre_moist[rid]; w=0.5 if m>=2.5 else (0.25 if m>=1.8 else 0.0); return -0.605*w*z(g.class_up.values)
def box_str(g,bi): return '-'.join(map(str,sorted(int(g.umaban.values[k]) for k in bi)))
def race_box(rid,var):
    g=grp[rid]; u=g.umaban.values; mem=g.mem.values.astype(bool); mi=int(np.where(mem)[0][0]) if mem.any() else None
    yrow=(g.layer.values=='≤3歳').all() if 'layer' in g else False
    s=g.score.values.astype(float)
    if rid not in GX:   # 3歳以下を含む重賞（Y 扱い）
        if var.get('y_nolowj'): s=g.s0.values.astype(float)
        return box_str(g,topbox(u,s,mi))
    logit={'v4e':WF,'a22':WF2,'a22_2022':WF3}[var.get('logit','v4e')].get(rid)
    base=s if var.get('base','pl')=='pl' else np.array([M1.get(rid,{}).get(int(x),np.nan) for x in u])
    if not np.isfinite(base).all(): base=s
    if logit is not None: return box_str(g,topbox(u,0.5*z(base)+0.5*z(logit),mi))
    fb=var.get('fallback','v4e')
    if fb=='v4e': return box_str(g,topbox(u,s,mi))
    if fb=='card': return box_str(g,topbox(u,base,mi))
    if fb=='age4': return box_str(g,plbox(s+cls_delta(rid,g),mi))
VARS={'G0 v4e':{},
 'G1 3歳以下を含む重賞は低騎手減点なし':{'y_nolowj':True},
 'G2 基礎を card M1（a22）に':{'base':'m1'},
 'G3 ロジットを a22（履歴2022年1月2日〜・学習2023年1月1日〜・40走）に':{'logit':'a22'},
 'G4 ロジット未学習のときは card の上位3頭':{'fallback':'card'},
 'G5 ロジット未学習のときは ≥4歳平場と同じ':{'fallback':'age4'},
 'G6 G1＋G2＋G3＋G4':{'y_nolowj':True,'base':'m1','logit':'a22','fallback':'card'},
 'G7 G1＋G2＋G3＋G5':{'y_nolowj':True,'base':'m1','logit':'a22','fallback':'age4'},
 'G8 G1＋G2＋ロジット a22（学習2022年1月2日〜）＋G5':{'y_nolowj':True,'base':'m1','logit':'a22_2022','fallback':'age4'},
}
rows=[]; per={}
for nm,var in VARS.items():
    bs={rid:race_box(rid,var) for rid in T if rid in grp}
    same={rid:bs[rid]==BR.box[rid] for rid in bs}
    per[nm]=same
    def kind(rid):
        if rid not in GX: return 'Y扱い'
        return 'O_graded' if rid>='20230430' else 'O_normal扱い(2023年1〜3月)'
    r=dict(variant=nm,races=len(same),same=sum(same.values()),rate=round(100*np.mean(list(same.values())),1))
    for k in ['Y扱い','O_graded','O_normal扱い(2023年1〜3月)']:
        v=[same[x] for x in same if kind(x)==k]; r[k]=f"{sum(v)}/{len(v)}"
    hits=0; pay=0
    for rid,b in bs.items():
        hp=[y for cc,y in pays.get(rid,[]) if '-'.join(map(str,sorted(cc)))==b]; hits+=bool(hp); pay+=sum(hp)
    r['hits_2023_2026']=hits; r['roi']=round(pay/len(bs)/6,2)
    rows.append(r); print(r,flush=True)
pd.DataFrame(rows).to_csv(f'{OUT}/s8_graded_variants.csv',index=False,encoding='utf-8-sig')
# 診断: 基礎とロジットの相関（O_graded）
dg=[]
for rid in T:
    if rid not in GX or rid not in WP: continue
    g=grp[rid]; u=g.umaban.values.astype(int); wp=dict(zip(FJ.get(rid,[]),WP[rid]))
    e=np.array([wp.get(int(x),np.nan) for x in u]); m1=np.array([M1.get(rid,{}).get(int(x),np.nan) for x in u]); pl=g.score.values
    if np.isfinite(e).all():
        dg.append(dict(rid=rid,corr_M1mine_M1exist=pd.Series(m1).corr(pd.Series(e)),corr_PL_M1exist=pd.Series(pl).corr(pd.Series(e)),maxdiff_M1=float(np.nanmax(np.abs(m1-e)))))
D=pd.DataFrame(dg); print('M1 診断',len(D),D[['corr_M1mine_M1exist','corr_PL_M1exist','maxdiff_M1']].median().round(4).to_dict())
print('ロジットあり v4e/a22/a22_2022:',sum(r in WF for r in T),sum(r in WF2 for r in T),sum(r in WF3 for r in T))
