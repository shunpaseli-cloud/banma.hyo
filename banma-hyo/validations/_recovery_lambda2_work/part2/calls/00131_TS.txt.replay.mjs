"use strict";
(async () => {
    const { shell, writeFile } = globalThis.__stub;
    const O = "/home/workdir/banma-hyo/validations/baseline_backfill_2019_2022_lambda2";
    const common = `# -*- coding: utf-8 -*-
"""段階E・F 共通: 2020〜2022年は再現スコア（C_horse_scores_v4）、2023年1月2日〜2026年12月21日は既存の基準 H_prev_all3（_baseline_horse_scores.csv）。
BOXは baseline_check.box_idx（既存と同じ）。加点は ≤3歳レースだけ s + std(s)·w·z。H2減点は h2_penalty_frozen_20270101_grokbot と同じ式。"""
import sys, json, itertools
import numpy as np, pandas as pd
V='/home/workdir/banma-hyo/validations'; OUT=V+'/baseline_backfill_2019_2022_lambda2'; DD='/home/workdir/banma-hyo/data_dig_lambda2/outputs'
sys.path.insert(0,f'{V}/feature29_importance_20261227')
import baseline_check as BC
BASE=['dnf','breeder','owner','jockey']
SETS=[c for k in (1,2,3) for c in itertools.combinations(BASE,k)]
WGRID=[0.05,0.1,0.15,0.2,0.3]
R0=[('+'.join(s),w) for s in SETS for w in WGRID]                       # 前回と同じ70候補
R1=[(k,w) for k,w in R0 if k in ('breeder','owner','breeder+owner')]    # 生産牧場・馬主 15
R2=[(k,w) for k,w in R0 if k=='dnf']                                    # 中止の少なさ 5
H2L=[1.0,10.0,100.0]; H2S=[0.1,0.25,0.5,1.0]; R3=[(l,s) for l in H2L for s in H2S]   # H2減点 12
def load_races():
    ex=BC.load_races(); BH=pd.read_csv(f'{V}/one_hit_vs_zero_hit_20261228/_baseline_horse_scores.csv')
    key={(r,int(u)):s for r,u,s in zip(BH.rid,BH.umaban,BH.score)}
    for rc in ex: rc['s']=np.array([key[(rc['rid'],int(u))] for u in rc['u']],float); rc['src']='existing'
    S=pd.read_pickle(f'{OUT}/C_horse_scores_v4.pkl'); RL=pd.read_csv(f'{OUT}/D2_race_level.csv',encoding='utf-8-sig').set_index('rid')
    rep=[]
    for rid,g in S[(S.date>='2020-01-01')&(S.date<='2022-12-31')].groupby('rid',sort=True):
        if rid not in RL.index: continue
        r=RL.loc[rid]; g=g.sort_values('umaban'); mem=g.mem.values.astype(bool)
        pays=[(frozenset(c),y) for c,y in json.loads(r.pays)]
        rc=dict(rid=rid,date=r.date,layer=r.layer,method='age4_pl' if r.layer=='≥4歳平場' else 'top3',u=g.umaban.values.astype(int),s=g.score.values.astype(float),
                mem=mem,mi=int(np.where(mem)[0][0]) if mem.any() else None,pays=pays,paysets=[c for c,y in pays],src='repro',band=r.band_prerace)
        rc['top3set']=frozenset().union(*rc['paysets']); rc['deadheat']=len(pays)>1
        rep.append(rc)
    RD=pd.read_csv(f'{V}/missed_horse_profile_20270101/race_dataset.csv',encoding='utf-8-sig').set_index('rid')
    for rc in ex: rc['band']=RD.band_prerace.get(rc['rid'],'unk')
    return rep+ex
def features(races):
    d=pd.read_csv(f'{DD}/d_status_history_v4.csv',usecols=['rid','umaban','pre_prior_dnf_n','pre_prior_starts'])
    f=pd.read_csv(f'{DD}/f_breeder_owner_prior_v4.csv',usecols=['rid','umaban','pre_breeder_top3_rate_shrunk','pre_owner_top3_rate_shrunk'])
    g=pd.read_csv(f'{DD}/g_jockey_runner_all_v4.csv',usecols=['rid','umaban','pre_jockey_prior_top3_rate_shrunk'])
    T=d.merge(f,on=['rid','umaban'],how='outer').merge(g,on=['rid','umaban'],how='outer'); T['umaban']=T.umaban.astype(int)
    T['dnf']=-(T.pre_prior_dnf_n.fillna(0))/(T.pre_prior_starts.fillna(0)+5)
    T['breeder']=T.pre_breeder_top3_rate_shrunk; T['owner']=T.pre_owner_top3_rate_shrunk; T['jockey']=T.pre_jockey_prior_top3_rate_shrunk
    T=T.set_index(['rid','umaban'])
    a=pd.read_csv(f'{DD}/a_history_2019_2022_v2.csv',usecols=['date','horse_key','post_finish','post_time_sec'],low_memory=False)
    a=a[a.date.astype(str)<'2022']
    bk=pd.read_csv(f'{DD}/b_runner_prerace_attrs_2019_2026_v2.csv',usecols=['rid','umaban','horse_key']).drop_duplicates(['rid','umaban'])
    bk['umaban']=bk.umaban.astype(int); HK=bk.set_index(['rid','umaban']).horse_key
    AG={k:g.sort_values('date') for k,g in a.groupby('horse_key')}
    def zr(v):
        v=np.asarray(v,float); v=np.where(np.isnan(v),np.nanmean(v) if np.isfinite(v).any() else 0.0,v); s=v.std()
        return (v-v.mean())/s if s>1e-12 else np.zeros_like(v)
    def zr_nan(v):  # H2: pandas std ddof=1、欠損はNaNのまま
        v=pd.Series(np.asarray(v,float)); s=v.std(); return ((v-v.mean())/s).to_numpy() if (s==s and s>1e-12) else np.where(v.isna(),np.nan,0.0)
    for rc in races:
        keys=[(rc['rid'],int(u)) for u in rc['u']]
        Z={b:zr([T[b].get(k,np.nan) for k in keys]) for b in BASE}
        rc['Z']={}
        for s in SETS:
            m=np.mean([Z[b] for b in s],axis=0); rc['Z']['+'.join(s)]=zr(m)
        # H2（2019〜2021年走歴、発走日より前 かつ 2022年1月1日より前）
        h=[]
        for k in keys:
            g=AG.get(HK.get(k))
            if g is None: h.append((0,np.nan,np.nan)); continue
            p=g[g.date.astype(str)<min(rc['date'],'2022-01-01')]; v=p[p.post_finish.notna()]
            h.append((len(p),(v.post_finish<=3).mean() if len(v) else np.nan,v.post_time_sec.min() if v.post_time_sec.notna().any() else np.nan))
        h=np.array(h,float); rc['H2']=np.column_stack([zr_nan(h[:,j]) for j in range(3)])
        fin={int(u):f for u,f in zip(rc['u'],rc.get('finish',[np.nan]*len(rc['u'])))}
        rc['placed']=np.array([1.0 if int(u) in rc['top3set'] else 0.0 for u in rc['u']])
        s=rc['s']; sd=s.std(); rc['zb']=(s-s.mean())/sd if sd>1e-12 else np.zeros_like(s)
    return races
def outcome(rc,s):
    bidx=BC.box_idx(rc,s); b,h,p,cat=BC.outcome(rc,bidx); return h,p,int(cat=='0頭絡み'),'-'.join(map(str,sorted(b)))
def run_bonus(races,key,w,mask):
    out={}
    for i in np.where(mask)[0]:
        rc=races[i]
        if rc['layer']!='≤3歳': continue
        s=rc['s']+rc['s'].std()*w*rc['Z'][key]; out[i]=outcome(rc,s)
    return out
def h2_design(races,idx):
    X=[];y=[];L=[];zb=[]
    for i in idx:
        rc=races[i]; H=rc['H2']; miss=np.isnan(H).astype(float); X.append(np.column_stack([rc['zb'],np.nan_to_num(H),miss[:,1],miss[:,2]])); y.append(rc['placed']); L+= [rc['layer']]*len(rc['u'])
    return np.vstack(X),np.concatenate(y),np.array(L)
def h2_fit(races,idx,lam):
    X,y,L=h2_design(races,idx); models={}
    for lay in ['≤3歳','≥4歳平場','重賞']:
        tr=(L==lay)
        if lay=='重賞' and tr.sum()<300: tr=np.isin(L,['≥4歳平場','重賞'])
        Xt=X[tr]; mu=Xt.mean(0); sd=Xt.std(0)+1e-9; Xs=(Xt-mu)/sd; Xa=np.column_stack([np.ones(len(Xs)),Xs]); A=Xa.T@Xa
        A[np.arange(1,A.shape[0]),np.arange(1,A.shape[0])]+=lam; b=np.linalg.solve(A,Xa.T@(y[tr]-y[tr].mean())); models[lay]=(mu,sd,b)
    # 学習行の delta の標準偏差
    d=h2_delta_rows(X,L,models); return models,float(d.std())
def h2_delta_rows(X,L,models):
    d=np.zeros(len(X))
    for lay,(mu,sd,b) in models.items():
        t=L==lay
        if not t.any(): continue
        X0=X[t].copy(); X0[:,1:]=0.0
        d[t]=((X[t]-mu)/sd)@b[1:]-((X0-mu)/sd)@b[1:]
    return d
def run_h2(races,models,dsd,s_,mask):
    out={}
    for i in np.where(mask)[0]:
        rc=races[i]; H=rc['H2']; miss=np.isnan(H).astype(float); X=np.column_stack([rc['zb'],np.nan_to_num(H),miss[:,1],miss[:,2]])
        d=h2_delta_rows(X,np.array([rc['layer']]*len(X)),models)
        adj=rc['zb']+np.minimum(d/dsd*s_,0.0); out[i]=outcome(rc,adj)
    return out
def agg(races,res,base,idx):
    n=len(idx)
    if n==0: return dict(races=0)
    h=np.array([res.get(i,base[i])[0] for i in idx]); p=np.array([res.get(i,base[i])[1] for i in idx],float); z=np.array([res.get(i,base[i])[2] for i in idx])
    ps=np.sort(p)[::-1]
    return dict(races=n,hits=int(h.sum()),hit_rate=round(h.mean()*100,2),roi=round(p.sum()/(n*600)*100,2),zero=int(z.sum()),roi_ex_top3=round((p.sum()-ps[:3].sum())/((n-3)*600)*100,2) if n>3 else None)
def composite(races,res,base,idx):
    a=agg(races,res,base,idx); b=agg(races,{},base,idx)
    if a['races']==0: return -1e9
    return (a['hit_rate']-b['hit_rate'])+(a['roi']-b['roi'])/10-(a['zero']-b['zero'])/a['races']*100
`;
    const sel = `#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""段階E: 2020年1月1日〜2023年12月31日（2019年は助走として除く）だけで選び直し、frozen_rule_2019_2023.json に保存する。
このスクリプトは2024年以降の成績を計算しない。感度として「2020〜2022年だけ（再現スコアのみ）」の選択も一緒に固定する。"""
import os, sys, json, pickle, datetime
sys.path.insert(0,os.path.dirname(os.path.abspath(__file__)))
from common_ef import *
p=f'{OUT}/frozen_rule_2019_2023.json'
if os.path.exists(p): raise SystemExit('frozen_rule_2019_2023.json は既にある')
races=load_races()
if os.path.exists(f'{OUT}/E_races_feat.pkl'): races=pickle.load(open(f'{OUT}/E_races_feat.pkl','rb'))
else: races=features(races); pickle.dump(races,open(f'{OUT}/E_races_feat.pkl','wb'))
dates=np.array([rc['date'] for rc in races]); layer=np.array([rc['layer'] for rc in races])
base=[outcome(rc,rc['s']) for rc in races]
ev=(dates>='2024-01-01')&(dates<='2026-12-21')
assert sum(base[i][0] for i in range(len(races)) if dates[i]>='2023-01-02')==456, '既存基準の再現に失敗'
SEL={'main_2020_2023':(dates>='2020-01-01')&(dates<='2023-12-31'),'sens_2020_2022':(dates>='2020-01-01')&(dates<='2022-12-31')}
grid=[]; chosen={}
for sn,sm in SEL.items():
    le3=np.where(sm&(layer=='≤3歳'))[0]; alli=np.where(sm)[0]
    cache={}
    for k,w in R0: cache[(k,w)]=run_bonus(races,k,w,sm)
    for rule,cands in [('R0_前回と同じ70候補',R0),('R1_生産牧場・馬主',R1),('R2_中止の少なさ',R2)]:
        best=None
        for k,w in cands:
            c=composite(races,cache[(k,w)],base,le3); a=agg(races,cache[(k,w)],base,le3)
            grid.append(dict(selection=sn,rule=rule,cand=f'{k}|{w}',composite=round(c,4),**a))
            key=(round(c,9),-w)
            if best is None or key>best[0]: best=(key,dict(feature_set=k,w=w,metrics_sel_le3=a))
        chosen[(sn,rule)]=best[1] if best[0][0]>0 else None
    best=None
    for lam,s_ in R3:
        models,dsd=h2_fit(races,alli,lam); res=run_h2(races,models,dsd,s_,sm)
        c=composite(races,res,base,alli); a=agg(races,res,base,alli)
        grid.append(dict(selection=sn,rule='R3_H2減点',cand=f'lam{lam}|s{s_}',composite=round(c,4),**a))
        key=(round(c,9),-s_,-lam)
        if best is None or key>best[0]: best=(key,dict(lam=lam,strength=s_,delta_sd=dsd,models={L:[m[0].tolist(),m[1].tolist(),m[2].tolist()] for L,m in models.items()},metrics_sel_all=a))
    chosen[(sn,'R3_H2減点')]=best[1] if best[0][0]>0 else None
pd.DataFrame(grid).to_csv(f'{OUT}/E_selection_grid.csv',index=False,encoding='utf-8-sig')
base_sel={sn:dict(le3=agg(races,{},base,np.where(sm&(layer=='≤3歳'))[0]),all=agg(races,{},base,np.where(sm)[0])) for sn,sm in SEL.items()}
rule=dict(saved_at_jst=datetime.datetime.now().strftime('%Y-%m-%d %H:%M:%S JST'),
  selection_main='2020年1月1日〜2023年12月31日（2020〜2022年=再現スコア、2023年=既存 H_prev_all3）。2019年は助走として除外',
  selection_sensitivity='2020年1月1日〜2022年12月31日（再現スコアのみ）',
  criterion='複合基準（的中率差pt + 回収率差pt/10 − 0頭絡み率差pt）最大。加点3案は≤3歳レース、H2は全レースで計算。同点は小さい重み/強さ/lam。すべて0以下なら「何もしない」',
  candidates=dict(R0=len(R0),R1=len(R1),R2=len(R2),R3=len(R3),total_evaluated=len(R0)+len(R3),note='R1・R2 は R0 の部分集合（別々に選ぶ）。R3 は lam×強さ。合計の重複なし候補数は82'),
  bonus_application='≤3歳レースの出走馬に std(スコア)×w×z を加えてBOXを作り直す（前回 age3_prior_bonus_frozen_20270101_lambda2 と同じ）',
  h2_definition='history2019_ability_test_20270101/build_features.py の h19_starts・h19_top3_rate・h19_best_time（2019〜2021年走歴）。ここでは発走日より前かつ2022年1月1日より前の走歴だけで作る（2023年以降は元の定義と同じ値）。式は h2_penalty_frozen_20270101_grokbot/frozen_rule.json と同じ: 層ごとのリッジで3着内を学習、delta=予測(全特徴)−予測(H2=0)、adj=zb+min(delta/学習行のdelta標準偏差×強さ,0)',
  baseline_selection=base_sel,
  chosen={f'{sn}|{r}':v for (sn,r),v in chosen.items()},
  evaluation='2024年1月1日〜2026年12月21日を既存 H_prev_all3 に当てて1回だけ（evaluate_once_ef.py）。評価には main_2020_2023 の選択を使い、sens_2020_2022 は参考として並べる')
json.dump(rule,open(p,'w'),ensure_ascii=False,indent=1,default=float)
print(json.dumps({k:(None if v is None else {kk:vv for kk,vv in v.items() if kk!='models'}) for k,v in rule['chosen'].items()},ensure_ascii=False,indent=1,default=float))
print(rule['saved_at_jst'])
`;
    await writeFile({ path: O + "/common_ef.py", contents: common });
    await writeFile({ path: O + "/E_select_freeze.py", contents: sel });
    const r = await shell({ command: `cd ${O} && PYTHONDONTWRITEBYTECODE=1 nohup python3 E_select_freeze.py > E_select_freeze.log 2>&1 & sleep 700; tail -60 ${O}/E_select_freeze.log`, block_until_ms: 780000 });
    console.log(r.stdout.slice(-6000));
})().catch(e => { console.error("CELLERR", e && e.message); });
