#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""【v4f: v4e の写し。変更は「2023年1月2日以降の重賞×全頭4歳以上」だけ: 基礎を card M1（s8_cache_m1.npz、a22 特徴・月次PL・重みなし）に、ロジットを既存 analyze_graded.py と同じ手順（履歴窓2023年1月2日〜・40走上限なし・重賞フラグ=種別「重賞」かつ2023年4月30日以降・学習は4歳以上の完走行40行以上、s8b_cache_wf4_gk2.pkl の WF4a）に。全頭ロジットがあれば 0.5·z(M1)+0.5·z(ロジット)、無ければ M1 上位3頭。2022年以前は v4e と同じ。既定は評価のみ（d4f/ に書く）、引数 save のときだけ horse_scores_2019_2026_v4f.csv を書く（比較してから保存）】
【v4e: ≥4歳平場・重賞の O層スコアを s7_cache/O_a22（2023年以降は履歴2022年1月2日起点）に、2023年以降の class_up を a22 に差し替え。それ以外は v4d と同じ。元の説明→ ≤3歳だけ C_horse_scores_v5e（s6 W4 = S2切替＋学習行はその日の馬体重・予測行は前走馬体重＋2023年以降は履歴2022年1月2日起点＋騎手出走数は前開催日までの出走数）を使う。他は v4c と同じ】【v4e: ≤3歳は v4（直前レースの公式水分）、≥4歳平場の class_up 補正水分は v3 のまま。stageD_evaluate_v4mb.py の写し。出力は d4e/ と horse_scores_2019_2026_v4f.csv】
【元の説明: 水分差し替え版・≤3歳の水分は B_feat_v5mb、≥4歳の補正水分は気象庁観測からの前日予測相当】baseline_backfill_2019_2022_lambda2 の同名スクリプトの写し。入力Aは元フォルダを読むだけ。
段階D v3: v5スコア（特徴の定義差を直した版）に ≥4歳平場の雨の class_up 補正と、重賞×4歳以上の graded5 を入れて、
BOX・成績（2019〜2026年）と既存 H_prev_all3（2023年1月2日〜2026年12月21日）との一致を出す。v2 までの出力は残す。
- class_up 補正（age4ClassUpWet.js v3 と同じ）: 水分≥2.5で w=0.5、≥1.8で w=0.25、効用 u − 0.605·w·z(class_up)（レース内z、欠けは0）。
  水分は発走前に分かるもの: 2023年12月31日まで＝直前開催の最終レースの公式水分（既存キットの yhat と同じ定義）、
  2024年1月1日から＝既存の前日予測 band_prevday（missed_horse_profile_20270101/race_dataset.csv の prerace_moist、無ければ直前開催の公式）。
- graded5（gradedScoreAge4.js と同じ形）: 重賞かつ出走馬が全部4歳以上のレースだけ。card効用z（ここでは再現PL効用）と
  「直近フォーム7特徴のロジスティック（3着以内）」のzを等重み、上位3頭（メムロ強制）。7特徴は各馬の直近40走（その日より前）から。
  ロジスティックの係数は「その開催日より前の重賞×4歳以上の出走馬」で毎開催日に学習（L2 C=1、学習データで標準化）。前の重賞が15レース未満なら card のみ。
  参考として、2023年以降だけ本番係数（learned_model.json の graded5_age4、2023年以降のデータで学習＝期間内学習）でも一致を出す。
