# -*- coding: utf-8 -*-
"""段階4 共通: ≥4歳平場に効く案の選び直し。
選択期間の点数: 2020〜2022年 = 新しい v4 スコア（horse_scores_2019_2026_v4.csv）、2023年 = 既存 H_prev_all3。評価: 2024年1月1日〜2026年12月21日 = 既存 H_prev_all3。
BOX は baseline_check.box_idx（既存と同じ。≥4歳平場は PL 確率で3頭、メムロ強制）。案は ≥4歳平場のレースだけに当て、他の層は基準のまま。
調整はすべて「s + std(s)×(調整量)」の形（PLの効用の尺度を保つため。zb＝標準化スコアで PL を作り直すと、調整0でも BOX が変わるので使わない）。
案の族:
 F1 過去成績の加点（中止の少なさ・生産牧場・馬主・騎手の4つから1〜3個の組、レース内z）× w{0.05,0.1,0.15,0.2,0.3} = 75
 F2 H2減点（h2_penalty_frozen_20270101_grokbot と同じ特徴・リッジ。≥4歳平場の選択期間の行だけで学習）lam{1,10,100}×強さ{0.1,0.25,0.5,1.0} = 12
 F3 補正持ち時計（z_time_w3・z_time_best3・z_prev_margin）: 案A 予測4〜7位で z>τ に w(z−τ) 加点、案B 上位3頭で z<τ に w(τ−z) 減点（w{0.2,0.4,0.8,1.2}×τ{−0.5,0,0.5}）、P1 全馬 w·z（w4通り） = 3×(12+12+4) = 84
合計 171 候補（＋何もしない）。レースを見送る案は入れない。"""
import sys, json, itertools, pickle, os
import numpy as np, pandas as pd
V='/workspace/banma-hyo/recovery_replay_lambda2_run2/home_workdir/banma-hyo/validations'; OUT=os.path.dirname(os.path.abspath(__file__)); SRC=V+'/baseline_backfill_2019_2022_lambda2'; DD='/workspace/banma-hyo/recovery_replay_lambda2_run2/home_workdir/banma-hyo/data_dig_lambda2/outputs'
sys.path.insert(0,f'{V}/feature29_importance_20261227')
import baseline_check as BC
BASE=['dnf','breeder','owner','jockey']
SETS=[c for k in (1,2,3) for c in itertools.combinations(BASE,k)]
F1=[('bonus','+'.join(s),w) for s in SETS for w in [0.05,0.1,0.15,0.2,0.3]]
F2=[('h2',l,s) for l in [1.0,10.0,100.0] for s in [0.1,0.25,0.5,1.0]]
TF=['z_time_w3','z_time_best3','z_prev_margin']
F3=[('timeA',f,(w,t)) for f in TF for w in [0.2,0.4,0.8,1.2] for t in [-0.5,0.0,0.5]]+[('timeB',f,(w,t)) for f in TF for w in [0.2,0.4,0.8,1.2] for t in [-0.5,0.0,0.5]]+[('timeP1',f,(w,0.0)) for f in TF for w in [0.2,0.4,0.8,1.2]]
FAMILIES={'F1_過去成績の加点':F1,'F2_H2減点':F2,'F3_補正持ち時計':F3}
ALL=F1+F2+F3
def cname(c): return f'{c[0]}|{c[1]}|{c[2]}'
def load_races():
    ex=BC.load_races(); BH=pd.read_csv(f'{V}/one_hit_vs_zero_hit_20261228/_baseline_horse_scores.csv')
    key={(r,int(u)):s for r,u,s in zip(BH.rid,BH.umaban,BH.score)}
    RD=pd.read_csv(f'{V}/missed_horse_profile_20270101/race_dataset.csv',encoding='utf-8-sig').set_index('rid')
    for rc in ex: rc['s']=np.array([key[(rc['rid'],int(u))] for u in rc['u']],float); rc['src']='existing'; rc['band']=RD.band_prerace.get(rc['rid'],'unk')
    H=pd.read_csv(f'{OUT}/horse_scores_2019_2026_v4.csv',encoding='utf-8-sig'); C=pd.read_pickle(f'{OUT}/C_horse_scores_v5mb.pkl')
    H=H.merge(C[['rid','umaban','mem']].rename(columns={'rid':'race_id'}),on=['race_id','umaban'],how='left')
    P=pd.read_pickle(f'{SRC}/A_payouts.pkl'); pays={r:[(frozenset(c),y) for c,y in zip(g.combo,g.yen)] for r,g in P.groupby('rid')}
    MM=pd.read_csv(f'{OUT}/s2_race_moisture.csv',encoding='utf-8-sig').set_index('rid')
    def band(m): return 'unk' if m!=m else ('乾<1.8' if m<1.8 else ('雨1.8-2.9' if m<3.0 else '重≥3.0'))
    rep=[]
    for rid,g in H[(H.date>='2020-01-01')&(H.date<='2022-12-31')].groupby('race_id',sort=True):
        if rid not in pays or len(g)<3 or not np.isfinite(g.score.values).all(): continue
        g=g.sort_values('umaban'); mem=g.mem.fillna(False).values.astype(bool); L=g.layer.iloc[0]
        ps=pays[rid]
        rc=dict(rid=rid,date=g.date.iloc[0],layer=L,method='age4_pl' if L=='≥4歳平場' else 'top3',u=g.umaban.values.astype(int),s=g.score.values.astype(float),
                mem=mem,mi=int(np.where(mem)[0][0]) if mem.any() else None,pays=ps,paysets=[c for c,y in ps],src='repro_v4',band=band(MM.s1_raw_dry.get(rid,np.nan)))
        rc['top3set']=frozenset().union(*rc['paysets']); rc['deadheat']=len(ps)>1
        rep.append(rc)
    return rep+ex
