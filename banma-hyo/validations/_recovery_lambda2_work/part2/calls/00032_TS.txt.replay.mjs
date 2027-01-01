"use strict";
(async () => {
    const { writeFile } = globalThis.__stub;
    const py = `#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""0頭絡み危険レースの目印（補正持ち時計）検証。BOXは入れ替えない。入力は読み取り専用、出力は本フォルダのみ。
目印（レース単位、発走前のみ）:
  slow : 上位3頭（本番BOX）の補正持ち時計zの平均を符号反転（大きいほどBOXが遅い）      … 片側・上位3頭の遅さ
  fast : BOX外でスコア上位4頭（=4〜7位）のz最大値（大きいほど速い穴候補がいる）      … 片側・4〜7位の速さ
  gap  : fast − BOX平均z（差の大きさ）                                                … 両方（連続）
  and  : slow と fast の両方が閾値以上                                                  … 両方（AND）
特徴量 z は adjusted_time_salvage_20270101_lambda2 の _time_features_hist2019.pkl（2019〜2022年走歴で補った版、前向き係数）
を主、_time_features.pkl（補わない版）を副として使う。z_time_w3 と z_time_best3 を候補にする。
対応: skip（見送り0円）/ box4（BOX外スコア最上位=4位を加えた4頭BOX 24点2,400円）/ box4_r5（5位を加えた4頭BOX、指示の字義どおり）/ half（300円）。
閾値: 学習期間の目印値の分位点（上位5/10/15/20/30/40%が立つ値）。and は slow・fast それぞれ上位 20/30/40/50%。
選択基準: 学習期間の回収率（払戻合計/賭け金合計）最大。立つレースが学習期間の3%未満または30R未満の閾値は除外。基準を上回らなければ「目印なし」。
"""
import json, numpy as np, pandas as pd, itertools
V='/home/workdir/banma-hyo/validations'
OUT=f'{V}/risk_flag_0hit_20270101_lambda2'
PRE=f'{V}/adjusted_time_salvage_20270101_lambda2'
B=pd.read_csv(f'{V}/adjusted_time_salvage_20261228/baseline_race_outcomes.csv',encoding='utf-8-sig')
RD=pd.read_csv(f'{V}/missed_horse_profile_20270101/race_dataset.csv',encoding='utf-8-sig')
assert (RD.rid.values==B.rid.values).all()
B['band_pre']=RD.band_prerace.values
B['pays']=RD.pays.map(lambda s:[(frozenset(int(x) for x in c),float(y)) for c,y in json.loads(s)])
B['top3set']=RD.top3set.map(lambda s:frozenset(json.loads(s)))
B['boxset']=B.box.map(lambda s:frozenset(int(x) for x in s.split('-')))
# 基準の再計算
h=np.array([int(any(c==b for c,y in p)) for b,p in zip(B.boxset,B.pays)]); assert (h==B.hit.values).all()
FE={}
for ver,path in [('hist',f'{PRE}/_time_features_hist2019.pkl'),('orig',f'{V}/adjusted_time_salvage_20261228/_time_features.pkl')]:
    FE[ver]=pd.read_pickle(path)[['rid','umaban','score','z_time_w3','z_time_best3']]
T=FE['hist']
grp={rid:g for rid,g in T.groupby('rid',sort=False)}
add4=[];add5=[]; sig={}
for ver in FE:
    G={rid:g for rid,g in FE[ver].groupby('rid',sort=False)}
    for f in ['z_time_w3','z_time_best3']:
        sl=[];fa=[]
        for rid,box in zip(B.rid,B.boxset):
            g=G[rid]; inb=g.umaban.astype(int).isin(box).values
            out=g[~inb].sort_values(['score','umaban'],ascending=[False,True])
            zb=g[f].values[inb]; zo=out[f].values[:4]
            sl.append(-float(np.mean(zb))); fa.append(float(np.max(zo)) if len(zo) else np.nan)
            if ver=='hist' and f=='z_time_w3':
                u=out.umaban.astype(int).values; add4.append(int(u[0]) if len(u)>0 else None); add5.append(int(u[1]) if len(u)>1 else None)
        sl=np.array(sl); fa=np.array(fa)
        sig[(ver,f,'slow')]=sl; sig[(ver,f,'fast')]=fa; sig[(ver,f,'gap')]=fa+sl
B['add4']=add4; B['add5']=add5
def box4_outcome(i,extra):
    if extra is None: return B.hit.values[i],B.pay.values[i],600.0
    b4=B.boxset.values[i]|{extra}
    pay=sum(y for c,y in B.pays.values[i] if c<=b4)
    return int(pay>0),pay,2400.0
# 各対応のレース別 (hit, pay, stake, zero)
N=len(B)
ACT={}
base=np.c_[B.hit.values,B.pay.values.astype(float),np.full(N,600.0),B.zero.values]
ACT['skip']=np.c_[np.zeros(N),np.zeros(N),np.zeros(N),np.zeros(N)]
ACT['half']=np.c_[B.hit.values,B.pay.values/2,np.full(N,300.0),B.zero.values]
for nm,col in [('box4','add4'),('box4_r5','add5')]:
    rows=[]
    for i in range(N):
        hh,pp,st=box4_outcome(i,B[col].values[i])
        z4=int(len((B.boxset.values[i]|({B[col].values[i]} if B[col].values[i] else set()))&B.top3set.values[i])==0 and not hh)
        rows.append((hh,pp,st,z4))
    ACT[nm]=np.array(rows,float)
bought=lambda a:(a[:,2]>0)
def apply(flag,act):
    M=base.copy(); M[flag]=ACT[act][flag]; return M
def metr(M,m,trim=0):
    x=M[m]; b=x[:,2]>0; st=x[:,2].sum(); pay=x[:,1].sum()
    d=dict(races=int(m.sum()),bought=int(b.sum()),hits=int(x[:,0].sum()),hit_rate=round(x[:,0].sum()/b.sum()*100,2) if b.sum() else np.nan,
           stake=int(st),payout=int(pay),roi=round(pay/st*100,2) if st else np.nan,zero=int(x[:,3].sum()))
    top=np.sort(x[:,1])[::-1][:3]
    st3=st-x[np.argsort(-x[:,1])[:3],2].sum()
    d['roi_ex_top3']=round((pay-top.sum())/st3*100,2) if st3>0 else np.nan
    return d
dates=B.date.values
def per(a,b): return (dates>=a)&(dates<=b)
QS=[0.05,0.10,0.15,0.20,0.30,0.40]; QA=[0.2,0.3,0.4,0.5]
def candidates(trm):
    """学習期間マスクから閾値候補 (part, ver, feat, thr) を列挙"""
    out=[]
    for ver in FE:
        for f in ['z_time_w3','z_time_best3']:
            for part in ['slow','fast','gap']:
                v=sig[(ver,f,part)]; vt=v[trm&~np.isnan(v)]
                for q in QS: out.append((part,ver,f,('ge',float(np.quantile(vt,1-q))),q))
            vs=sig[(ver,f,'slow')][trm]; vf=sig[(ver,f,'fast')]; vf_t=vf[trm&~np.isnan(vf)]
            for qa in QA:
                for qb in QA:
                    out.append(('and',ver,f,('and',float(np.quantile(vs,1-qa)),float(np.quantile(vf_t,1-qb))),(qa,qb)))
    return out
def flag_of(c):
    part,ver,f,thr,_=c
    if part=='and':
        a=sig[(ver,f,'slow')]; b=sig[(ver,f,'fast')]
        return (a>=thr[1])&(np.nan_to_num(b,nan=-9)>=thr[2])
    v=sig[(ver,f,part)]; return np.nan_to_num(v,nan=-9)>=thr[1]
def select(trm,act,parts,vers=('hist','orig')):
    bm=metr(base,trm); best=None
    for c in candidates(trm):
        if c[0] not in parts or c[1] not in vers: continue
        fl=flag_of(c); n=int((fl&trm).sum())
        if n<max(30,0.03*trm.sum()): continue
        m=metr(apply(fl,act),trm)
        if m['roi']>bm['roi'] and (best is None or m['roi']>best[0]): best=(m['roi'],c,n)
    return best
SPLITS=[('E1_2023→2024','2023-01-01','2023-12-31','2024-01-01','2024-12-31','拡大/移動共通'),
        ('E2_2023-24→2025','2023-01-01','2024-12-31','2025-01-01','2025-12-31','拡大'),
        ('E3_2023-25→2026','2023-01-01','2025-12-31','2026-01-01','2026-12-31','拡大'),
        ('R2_2024→2025','2024-01-01','2024-12-31','2025-01-01','2025-12-31','移動(1年)'),
        ('R3_2025→2026','2025-01-01','2025-12-31','2026-01-01','2026-12-31','移動(1年)')]
SCHEMES={'拡大型':['E1_2023→2024','E2_2023-24→2025','E3_2023-25→2026'],'移動窓1年':['E1_2023→2024','R2_2024→2025','R3_2025→2026']}
PARTSETS={'slow(上位3頭の遅さ)':['slow'],'fast(4〜7位の速さ)':['fast'],'gap(差)':['gap'],'and(両方)':['and'],'全パーツから選択':['slow','fast','gap','and']}
ACTS=['skip','box4','box4_r5','half']
TEST=per('2024-01-01','2026-12-31')
print('baseline test',metr(base,TEST))
sel_log=[]; flags={}
for sn,a,b,c,d,kind in SPLITS:
    trm=per(a,b); tem=per(c,d)
    for pk,parts in PARTSETS.items():
        for act in ACTS:
            for vers_name,vers in [('hist',('hist',)),('orig',('orig',))]:
                bs=select(trm,act,parts,vers)
                fl=np.zeros(N,bool)
                if bs: fl=flag_of(bs[1])&tem
                flags[(sn,pk,act,vers_name)]=fl
                sel_log.append(dict(split=sn,kind=kind,part=pk,action=act,ver=vers_name,chosen=None if not bs else json.dumps(dict(part=bs[1][0],feat=bs[1][2],thr=bs[1][3],q=bs[1][4]),ensure_ascii=False),
                                    train_roi=None if not bs else bs[0],train_flagged=None if not bs else bs[2],test_flagged=int(fl.sum())))
    print('split',sn,flush=True)
pd.DataFrame(sel_log).to_csv(f'{OUT}/forward_selection_log.csv',index=False,encoding='utf-8-sig')
LAYERS=['≤3歳','≥4歳平場','重賞']
def slices(m0):
    yield ('通算','全体',m0)
    for L in LAYERS: yield ('層',L,m0&(B.layer.values==L))
    for bd in ['乾<1.8','雨1.8-2.9','重≥3.0','不明']: yield ('水分帯_発走前',bd,m0&(B.band_pre.values==bd))
    for y in ['2024','2025','2026']: yield ('年',y,m0&(B.year.astype(str).values==y))
rows=[]; racelevel=[]
def record(mode,scheme,pk,act,ver,fl,m0):
    M=apply(fl,act)
    for kind,s,m in slices(m0):
        x=metr(M,m); bb=metr(base,m)
        zf=int((fl&m&(B.zero.values==1)).sum()); nf=int((fl&m).sum())
        rows.append(dict(mode=mode,scheme=scheme,part=pk,action=act,ver=ver,kind=kind,slice=s,flagged=nf,flagged_zero_base=zf,
            flagged_zero_rate=round(zf/nf*100,1) if nf else np.nan,base_zero_rate=round(bb['zero']/bb['races']*100,1) if bb['races'] else np.nan,
            flagged_base_hits=int((fl&m&(B.hit.values==1)).sum()),**x,d_hits=x['hits']-bb['hits'],d_roi=round(x['roi']-bb['roi'],2) if bb['stake'] else np.nan,base_roi=bb['roi'],base_hits=bb['hits'],base_roi_ex_top3=bb['roi_ex_top3']))
for sc,sns in SCHEMES.items():
    for pk in PARTSETS:
        for act in ACTS:
            for ver in ['hist','orig']:
                fl=np.zeros(N,bool)
                for sn in sns: fl|=flags[(sn,pk,act,ver)]
                record('前向き',sc,pk,act,ver,fl,TEST)
                if pk=='全パーツから選択' and ver=='hist':
                    racelevel.append(pd.DataFrame(dict(rid=B.rid,scheme=sc,action=act,flag=fl.astype(int))))
# 事後選択: 2024〜2026年で選んで同じ期間で評価
post=[]
for pk,parts in PARTSETS.items():
    for act in ACTS:
        for ver in ['hist','orig']:
            bs=select(TEST,act,parts,(ver,)); fl=flag_of(bs[1])&TEST if bs else np.zeros(N,bool)
            record('事後選択','2024-2026で選択',pk,act,ver,fl,TEST)
            post.append(dict(part=pk,action=act,ver=ver,chosen=None if not bs else json.dumps(dict(part=bs[1][0],feat=bs[1][2],thr=bs[1][3],q=bs[1][4]),ensure_ascii=False)))
pd.DataFrame(post).to_csv(f'{OUT}/posthoc_selection.csv',index=False,encoding='utf-8-sig')
R=pd.DataFrame(rows); R.to_csv(f'{OUT}/results_all_slices.csv',index=False,encoding='utf-8-sig')
pd.concat(racelevel).to_csv(f'{OUT}/race_level_flags_forward.csv',index=False,encoding='utf-8-sig')
# 診断: 目印値の分位ごとの0頭絡み率（2024〜2026年、固定分位）
diag=[]
for (ver,f,part),v in sig.items():
    m=TEST&~np.isnan(v); q=pd.qcut(pd.Series(v[m]).rank(method='first'),10,labels=False)
    for k in range(10):
        mm=np.where(m)[0][q.values==k]
        diag.append(dict(ver=ver,feat=f,part=part,decile=k+1,races=len(mm),zero_rate=round(B.zero.values[mm].mean()*100,1),hit_rate=round(B.hit.values[mm].mean()*100,2),roi=round(B.pay.values[mm].sum()/(600*len(mm))*100,1)))
pd.DataFrame(diag).to_csv(f'{OUT}/signal_deciles_2024_2026.csv',index=False,encoding='utf-8-sig')
np.savez(f'{OUT}/_signals.npz',**{'|'.join(k):v for k,v in sig.items()},add4=np.array([x if x else -1 for x in add4]),add5=np.array([x if x else -1 for x in add5]))
print('done')
`;
    await writeFile({ path: O + "/run_risk_flag.py", contents: py });
    const r2 = await shell({ command: `cd ${O} && PYTHONDONTWRITEBYTECODE=1 nohup python3 run_risk_flag.py > run_risk_flag.log 2>&1 & sleep 60; cat ${O}/run_risk_flag.log`, block_until_ms: 120000 });
    console.log(r2.stdout);
})().catch(e => { console.error("CELLERR", e && e.message); });