出力: v3/D3_race_level.csv, horse_scores_2019_2026_v4.csv, v3/D3_summary.csv, v3/D3_agreement.csv, v3/D3_agreement_by_config.csv"""
import os, json, itertools, re, unicodedata
import numpy as np, pandas as pd
from scipy.optimize import minimize
OUT=os.path.dirname(os.path.abspath(__file__)); SRC='/workspace/banma-hyo/recovery_replay_lambda2_run4/home_workdir/banma-hyo/validations/baseline_backfill_2019_2022_lambda2'; W=f'{OUT}/d4f'; import sys, pickle; SAVE=(len(sys.argv)>1 and sys.argv[1]=='save')
if os.path.exists(f'{OUT}/horse_scores_2019_2026_v4f.csv'): raise SystemExit('horse_scores_2019_2026_v4f.csv は既にある（上書きしない）')
os.makedirs(W,exist_ok=True); V='/workspace/banma-hyo/recovery_replay_lambda2_run4/home_workdir/banma-hyo/validations'
PRODSRC=f'{V}/jockey_penalty_prod_20261227/repo/frontend/src/data'
S=pd.read_pickle(f'{OUT}/C_horse_scores_v5e.pkl'); F=pd.read_pickle(f'{OUT}/B_feat_v5mb.pkl'); RR=pd.read_pickle(f'{OUT}/B_race_v3mb.pkl').set_index('rid')
_fa=pd.read_pickle(f'{OUT}/B_feat_v5mb_a22.pkl').set_index(['rid','umaban']).class_up; _m=(F.rid.map(RR.date).astype(str)>='2023-01-01').values  # v4e: 2023年以降の class_up は a22（履歴2022年1月2日起点）
F['class_up']=np.where(_m,np.array([_fa.get((r,int(u)),np.nan) for r,u in zip(F.rid,F.umaban)],float),F.class_up.values)
A=pd.read_pickle(f'{SRC}/A_horses.pkl'); AR=pd.read_pickle(f'{SRC}/A_races.pkl').set_index('rid')
RD=pd.read_csv(f'{V}/missed_horse_profile_20270101/race_dataset.csv',encoding='utf-8-sig').set_index('rid')
G=json.load(open(f'{PRODSRC}/grade_races.json')); GM=json.load(open(f'{PRODSRC}/learned_model.json'))['graded5_age4']
RR.loc[RR.kind=='重賞','layer']='重賞'; S['layer']=S.rid.map(RR.layer)
P=pd.read_pickle(f'{SRC}/A_payouts.pkl'); pays={r:[(frozenset(c),y) for c,y in zip(g.combo,g.yen)] for r,g in P.groupby('rid')}
nk=lambda s: unicodedata.normalize('NFKC',str(s or ''))
KW=[nk(k) for k in G['name_keywords']]
def is_graded(rid):
    n=nk(AR.name.get(rid,''))
    return AR.kind.get(rid,'')=='重賞' or bool(re.search(r'BG[123]',n)) or any(k in n for k in KW)
# ---- 水分（発走前） ----
def pre_moist(rid):
    d=RR.date[rid]; l=RR.lag_moist[rid]
    if d>='2024-01-01':
        v=RD.prerace_moist.get(rid,np.nan)
        if v==v: return float(v)
    return float(l) if l==l else np.nan
RR['pre_moist_v3']=[pre_moist(r) for r in RR.index]
# 水分差し替え: ≥4歳の class_up 補正と水分帯は、気象庁の観測（前日まで）＋現行 v2 式の stage1（当日は降水0・前日の湿度/蒸発散、尺度換算なし）＝前日予測に相当
MM=pd.read_csv(f'{OUT}/s2_race_moisture.csv',encoding='utf-8-sig').set_index('rid')
RR['pre_moist']=RR.index.map(MM.s1_raw_dry).astype(float)
RR.loc[RR.pre_moist.isna(),'pre_moist']=RR.pre_moist_v3
# v4e: ≥4歳平場の class_up 補正と水分帯の水分は v3 のまま（2023年12月31日まで前の開催日の最終レース、2024年1月1日から既存ログの前日予測 band_prevday）
RR['pre_moist_s1']=RR['pre_moist']; RR['pre_moist']=RR['pre_moist_v3']
# ---- graded5 の7特徴（直近40走） ----
A['date']=A.rid.map(AR.date); A['n']=A.rid.map(A[A.starter].groupby('rid').size())
A['gr']=[is_graded(r) for r in A.rid]
hist_rows={}
for k,g in A[A.starter].sort_values(['date','rid']).groupby('key'):
    fin=g.finish.values.astype(float); ok=(g.status.values=='finished')&np.isfinite(fin)
    hist_rows[k]=(g.date.values,fin,ok,np.where(ok,(fin-1)/np.maximum(g.n.values-1,1),np.nan),g.gr.values)
IMP=GM['imputation']['no_finished_prior']; FEAT=GM['features']
def gfeat(key,D):
    h=hist_rows.get(key)
    if h is None: return [IMP[f] for f in FEAT[:5]]+[0,0]
    d,fin,ok,nf,gr=h; j=np.searchsorted(d,D); lo=max(0,j-40)
    d,fin,ok,nf,gr=d[lo:j],fin[lo:j],ok[lo:j],nf[lo:j],gr[lo:j]
    nP=len(d); pg=int(gr.sum())
    fi=np.where(ok)[0]
    if len(fi)==0: return [IMP['last5_mean_norm_finish'],IMP['last5_win_rate'],IMP['career_win_rate_before'],IMP['last_start_finish'],IMP['days_since_last'],pg,nP]
    l5=fi[-5:]; last=fi[-1]
    return [float(np.mean(nf[l5])),float(np.mean(fin[l5]==1)),float(np.sum(fin[ok]==1))/nP if nP else IMP['career_win_rate_before'],float(fin[last]),
            max(0,(pd.Timestamp(D)-pd.Timestamp(d[last])).days),pg,nP]
S=S.merge(F[['rid','umaban','key','age','class_up']],on=['rid','umaban'],how='left')
grp={rid:g for rid,g in S.groupby('rid',sort=True)}
GR=[rid for rid,g in grp.items() if is_graded(rid) and (g.age>=4).all() and RR.layer.get(rid)=='重賞']
GX={}; GY={}
for rid in GR:
    g=grp[rid]; D=RR.date[rid]
    GX[rid]=np.array([gfeat(k,D) for k in g.key],float); GY[rid]=(g.finish.values<=3).astype(float)
def fit_logit(X,y):
    mu=X.mean(0); sd=X.std(0); sd[sd==0]=1; Z=(X-mu)/sd; Z1=np.hstack([np.ones((len(Z),1)),Z])
    def f(b):
        t=Z1@b; return np.sum(np.logaddexp(0,t)-y*t)+0.5*np.sum(b[1:]**2)
    def gr(b):
        p=1/(1+np.exp(-(Z1@b))); g=Z1.T@(p-y); g[1:]+=b[1:]; return g
    b=minimize(f,np.zeros(Z1.shape[1]),jac=gr,method='L-BFGS-B').x
    return mu,sd,b
WF={}; byday={}
for rid in GR: byday.setdefault(RR.date[rid],[]).append(rid)
for D in sorted(byday):
    prior=[r for r in GR if RR.date[r]<D]
    if len(prior)<15: continue
    mu,sd,b=fit_logit(np.vstack([GX[r] for r in prior]),np.concatenate([GY[r] for r in prior]))
    for rid in byday[D]: WF[rid]=b[0]+((GX[rid]-mu)/sd)@b[1:]
pm=np.array([GM['normalization']['mu'][f] for f in FEAT]); ps=np.array([GM['normalization']['sd'][f] for f in FEAT])
pb=np.array([GM['coefficients']['beta'][f] for f in FEAT]); pi=GM['coefficients']['intercept']
PRODL={rid:pi+((GX[rid]-pm)/ps)@pb for rid in GR}
def z(v):
    v=np.asarray(v,float); ok=np.isfinite(v)
    if ok.sum()<2: return np.zeros_like(v)
    sd=v[ok].std(); return np.where(ok,(v-v[ok].mean())/sd,0.0) if sd>0 else np.zeros_like(v)
M1=dict(np.load(f'{OUT}/s8_cache_m1.npz',allow_pickle=True)['M1'].item())
WF4=pickle.load(open(f'{OUT}/s8b_cache_wf4_gk2.pkl','rb'))['WF4a']
# ---- BOX ----
_C={n:list(itertools.combinations(range(n),3)) for n in range(3,19)}; _P=list(itertools.permutations(range(3)))
def plbox(u,must=None):
    u=np.asarray(u,float); p=np.exp(u-u.max()); p/=p.sum(); best=None
    for c in _C[len(u)]:
        if must is not None and must not in c: continue
        t=0.0
        for a,b,cc in _P:
            i,j,k=c[a],c[b],c[cc]; t+=p[i]*p[j]/max(1-p[i],1e-12)*p[k]/max(1-p[i]-p[j],1e-12)
        if best is None or t>best[0]: best=(t,c)
    return best[1]
def topbox(u,s,mi):
    order=sorted(range(len(u)),key=lambda k:(-s[k],u[k]))
    if mi is not None: order=[mi]+[k for k in order if k!=mi]
    return tuple(sorted(order[:3]))
def score_of(rid,g,cfg):
    L=RR.layer[rid]; s=g.score.values.astype(float)
    if L=='≥4歳平場' and cfg['classup']:
        m=(RR.pre_moist_v3[rid] if cfg.get('mv3') else RR.pre_moist[rid]); w=0.5 if m>=2.5 else (0.25 if m>=1.8 else 0.0)
        s=s-0.605*w*z(g.class_up.values)
    if rid in GX and cfg['graded']=='v4f' and RR.date[rid]>='2023-01-02':
        b=np.array([M1.get(rid,{}).get(int(x),np.nan) for x in g.umaban.values],float)
        if np.isfinite(b).all():
            lg=WF4.get(rid)
            return 0.5*z(b)+0.5*z(lg) if (lg is not None and np.isfinite(lg).all()) else b
    if rid in GX and cfg['graded']:
        lg=WF.get(rid) if cfg['graded'] in ('wf','v4f') else PRODL.get(rid)
        if lg is not None: s=0.5*z(g.score.values)+0.5*z(lg)
    return s
def box_of(rid,g,s):
    u=g.umaban.values; mem=g.mem.values.astype(bool); mi=int(np.where(mem)[0][0]) if mem.any() else None
    if RR.layer[rid]=='≥4歳平場': return tuple(sorted(plbox(s,mi)))
    return topbox(u,s,mi)
def band(m): return 'unk' if m!=m else ('乾<1.8' if m<1.8 else ('雨1.8-2.9' if m<3.0 else '重≥3.0'))
CFG={'D v4e':dict(classup=True,graded='wf'),
     'F v4f候補（2023年以降の重賞を既存手順に）':dict(classup=True,graded='v4f')}
BRC=pd.read_csv(f'{V}/one_hit_vs_zero_hit_20261228/_baseline_race.csv').set_index('rid')
BH=pd.read_csv(f'{V}/one_hit_vs_zero_hit_20261228/_baseline_horse_scores.csv'); BHs={(r,int(u)):s for r,u,s in zip(BH.rid,BH.umaban,BH.score)}
res={c:[] for c in CFG}; keep={}
for rid,g in grp.items():
    if rid not in pays or len(g)<3 or not np.isfinite(g.score.values).all(): continue
    for c,cfg in CFG.items():
        s=score_of(rid,g,cfg); bi=box_of(rid,g,s); u=g.umaban.values
        b=frozenset(int(u[k]) for k in bi); ps_=pays[rid]; hp=[y for cc,y in ps_ if cc==b]
        t3=frozenset().union(*[cc for cc,y in ps_]); dh=len(ps_)>1
        bs='-'.join(map(str,sorted(b))); same=np.nan; cr=np.nan
        if rid in BRC.index:
            same=float(bs==BRC.box[rid]); e=np.array([BHs.get((rid,int(x)),np.nan) for x in u])
            if np.isfinite(e).all() and np.std(e)>0 and np.std(s)>0: cr=pd.Series(s).rank().corr(pd.Series(e).rank())
        res[c].append(dict(rid=rid,date=RR.date[rid],year=RR.date[rid][:4],layer=RR.layer[rid],band_prerace=band(RR.pre_moist[rid]),pre_moist=RR.pre_moist[rid],
            moist_official=RR.moist_official[rid],box=bs,hit=int(bool(hp)),pay=float(sum(hp)),zero=int((not hp) and (not dh) and len(b&t3)==0),n_in=len(b&t3),deadheat=dh,
            box_same_base=same,rank_corr_base=cr))
        if c.startswith('F '): keep[rid]=(s,bi)
# 一致表（構成別）
ag=[]
for c in CFG:
    X=pd.DataFrame(res[c]); X=X[X.box_same_base.notna()]
    for L in ['全体','≤3歳','≥4歳平場','重賞']:
        x=X if L=='全体' else X[X.layer==L]
        ag.append(dict(config=c,layer=L,races=len(x),box_same=int(x.box_same_base.sum()),box_same_rate=round(x.box_same_base.mean()*100,1),mean_rank_corr=round(x.rank_corr_base.mean(),3)))
AG=pd.DataFrame(ag); AG.to_csv(f'{W}/D3_agreement_by_config.csv',index=False,encoding='utf-8-sig')
RL=pd.DataFrame(res['F v4f候補（2023年以降の重賞を既存手順に）']); RLD=pd.DataFrame(res['D v4e']); RLD.to_csv(f'{W}/D3_race_level_v4e_recalc.csv',index=False,encoding='utf-8-sig'); RL.to_csv(f'{W}/D3_race_level.csv',index=False,encoding='utf-8-sig')
# horse_scores v3
S2=S.copy(); S2['score_v3']=np.nan; S2['in_box']=False; S2['pred_rank']=0
for rid,(s,bi) in keep.items():
    g=grp[rid]; S2.loc[g.index,'score_v3']=s; S2.loc[g.index[list(bi)],'in_box']=True
    u=g.umaban.values; order=sorted(range(len(u)),key=lambda k:(-s[k],u[k])); rk=np.empty(len(u),int); rk[order]=np.arange(1,len(u)+1); S2.loc[g.index,'pred_rank']=rk
HS=S2.drop(columns=['age']).merge(F[['rid','umaban','age','sex_male','sex_gelding','sled_weight','jockey','body_weight']],on=['rid','umaban'],how='left')
HS['sex']=np.where(HS.sex_male==1,'牡',np.where(HS.sex_gelding==1,'セ','牝'))
HS=HS.rename(columns={'rid':'race_id','body_weight':'body_weight_used'}); HS['score']=HS.score_v3
HS['weight_reduction']=np.nan; HS['body_weight_source']='前走の公式馬体重（月次ZIP）'; HS['prev_bw_race_id']=''
cols=['race_id','date','layer','umaban','name','age','sex','sled_weight','jockey','weight_reduction','score','pred_rank','in_box','body_weight_used','body_weight_source','prev_bw_race_id']
p=f'{OUT}/horse_scores_2019_2026_v4f.csv'
if SAVE:
    if os.path.exists(p): raise SystemExit('horse_scores_2019_2026_v4f.csv は既にある（上書きしない）')
    HS[cols].to_csv(p,index=False,encoding='utf-8-sig'); print('保存',p)
def agg(x):
    n=len(x)
    if n==0: return dict(races=0)
    pp=np.sort(x.pay.values)[::-1]
    return dict(races=n,hits=int(x.hit.sum()),hit_rate=round(x.hit.mean()*100,2),roi=round(x.pay.sum()/(n*600)*100,2),zero=int(x.zero.sum()),zero_rate=round(x.zero.mean()*100,2),
        in1=int((x.n_in==1).sum()),in2=int((x.n_in==2).sum()),in3=int((x.n_in==3).sum()),roi_ex_top3=round((x.pay.sum()-pp[:3].sum())/((n-3)*600)*100,2) if n>3 else None)
out=[]
for yr in ['2019','2020','2021','2022','2019-2022','2020-2022','2023','2024','2025','2026(〜12/21)','2024-2026(〜12/21)']:
    if yr=='2019-2022': ym=RL.year.isin(['2019','2020','2021','2022'])
    elif yr=='2020-2022': ym=RL.year.isin(['2020','2021','2022'])
    elif yr.startswith('2024-2026'): ym=(RL.date>='2024-01-01')&(RL.date<='2026-12-21')
    elif yr.startswith('2026'): ym=(RL.year=='2026')&(RL.date<='2026-12-21')
    else: ym=(RL.year==yr)
    out.append(dict(period=yr,slice='全体',**agg(RL[ym])))
    for L in ['≤3歳','≥4歳平場','重賞']: out.append(dict(period=yr,slice=L,**agg(RL[ym&(RL.layer==L)])))
    for bd in ['乾<1.8','雨1.8-2.9','重≥3.0','unk']: out.append(dict(period=yr,slice='水分帯 '+bd,**agg(RL[ym&(RL.band_prerace==bd)])))
SU=pd.DataFrame(out); SU.to_csv(f'{W}/D3_summary.csv',index=False,encoding='utf-8-sig')
n_m1=sum(1 for r in GX if RR.date[r]>='2023-01-02' and r in M1); n_gx23=sum(1 for r in GX if RR.date[r]>='2023-01-02'); print('2023年以降の全頭4歳以上重賞',n_gx23,'M1あり',n_m1,'WF4あり',sum(1 for r in GX if r in WF4))
chg=(RL.set_index('rid').box!=RLD.set_index('rid').box); print('BOXが変わったレース',int(chg.sum()),'最初',RL.set_index('rid')[chg].index.min())
# 年×層の一致
X=RL[RL.box_same_base.notna()]
ya=[dict(year=y,layer=L,races=len(g),box_same_rate=round(g.box_same_base.mean()*100,1),mean_rank_corr=round(g.rank_corr_base.mean(),3)) for (y,L),g in X.groupby(['year','layer'])]
pd.DataFrame(ya).to_csv(f'{W}/D3_agreement.csv',index=False,encoding='utf-8-sig')
print('graded pure_O races',len(GR),'WF適用',len(WF))
pd.set_option('display.width',250); print(AG.to_string(index=False)); print(SU[SU.period.isin(['2019','2020','2021','2022','2019-2022','2024-2026(〜12/21)'])].to_string(index=False)); print(pd.DataFrame(ya).to_string(index=False))