def zr(v):
    v=np.asarray(v,float); v=np.where(np.isnan(v),np.nanmean(v) if np.isfinite(v).any() else 0.0,v); s=v.std()
    return (v-v.mean())/s if s>1e-12 else np.zeros_like(v)
def zr_nan(v):
    v=pd.Series(np.asarray(v,float)); s=v.std(); return ((v-v.mean())/s).to_numpy() if (s==s and s>1e-12) else np.where(v.isna(),np.nan,0.0)
def features(races):
    d=pd.read_csv(f'{DD}/d_status_history_v4.csv',usecols=['rid','umaban','pre_prior_dnf_n','pre_prior_starts'])
    f=pd.read_csv(f'{DD}/f_breeder_owner_prior_v4.csv',usecols=['rid','umaban','pre_breeder_top3_rate_shrunk','pre_owner_top3_rate_shrunk'])
    g=pd.read_csv(f'{DD}/g_jockey_runner_all_v4.csv',usecols=['rid','umaban','pre_jockey_prior_top3_rate_shrunk'])
    T=d.merge(f,on=['rid','umaban'],how='outer').merge(g,on=['rid','umaban'],how='outer'); T['umaban']=T.umaban.astype(int)
    T['dnf']=-(T.pre_prior_dnf_n.fillna(0))/(T.pre_prior_starts.fillna(0)+5)
    T['breeder']=T.pre_breeder_top3_rate_shrunk; T['owner']=T.pre_owner_top3_rate_shrunk; T['jockey']=T.pre_jockey_prior_top3_rate_shrunk
    T=T.set_index(['rid','umaban'])
    a=pd.read_csv(f'{DD}/a_history_2019_2022_v2.csv',usecols=['date','horse_key','post_finish','post_time_sec'],low_memory=False); a=a[a.date.astype(str)<'2022']
    bk=pd.read_csv(f'{DD}/b_runner_prerace_attrs_2019_2026_v2.csv',usecols=['rid','umaban','horse_key']).drop_duplicates(['rid','umaban'])
    bk['umaban']=bk.umaban.astype(int); HK=bk.set_index(['rid','umaban']).horse_key
    AG={k:g.sort_values('date') for k,g in a.groupby('horse_key')}
    TM=pd.read_pickle(f'{OUT}/s4_time_raw_all.pkl'); TM['umaban']=TM.umaban.astype(int); TM=TM.drop_duplicates(['rid','umaban']).set_index(['rid','umaban'])
    for rc in races:
        rc['sd']=float(np.std(rc['s']))
        if rc['layer']!='≥4歳平場': continue
        keys=[(rc['rid'],int(u)) for u in rc['u']]
        Z={b:zr([T[b].get(k,np.nan) for k in keys]) for b in BASE}
        rc['Z']={'+'.join(s):zr(np.mean([Z[b] for b in s],axis=0)) for s in SETS}
        h=[]
        for k in keys:
            gg=AG.get(HK.get(k))
            if gg is None: h.append((0,np.nan,np.nan)); continue
            p=gg[gg.date.astype(str)<min(rc['date'],'2022-01-01')]; v=p[p.post_finish.notna()]
            h.append((len(p),(v.post_finish<=3).mean() if len(v) else np.nan,v.post_time_sec.min() if v.post_time_sec.notna().any() else np.nan))
        h=np.array(h,float); rc['H2']=np.column_stack([zr_nan(h[:,j]) for j in range(3)])
        rc['placed']=np.array([1.0 if int(u) in rc['top3set'] else 0.0 for u in rc['u']])
        s=rc['s']; rc['zb']=(s-s.mean())/rc['sd'] if rc['sd']>1e-12 else np.zeros_like(s)
        rc['T']={}
        for src,dst in [('w3','z_time_w3'),('best3','z_time_best3'),('pmargin','z_prev_margin')]:
            v=pd.Series([TM[src].get(k,np.nan) for k in keys],dtype=float)
            v=v.fillna(v.median()); v=v.fillna(0.0); raw=-v; sd=raw.std()
            rc['T'][dst]=((raw-raw.mean())/sd).to_numpy() if (sd==sd and sd>1e-9) else np.zeros(len(v))
        order=sorted(range(len(s)),key=lambda k:(-s[k],rc['u'][k])); rk=np.empty(len(s),int); rk[order]=np.arange(1,len(s)+1); rc['rank']=rk
    return races
