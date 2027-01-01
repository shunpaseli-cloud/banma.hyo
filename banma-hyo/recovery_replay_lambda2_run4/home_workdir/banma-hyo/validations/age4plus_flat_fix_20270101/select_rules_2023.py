#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""≥4歳平場の立て直し：固定ルールの閾値を2023年（2023-01-02〜2023-12-31）だけで決める。
2024年以降の成績はこのスクリプトでは一切見ない。出力はこのフォルダのみ（既存なら停止）。"""
import sys, os, json, itertools, datetime
import numpy as np, pandas as pd
sys.path.insert(0,'/home/workdir/banma-hyo/validations/feature29_importance_20261227')
import baseline_check as BC
V='/home/workdir/banma-hyo/validations'; OUT=V+'/age4plus_flat_fix_20270101'
for f in ['frozen_rule.json','selection_grid_2023.csv']:
    if os.path.exists(f'{OUT}/{f}'): raise SystemExit('exists '+f)

races=BC.load_races(); NR=len(races)
BH=pd.read_csv(f'{V}/one_hit_vs_zero_hit_20261228/_baseline_horse_scores.csv')
key={(r,int(u)):s for r,u,s in zip(BH.rid,BH.umaban,BH.score)}
def z(s):
    sd=s.std(); return (s-s.mean())/sd if sd>1e-12 else np.zeros_like(s)
ZB=[z(np.array([key[(rc['rid'],int(u))] for u in rc['u']],float)) for rc in races]
RD=pd.read_csv(f'{V}/missed_horse_profile_20270101/race_dataset.csv',encoding='utf-8-sig')
B=pd.read_csv(f'{V}/adjusted_time_salvage_20261228/baseline_race_outcomes.csv',encoding='utf-8-sig')
assert (RD.rid.values==B.rid.values).all() and [rc['rid'] for rc in races]==list(B.rid)
moist=RD.prerace_moist.values.astype(float)
layer=B.layer.values; dates=B.date.values
A4=(layer=='≥4歳平場')
Y23=(dates<='2023-12-31')

def load_feat(path, cols):
    T=pd.read_pickle(path); m={(r,int(u)):i for i,(r,u) in enumerate(zip(T.rid,T.umaban))}
    return {c:[T[c].values.astype(float)[[m[(rc['rid'],int(u))] for u in rc['u']]] for rc in races] for c in cols}
TH=load_feat(f'{V}/adjusted_time_salvage_20270101_lambda2/_time_features_hist2019.pkl',['z_time_w3','z_time_best3'])
TO=load_feat(f'{V}/adjusted_time_salvage_20261228/_time_features.pkl',['z_time_w3','z_time_best3'])
PD_=load_feat(f'{V}/pedigree_20270101_lambda2/_pedigree_features_v2.pkl',['z_sire_t3','z_sire_win'])
H2=pd.read_csv(f'{OUT}/h2_deltas_by_window.csv.gz')
def h2map(scheme):
    d=H2[H2.scheme==scheme]
    return {lam:{(r,int(u)):v for r,u,v in zip(g.rid,g.umaban,g.delta_unit)} for lam,g in d.groupby('lam')}
H2S={'select2023':h2map('select2023'),'expanding':h2map('expanding'),'rolling_1y':h2map('rolling_1y')}
SIG=np.load(f'{V}/risk_flag_0hit_20270101_lambda2/_signals.npz')

rank=[np.empty(len(s),int) for s in ZB]
for k in range(NR):
    order=sorted(range(len(ZB[k])), key=lambda j:(-ZB[k][j], races[k]['u'][j]))
    for p,j in enumerate(order): rank[k][j]=p+1

def outcome_box(k, s):
    rc=races[k]; bidx=BC.box_idx(rc,s)
    return frozenset(int(rc['u'][j]) for j in bidx)
def settle(k, box):
    rc=races[k]
    hp=[y for c,y in rc['pays'] if c==box]
    ov=len(box & rc['top3set'])
    zero=int(ov==0 and not rc['deadheat'])
    return int(bool(hp)), float(sum(hp)), zero

BASE=[]
for k in range(NR):
    b=outcome_box(k, ZB[k]); h,p,zz=settle(k,b); BASE.append((b,h,p,600.0,zz))
assert sum(x[1] for x in BASE)==456

def comp_delta(k, comp, scheme):
    """comp: dict of component -> params. returns delta vector (z units) for race k (only ≥4歳平場 races changed)"""
    d=np.zeros(len(ZB[k]))
    if not A4[k]: return d
    if 'AT' in comp:
        p=comp['AT']
        if p['band']=='all' or (p['band']=='dry' and moist[k]<1.8):
            zt=(TH if p['ver']=='hist' else TO)[p['feat']][k]
            lift=np.maximum(0,np.nan_to_num(zt)-p['tau'])*((rank[k]>=4)&(rank[k]<=7))
            d=d+p['w']*lift
    if 'SIRE' in comp:
        p=comp['SIRE']
        d=d+p['w']*np.nan_to_num(PD_[p['feat']][k])
    if 'H2M' in comp:
        p=comp['H2M']
        mp=H2S[scheme][p['lam']]
        dd=np.array([mp[(races[k]['rid'],int(u))] for u in races[k]['u']])
        d=d+p['scale']*np.minimum(dd,0.0)
    return d

def fourth_flags(k, comp, box, s):
    """returns True if a 4th horse should be added (only ≥4歳平場)"""
    if not A4[k]: return False
    fl=[]
    if 'RISK4' in comp:
        p=comp['RISK4']; v=SIG[f"{p['ver']}|{p['feat']}|slow"][k]
        fl.append(bool(np.isfinite(v) and v>=p['thr']))
    if 'RAIN4' in comp:
        p=comp['RAIN4']; v=SIG[f"{p['ver']}|{p['feat']}|slow"][k]
        fl.append(bool(1.8<=moist[k]<3.0 and np.isfinite(v) and v>=p['thr']))
    if 'HEAVY4' in comp:
        p=comp['HEAVY4']
        fl.append(bool(np.isfinite(moist[k]) and moist[k]>=p['cut']))
    if not fl: return False
    return all(fl) if comp.get('_mode')=='AND' else any(fl)

def run(comp, scheme, idx):
    res={}
    for k in idx:
        d=comp_delta(k, comp, scheme)
        s=ZB[k]+d
        box=outcome_box(k, s) if np.any(d!=0) else BASE[k][0]
        if fourth_flags(k, comp, box, s):
            rc=races[k]
            outside=[j for j in range(len(s)) if int(rc['u'][j]) not in box]
            j=max(outside, key=lambda j:(s[j], -rc['u'][j]))
            box4=box|{int(rc['u'][j])}
            pay=sum(y for c,y in rc['pays'] if c<=box4)
            zero=int(len(box4 & rc['top3set'])==0 and not rc['deadheat'])
            res[k]=(box4,int(pay>0),float(pay),2400.0,zero,int(rc['u'][j]))
        else:
            if np.any(d!=0):
                h,p,zz=settle(k,box); res[k]=(box,h,p,600.0,zz,None)
            else:
                b,h,p,st,zz=BASE[k]; res[k]=(b,h,p,st,zz,None)
    return res

def metr(res, idx, mask=None):
    ks=[k for k in idx if mask is None or mask[k]]
    x=np.array([[res[k][1],res[k][2],res[k][3],res[k][4]] for k in ks],float)
    n=len(ks); st=x[:,2].sum(); pay=x[:,1].sum()
    o=np.argsort(-x[:,1])[:3]
    return dict(races=n,hits=int(x[:,0].sum()),stake=int(st),payout=int(pay),roi=round(pay/st*100,2) if st else None,
                zero=int(x[:,3].sum()),roi_ex_top3=round((pay-x[o,1].sum())/(st-x[o,2].sum())*100,2) if n>3 else None,
                added4=int(sum(res[k][5] is not None for k in ks)))

idx23=np.where(Y23)[0]
sel23=A4 & Y23
base23=metr({k:(BASE[k][0],)+BASE[k][1:] +(None,) for k in range(NR)}, idx23, sel23)
print('baseline 2023 ≥4歳平場', base23)

# ---------- grids ----------
def q_thr(sigkey, qs, mask):
    v=SIG[sigkey][mask]; v=v[np.isfinite(v)]
    return {q: float(np.quantile(v,1-q)) for q in qs}
G={}
G['AT']=[dict(ver=ver,feat=f,band=b,w=w,tau=t) for ver in ['hist','orig'] for f in ['z_time_w3','z_time_best3'] for b in ['dry','all']
         for w in [0.1,0.2,0.3,0.5,0.8,1.2] for t in [-0.5,0.0,0.5,1.0]]
G['SIRE']=[dict(feat=f,w=w) for f in ['z_sire_t3','z_sire_win'] for w in [-0.3,-0.2,-0.1,-0.05,0.05,0.1,0.2,0.3,0.5]]
G['H2M']=[dict(lam=l,scale=s) for l in [1.0,10.0,100.0] for s in [0.1,0.25,0.5,1.0]]
QS=[0.05,0.1,0.15,0.2,0.3,0.4]
risk=[]
for ver in ['hist','orig']:
    for f in ['z_time_w3','z_time_best3']:
        th=q_thr(f'{ver}|{f}|slow', QS, sel23)
        for q in QS: risk.append(dict(ver=ver,feat=f,q=q,thr=th[q]))
G['RISK4']=risk
rain=[]
for ver in ['hist','orig']:
    for f in ['z_time_w3','z_time_best3']:
        th=q_thr(f'{ver}|{f}|slow', QS, sel23 & (moist>=1.8) & (moist<3.0))
        for q in QS: rain.append(dict(ver=ver,feat=f,q=q,thr=th[q]))
G['RAIN4']=rain
G['HEAVY4']=[dict(cut=c) for c in [2.5,2.7,3.0,3.3]]

rows=[]
def eval23(name, comp):
    res=run(comp,'select2023',idx23)
    m=metr(res, idx23, sel23)
    rows.append(dict(rule=name, comp=json.dumps({k:v for k,v in comp.items()},ensure_ascii=False,sort_keys=True), **m))
    return m

single={}
for c,grid in G.items():
    best=None
    for p in grid:
        m=eval23(c, {c:p})
        # 選択基準: 2023年 ≥4歳平場 の回収率最大。同点は的中数、次に上位3R除外回収率
        kk=(m['roi'], m['hits'], m['roi_ex_top3'])
        if best is None or kk>best[0]: best=(kk,p,m)
    single[c]=best
    print(c, best[1], best[2], flush=True)

# 組み合わせ（2〜3個）。各要素は単独で2023年に選ばれた設定を固定して使う。
combos={}
names=list(G.keys())
for r in [2,3]:
    for cs in itertools.combinations(names, r):
        comp={c:single[c][1] for c in cs}
        nm='+'.join(cs)
        m=eval23(nm, comp); combos[nm]=(comp,m)
        if sum(c.endswith('4') for c in cs)>=2:
            comp2=dict(comp); comp2['_mode']='AND'
            m2=eval23(nm+'[AND]', comp2); combos[nm+'[AND]']=(comp2,m2)
for nm,(comp,m) in combos.items(): print(nm, m)

G_df=pd.DataFrame(rows); G_df.to_csv(f'{OUT}/selection_grid_2023.csv',index=False,encoding='utf-8-sig')
frozen=dict(
    created_at_jst=datetime.datetime.now().strftime('%Y-%m-%d %H:%M JST'),
    selection_period='2023-01-02〜2023-12-31（H2Mのみ、2023前半で学習した補正を2023後半で評価）',
    selection_target='≥4歳平場のみ',
    criterion='2023年の≥4歳平場の回収率（払戻合計/賭け金合計、4頭BOXは2,400円）最大。同点は的中数、次に上位3R除外回収率。基準を上回らなくても最良の設定を固定する',
    baseline_2023_age4flat=base23,
    moisture='発走前水分（前日予測など。race_dataset.csv の prerace_moist）',
    components={c:dict(params=single[c][1], metrics_2023=single[c][2]) for c in single},
    combinations={nm:dict(components=comp, metrics_2023=m) for nm,(comp,m) in combos.items()},
    notes=dict(
        AT='≥4歳平場で、モデル4〜7位かつ補正持ち時計z>tau の馬に w×(z−tau) を加点（レース内z単位）。band=dry は発走前水分<1.8%のみ',
        SIRE='≥4歳平場の全馬に w×父の特徴量（レース内z）を加点',
        H2M='≥4歳平場で、H2（2019〜2021年走歴）補正のうち負の補正だけを scale 倍して足す。前向きは拡大型/移動窓それぞれの学習窓の補正を使う',
        RISK4='≥4歳平場で slow（本番BOX3頭の補正持ち時計zの平均の符号反転）≥閾値なら、BOX外で（変更後スコアの）最上位馬を足して4頭BOX',
        RAIN4='≥4歳平場かつ発走前水分1.8%以上3.0%未満で slow≥閾値なら4頭BOX',
        HEAVY4='≥4歳平場かつ発走前水分≥cut なら4頭BOX',
        combo='スコア補正は足し合わせる。4頭目ルールが複数あるときは既定でOR（どれか成立で追加）、[AND] は全部成立で追加',
        rain_model='「重馬場では常に雨モデル」は≤3歳のBOXしか変えないため、≥4歳平場には適用できない（対象外）'))
with open(f'{OUT}/frozen_rule.json','x',encoding='utf-8') as f: json.dump(frozen,f,ensure_ascii=False,indent=1)
print('frozen saved')
