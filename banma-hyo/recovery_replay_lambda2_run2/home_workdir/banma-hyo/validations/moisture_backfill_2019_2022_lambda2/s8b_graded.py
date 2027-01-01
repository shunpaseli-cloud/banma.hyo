#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""段階8b(a): 既存 graded ロジット手順（analyze_graded.py を読むだけで確認）の発走前再現。
既存: 履歴窓 2023年1月2日〜（40走上限なし、全年齢の出走を履歴に含む）、学習は重賞の4歳以上の完走行（特徴が揃う行）、40行以上で学習、
全頭にロジットがあるときだけ 0.5·z(M1)+0.5·z(logit)、なければ M1 上位3頭。
WF4a: 学習プール 2023年1月2日〜 / WF4b: 2023年4月30日〜（既存 CSV の重賞行の開始日に合わせる版）。書き出しは s8b_graded_variants.csv と s8b_logit_feat_check.csv のみ。"""
import os, numpy as np, pandas as pd, unicodedata
OUT=os.path.dirname(os.path.abspath(__file__))
src=open(f'{OUT}/s8_graded.py',encoding='utf-8').read()
pre=src.split('VARS={')[0]
G={'__file__':f'{OUT}/s8_graded.py','__name__':'s8b'}; exec(compile(pre,'s8_defs','exec'),G)
A=G['A']; grp=G['grp']; RR=G['RR']; GX=G['GX']; WF=G['WF']; WF2=G['WF2']; M1=G['M1']; z=G['z']; topbox=G['topbox']; plbox=G['plbox']
T=G['T']; BR=G['BR']; pays=G['pays']; fit_logit=G['fit_logit']; cls_delta=G['cls_delta']; box_str=G['box_str']; F=G['G']['F']; AR=G['G']['AR']; nkf=G['G']['nk']
if 'age' not in A.columns: A=A.merge(F[['rid','umaban','age']],on=['rid','umaban'],how='left')
import re
print('status',A.status.value_counts().to_dict(),'starter',A.groupby('status').starter.mean().round(2).to_dict())
DNF=A.status.astype(str).str.contains('not_finish|disq|中止|失格|DNF|dnf',regex=True)
A['st2']=A.starter|DNF
A['gbg']=[bool(re.search(r'BG[123]',nkf(AR.name.get(r,'')))) for r in A.rid]
print('BG名の重賞(2023年〜,4歳以上の出走あり)',A[(A.date.astype(str)>='2023-01-02')&A.gbg].rid.nunique(),'うち4月30日〜',A[(A.date.astype(str)>='2023-04-30')&A.gbg].rid.nunique(),'最初',A[(A.date.astype(str)>='2023-01-02')&A.gbg].rid.min())
A['gk']=[AR.kind.get(r,'')=='重賞' for r in A.rid]
A['gk2']=A.gk&(A.date.astype(str)>='2023-04-30')
OPT=dict(st='st2',gr=os.environ.get('GRFLAG','gk'))
print('重賞フラグ',OPT['gr'])
A4=A[A.date.astype(str)>='2023-01-02']
hist={}
for k,g in A4[A4[OPT['st']]].sort_values(['date','rid']).groupby('key'):
    fin=g.finish.values.astype(float); ok=(g.status.values=='finished')&np.isfinite(fin)
    hist[k]=(g.date.values,fin,ok,np.where(ok,(fin-1)/np.maximum(g.n.values-1,1),np.nan),g[OPT['gr']].values)
NAN=[np.nan]*7
def gfeat4(key,D):
    h=hist.get(key)
    if h is None: return NAN
    d,fin,ok,nf,gr=h; j=np.searchsorted(d,D)
    d,fin,ok,nf,gr=d[:j],fin[:j],ok[:j],nf[:j],gr[:j]
    nP=len(d); fi=np.where(ok)[0]
    if len(fi)==0: return NAN
    l5=fi[-5:]; last=fi[-1]
    return [float(np.mean(nf[l5])),float(np.mean(fin[l5]==1)),float(np.sum(fin[ok]==1))/nP,float(fin[last]),max(0,(pd.Timestamp(D)-pd.Timestamp(d[last])).days),int(gr.sum()),nP]
# 学習プール: 2023年以降の重賞で 4歳以上の出走（3歳以下を含む重賞の4歳以上も含む）、完走のみ
P=A4[A4[OPT['st']] & A4[OPT['gr']] & (A4.age>=4)].copy()
P['X']=[gfeat4(k,str(d)) for k,d in zip(P.key,P.date.astype(str))]
P['fin_ok']=(P.status=='finished')&np.isfinite(P.finish.astype(float))
P['y']=(P.finish.astype(float)<=3).astype(float)
P['comp']=[np.isfinite(x).all() for x in P.X]
P['d']=P.date.astype(str)
def wf4(pool_from):
    out={}
    for rid in GX:
        D=str(RR.date[rid])
        if D<'2023-01-02': continue
        tr=P[(P.d>=pool_from)&(P.d<D)&P.fin_ok&P.comp]
        if len(tr)<40: continue
        mu,sd,b=fit_logit(np.vstack(tr.X.values),tr.y.values)
        Xt=np.array([gfeat4(k,D) for k in grp[rid].key],float)
        out[rid]=b[0]+((Xt-mu)/sd)@b[1:]
    return out
WF4a=wf4('2023-01-02'); WF4b=wf4('2023-04-30')
# 既存 CSV との特徴一致（診断のみ。既存値は使わない）
E=pd.read_csv('/workspace/banma_age4_graded_analysis/graded_walkforward_predictions.csv')
E['rid']=[c.split(':')[0].replace('-','')+'-R%02d'%int(c.split(':')[2]) for c in E.canonical_id]
nk=lambda s: unicodedata.normalize('NFKC',str(s)).replace(' ','').replace('\u3000','')
FEAT=['last5_mean_norm_finish','last5_win_rate','career_win_rate_before','last_start_finish','days_since_last','prior_graded_count','n_prior_starts']
nm={(r,int(u)):nk(n) for r,u,n in zip(A.rid,A.umaban,A.name)}
ck=[]
for rid in GX:
    e=E[E.rid==rid]
    if not len(e): continue
    em={nk(n):r for n,r in zip(e.name,e.itertuples())}; D=str(RR.date[rid])
    for j,u in enumerate(grp[rid].umaban.values):
        r=em.get(nm.get((rid,int(u))))
        if r is None: continue
        x=gfeat4(grp[rid].key.values[j],D)
        d=dict(rid=rid,u=int(u),fitted=bool(r.model_fitted),lex=np.log(r.p_top3_model/(1-r.p_top3_model)) if r.model_fitted else np.nan,
               l4a=WF4a[rid][j] if rid in WF4a else np.nan,l4b=WF4b[rid][j] if rid in WF4b else np.nan)
        for k,f in enumerate(FEAT): d[f+'_e']=getattr(r,f); d[f+'_m']=x[k]
        ck.append(d)
C=pd.DataFrame(ck); C.to_csv(f'{OUT}/s8b_logit_feat_check_'+OPT['gr']+'.csv',index=False,encoding='utf-8-sig')
for f in FEAT:
    ok=C[f+'_e'].notna()&np.isfinite(C[f+'_m'].astype(float))
    print(f,'一致%',round(float(np.isclose(C[f+'_e'][ok].astype(float),C[f+'_m'][ok].astype(float),atol=1e-6).mean()*100),1),'n',int(ok.sum()))
s=C[C.fitted]
print('既存ロジットとの相関 4a',round(s.lex.corr(s.l4a),4),'4b',round(s.lex.corr(s.l4b),4),'n',len(s))
print('学習済みレース数 既存',E[E.model_fitted].rid.nunique(),'4a',len(WF4a),'4b',len(WF4b))
def race_box(rid,var):
    g=grp[rid]; u=g.umaban.values; mem=g.mem.values.astype(bool); mi=int(np.where(mem)[0][0]) if mem.any() else None
    s=g.score.values.astype(float)
    if rid not in GX:
        if var.get('y_nolowj'): s=g.s0.values.astype(float)
        return box_str(g,topbox(u,s,mi))
    L=var['logit'].get(rid) if var.get('logit') is not None else WF.get(rid)
    base=s if var.get('base','pl')=='pl' else np.array([M1.get(rid,{}).get(int(x),np.nan) for x in u])
    if not np.isfinite(base).all(): base=s
    if L is not None and np.isfinite(L).all(): return box_str(g,topbox(u,0.5*z(base)+0.5*z(L),mi))
    fb=var.get('fallback','v4e')
    if fb=='card': return box_str(g,topbox(u,base,mi))
    if fb=='age4': return box_str(g,plbox(s+cls_delta(rid,g),mi))
    return box_str(g,topbox(u,s,mi))
VARS={'G0 v4e':{},
 'G2 基礎 M1':{'base':'m1'},
 'H1 M1＋ロジット既存手順(学習2023年1月2日〜)＋未学習は M1':{'base':'m1','logit':WF4a,'fallback':'card'},
 'H2 M1＋ロジット既存手順(学習2023年4月30日〜)＋未学習は M1':{'base':'m1','logit':WF4b,'fallback':'card'},
 'H3 H2＋2023年1〜3月は ≥4歳平場と同じ':{'base':'m1','logit':WF4b,'fallback':'age4'},
 'H4 H1＋未学習は ≥4歳平場と同じ':{'base':'m1','logit':WF4a,'fallback':'age4'},
}
def kind(rid):
    if rid not in GX: return 'Y扱い'
    return 'O_graded' if rid>='20230430' else 'O_normal扱い'
rows=[]; BX={}
for name,var in VARS.items():
    bs={rid:race_box(rid,var) for rid in T if rid in grp}; BX[name]=bs
    same={rid:bs[rid]==BR.box[rid] for rid in bs}
    r=dict(variant=name,races=len(same),same=sum(same.values()),rate=round(100*np.mean(list(same.values())),1))
    for k in ['Y扱い','O_graded','O_normal扱い']:
        v=[same[x] for x in same if kind(x)==k]; r[k]=f"{sum(v)}/{len(v)}"
    hits=0; pay=0
    for rid,b in bs.items():
        hp=[y for cc,y in pays.get(rid,[]) if '-'.join(map(str,sorted(cc)))==b]; hits+=bool(hp); pay+=sum(hp)
    r['hits_2023_2026']=hits; r['roi']=round(pay/len(bs)/6,2)
    rows.append(r); print(r,flush=True)
pd.DataFrame(rows).to_csv(f'{OUT}/s8b_graded_variants_'+OPT['gr']+'.csv',index=False,encoding='utf-8-sig')
import pickle; pickle.dump({'WF4a':WF4a,'WF4b':WF4b},open(f'{OUT}/s8b_cache_wf4_'+OPT['gr']+'.pkl','wb'))