def outcome(rc,s):
    bidx=BC.box_idx(rc,s); b,h,p,cat=BC.outcome(rc,bidx); return h,p,int(cat=='0頭絡み'),'-'.join(map(str,sorted(b)))
def h2_fit(races,idx,lam):
    X=[];y=[]
    for i in idx:
        rc=races[i]; H=rc['H2']; miss=np.isnan(H).astype(float); X.append(np.column_stack([rc['zb'],np.nan_to_num(H),miss[:,1],miss[:,2]])); y.append(rc['placed'])
    X=np.vstack(X); y=np.concatenate(y); mu=X.mean(0); sd=X.std(0)+1e-9; Xs=(X-mu)/sd; Xa=np.column_stack([np.ones(len(Xs)),Xs]); A=Xa.T@Xa
    A[np.arange(1,A.shape[0]),np.arange(1,A.shape[0])]+=lam; b=np.linalg.solve(A,Xa.T@(y-y.mean())); m=(mu,sd,b)
    return m,float(h2_delta(X,m).std())
def h2_delta(X,m):
    mu,sd,b=m; X0=X.copy(); X0[:,1:]=0.0; return ((X-mu)/sd)@b[1:]-((X0-mu)/sd)@b[1:]
def adjust(rc,c,h2m=None):
    kind,a,p=c; s=rc['s']; sd=rc['sd']
    if kind=='bonus': return s+sd*p*rc['Z'][a]
    if kind=='h2':
        m,dsd,st=h2m; H=rc['H2']; miss=np.isnan(H).astype(float); X=np.column_stack([rc['zb'],np.nan_to_num(H),miss[:,1],miss[:,2]])
        return s+sd*np.minimum(h2_delta(X,m)/dsd*st,0.0)
    z=rc['T'][a]; w,t=p
    if kind=='timeA': return s+sd*w*np.where((rc['rank']>=4)&(rc['rank']<=7),np.maximum(z-t,0.0),0.0)
    if kind=='timeB': return s-sd*w*np.where(rc['rank']<=3,np.maximum(t-z,0.0),0.0)
    if kind=='timeP1': return s+sd*w*z
def run(races,c,idx,h2m=None):
    return {i:outcome(races[i],adjust(races[i],c,h2m)) for i in idx if races[i]['layer']=='≥4歳平場'}
def agg(res,base,idx):
    n=len(idx)
    if n==0: return dict(races=0)
    h=np.array([res.get(i,base[i])[0] for i in idx]); p=np.array([res.get(i,base[i])[1] for i in idx],float); z=np.array([res.get(i,base[i])[2] for i in idx])
    ps=np.sort(p)[::-1]
    return dict(races=n,hits=int(h.sum()),hit_rate=round(h.mean()*100,2),roi=round(p.sum()/(n*600)*100,2),zero=int(z.sum()),roi_ex_top3=round((p.sum()-ps[:3].sum())/((n-3)*600)*100,2) if n>3 else None)
def composite(a,b):
    return (a['hit_rate']-b['hit_rate'])+(a['roi']-b['roi'])/10-(a['zero']-b['zero'])/a['races']*100
