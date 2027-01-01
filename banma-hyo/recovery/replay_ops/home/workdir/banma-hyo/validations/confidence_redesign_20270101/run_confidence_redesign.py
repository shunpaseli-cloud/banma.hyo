#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""ばん馬表 自信度の作り直し（1月1日）。入力は読み取りのみ。出力はこのフォルダのみ、既存ファイルは上書きしない。
- 2020〜2022年: v4b 再現スコア / 2023年以降: 既存基準 H_prev_all3
- ラベル: BOX的中、3着内に入ったBOX馬の数(0〜3)、0頭絡み
"""
import sys, os, json, itertools, hashlib, datetime
import numpy as np, pandas as pd
from sklearn.linear_model import LogisticRegression
from sklearn.ensemble import HistGradientBoostingClassifier
from sklearn.metrics import roc_auc_score

V='/home/workdir/banma-hyo/validations'
OUT=V+'/confidence_redesign_20270101'
sys.path.insert(0, f'{V}/feature29_importance_20261227')
import baseline_check as BC
DD='/home/workdir/banma-hyo/data_dig_lambda2/outputs'
STAKE=600
LAYERS=['≤3歳','≥4歳平場','重賞']
PROT=['/home/workdir/banma-hyo/ops/work/main_ro/frontend/src/data/learned_model.json',
      '/home/workdir/banma-hyo/ops/work/main_ro/frontend/src/data/learned_model_y_signals_p9.json',
      '/home/workdir/banma-hyo/ops/work/main_ro/frontend/src/data/learned_model_rain.json']
def sha(p):
    h=hashlib.sha256()
    with open(p,'rb') as f:
        for b in iter(lambda: f.read(1<<20), b''): h.update(b)
    return h.hexdigest()
def now(): return datetime.datetime.now().strftime('%Y-%m-%d %H:%M:%S')
def dump(name, obj):
    p=os.path.join(OUT,name); assert not os.path.exists(p), p
    with open(p,'w',encoding='utf-8') as f: json.dump(obj,f,ensure_ascii=False,indent=1,default=lambda o: o.item() if hasattr(o,'item') else (sorted(o) if isinstance(o,(set,frozenset)) else str(o)))
def save_csv(name, df):
    p=os.path.join(OUT,name); assert not os.path.exists(p), p
    df.to_csv(p,index=False,encoding='utf-8-sig')
LOG=[]
def log(*a):
    s=' '.join(str(x) for x in a); print(s, flush=True); LOG.append(s)

prot_before={p:sha(p) for p in PROT}
save_csv('protected_before.csv', pd.DataFrame([dict(path=p,sha256=h) for p,h in prot_before.items()]))
log('start', now())

# ======================= データ =======================
def load():
    ex=BC.load_races(); BH=pd.read_csv(f'{V}/one_hit_vs_zero_hit_20261228/_baseline_horse_scores.csv')
    key={(r,int(u)):s for r,u,s in zip(BH.rid,BH.umaban,BH.score)}
    RD=pd.read_csv(f'{V}/missed_horse_profile_20270101/race_dataset.csv',encoding='utf-8-sig').set_index('rid')
    races=[]
    for rc in ex:
        rc=dict(rc); rc['s']=np.array([key[(rc['rid'],int(u))] for u in rc['u']],float); rc['src']='existing'
        rc['band']=RD.band_prerace.get(rc['rid'],'不明'); races.append(rc)
    S=pd.read_csv(f'{V}/moisture_backfill_2019_2022_lambda2/horse_scores_2019_2026_v4b.csv',encoding='utf-8-sig')
    C=pd.read_pickle(f'{V}/baseline_backfill_2019_2022_lambda2/C_horse_scores_v5.pkl')
    S=S.merge(C[['rid','umaban','mem','finish']].rename(columns={'rid':'race_id'}),on=['race_id','umaban'],how='left')
    RL=pd.read_csv(f'{V}/baseline_backfill_2019_2022_lambda2/D2_race_level.csv',encoding='utf-8-sig').set_index('rid')
    RB=pd.read_csv(f'{V}/moisture_backfill_2019_2022_lambda2/d4b/D3_race_level.csv',encoding='utf-8-sig').set_index('rid')
    rep=[]
    for rid,g in S[(S.date>='2020-01-01')&(S.date<='2022-12-31')].groupby('race_id',sort=True):
        if rid not in RL.index: continue
        r=RL.loc[rid]; g=g.sort_values('umaban'); mem=g.mem.values.astype(bool)
        pays=[(frozenset(c),int(y)) for c,y in json.loads(r.pays)]
        rc=dict(rid=rid,date=r.date,layer=r.layer,method='age4_pl' if r.layer=='≥4歳平場' else 'top3',u=g.umaban.values.astype(int),
                s=g.score.values.astype(float),mem=np.asarray(mem,bool),horse=g.name.values,finish=g.finish.values.astype(float),
                pays=pays,src='repro_v4b',band=RB.band_prerace.get(rid, r.band_prerace))
        rc['mi']=int(np.where(rc['mem'])[0][0]) if rc['mem'].any() else None
        rc['paysets']=[c for c,y in pays]; rc['top3set']=frozenset().union(*rc['paysets']) if pays else frozenset()
        rc['deadheat']=len(pays)>1
        rep.append(rc)
    races=rep+races
    a=pd.read_csv(f'{DD}/a_history_2019_2022_v2.csv',usecols=['date','horse_key','post_finish','post_time_sec'],low_memory=False)
    a=a[a.date.astype(str)<'2022']
    bk=pd.read_csv(f'{DD}/b_runner_prerace_attrs_2019_2026_v2.csv',usecols=['rid','umaban','horse_key','pre_career_starts']).drop_duplicates(['rid','umaban'])
    bk['umaban']=bk.umaban.astype(int); HK=bk.set_index(['rid','umaban']).horse_key
    CS=bk.set_index(['rid','umaban']).pre_career_starts.to_dict()
    AG={k:g.sort_values('date') for k,g in a.groupby('horse_key')}
    F=pd.read_pickle(f'{V}/moisture_backfill_2019_2022_lambda2/B_feat_v5mb.pkl').set_index(['rid','umaban'])
    FD={c:F[c].to_dict() for c in ['horse_prev_fin_mean','horse_starts','last5_fin_std','log_days_since','no_history','sled_weight','class_change','is_grade']}
    def zr_nan(v):
        v=pd.Series(np.asarray(v,float)); s=v.std(); return ((v-v.mean())/s).to_numpy() if (s==s and s>1e-12) else np.where(v.isna(),np.nan,0.0)
    for rc in races:
        keys=[(rc['rid'],int(u)) for u in rc['u']]
        h=[]
        for k in keys:
            g=AG.get(HK.get(k))
            if g is None: h.append((0,np.nan,np.nan)); continue
            p=g[g.date.astype(str)<min(rc['date'],'2022-01-01')]; v=p[p.post_finish.notna()]
            h.append((len(p),(v.post_finish<=3).mean() if len(v) else np.nan,v.post_time_sec.min() if v.post_time_sec.notna().any() else np.nan))
        h=np.array(h,float); rc['h2raw']=h
        rc['H2']=np.column_stack([zr_nan(h[:,j]) for j in range(3)])
        s=rc['s']; sd=s.std(); rc['zb']=(s-s.mean())/sd if sd>1e-12 else np.zeros_like(s)
        for c,dct in FD.items(): rc[c]=np.array([dct.get(k,np.nan) for k in keys],float)
        rc['pf']=rc['horse_prev_fin_mean']
        rc['career']=np.array([CS.get(k,np.nan) for k in keys],float)
        rc['year']=int(rc['date'][:4])
    return races

RULE=json.load(open(f'{V}/baseline_backfill_2019_2022_lambda2/h2_lam1_shadow/frozen_rule_lam1.json'))
def h2_adjust(rc):
    H=rc['H2']; miss=np.isnan(H).astype(float); X=np.column_stack([rc['zb'],np.nan_to_num(H),miss[:,1],miss[:,2]])
    m=RULE['models'][rc['layer']]; mu,sd,b=map(np.array,(m['x_mean'],m['x_sd'],m['coef']))
    X0=X.copy(); X0[:,1:]=0
    d=((X-mu)/sd)@b[1:]-((X0-mu)/sd)@b[1:]
    return rc['zb']+np.minimum(d/RULE['delta_sd_2023']*RULE['strength'],0.0)

def rank_order(rc):
    s=rc['s']; u=rc['u']
    o=sorted(range(len(u)), key=lambda k:(-s[k], u[k]))
    if rc['mi'] is not None: o=[rc['mi']]+[k for k in o if k!=rc['mi']]
    return o

STRATS=['base','r124','r134','r145','r12h2','h2']
def strat_box(rc, name, order):
    n=len(rc['u'])
    if name=='base': return BC.box_idx(rc, rc['s'])
    if name=='h2': return BC.box_idx(rc, h2_adjust(rc))
    if name=='r12h2':
        if n<4: return BC.box_idx(rc, rc['s'])
        cand=order[3:7]
        def q(k):
            v=rc['h2raw'][k,1]; return -1.0 if v!=v else v
        best=max(cand, key=lambda k:(q(k), -cand.index(k)))
        pick=[order[0],order[1],best]
    else:
        idx={'r124':[0,1,3],'r134':[0,2,3],'r145':[0,3,4]}[name]
        if max(idx)>=n: return BC.box_idx(rc, rc['s'])
        pick=[order[i] for i in idx]
    return tuple(sorted(pick))

def outcome(rc, bidx):
    b,h,p,cat=BC.outcome(rc,bidx)
    k=len(b & rc['top3set'])
    return h, p, int(cat=='0頭絡み'), k

def metrics(hit, pay, zero):
    n=len(hit)
    if n==0: return dict(races=0,hits=0,roi=np.nan,zero=0,roi_ex3=np.nan)
    ps=np.sort(pay)[::-1]; ex=ps[3:].sum()/((n-3)*STAKE)*100 if n>3 else np.nan
    return dict(races=int(n), hits=int(hit.sum()), roi=round(float(pay.sum()/(n*STAKE)*100),2), zero=int(zero.sum()), roi_ex3=round(float(ex),2) if ex==ex else None)

races=load()
N=len(races)
dates=np.array([rc['date'] for rc in races]); years=np.array([rc['year'] for rc in races])
layer=np.array([rc['layer'] for rc in races]); band=np.array([str(rc['band']) for rc in races])
log('races', N, pd.Series(years).value_counts().sort_index().to_dict())

HIT=np.zeros((N,len(STRATS)),int); PAY=np.zeros((N,len(STRATS))); ZERO=np.zeros((N,len(STRATS)),int); NIN=np.zeros((N,len(STRATS)),int)
BOXES=[[None]*len(STRATS) for _ in range(N)]; ORDERS=[]
for i,rc in enumerate(races):
    o=rank_order(rc); ORDERS.append(o)
    for j,st in enumerate(STRATS):
        b=strat_box(rc,st,o); h,p,z,k=outcome(rc,b)
        HIT[i,j]=h; PAY[i,j]=p; ZERO[i,j]=z; NIN[i,j]=k; BOXES[i][j]=tuple(sorted(int(rc['u'][x]) for x in b))
EV=(dates>='2024-01-01')&(dates<='2026-12-21')
TR=(years>=2020)&(years<=2023)
base_ev=metrics(HIT[EV,0],PAY[EV,0],ZERO[EV,0])
log('baseline forward', base_ev)
assert base_ev['hits']==362 and abs(base_ev['roi']-96.59)<0.01 and base_ev['zero']==532, base_ev
# 基準BOXと戦略baseの一致（v4b in_box）
log('label dist n_in forward', pd.Series(NIN[EV,0]).value_counts().sort_index().to_dict(), 'hit', int(HIT[EV,0].sum()))

# ======================= 特徴量 =======================
PERMS=list(itertools.permutations(range(3)))
def pl_set_probs(z, T, boxpos):
    p=np.exp(z/T-np.max(z/T)); p/=p.sum(); n=len(p)
    res=np.zeros(4)
    for c in itertools.combinations(range(n),3):
        t=0.0
        for a,b,cc in PERMS:
            i,j,k=c[a],c[b],c[cc]
            t+=p[i]*p[j]/max(1-p[i],1e-12)*p[k]/max(1-p[i]-p[j],1e-12)
        m=len(set(c)&boxpos)
        res[m]+=t
    return res/res.sum()
TEMPS=[0.25,0.35,0.5,0.7,1.0,1.4,2.0,3.0,4.0]
PL={T:np.zeros((N,4)) for T in TEMPS}
for i,rc in enumerate(races):
    bidx=BC.box_idx(rc, rc['s']); boxpos=set(bidx)
    for T in TEMPS: PL[T][i]=pl_set_probs(rc['zb'], T, boxpos)

def nm(v):
    v=np.asarray(v,float); return np.nan if np.all(np.isnan(v)) else float(np.nanmean(v))
rows=[]
for i,rc in enumerate(races):
    o=ORDERS[i]; s=rc['s']; n=len(s); z=rc['zb']; zs=z[o]
    bidx=list(BC.box_idx(rc, s))
    g=lambda a,b: float(zs[a]-zs[b]) if n>max(a,b) else 0.0
    p=np.exp(z-z.max()); p/=p.sum(); ent=float(-(p*np.log(p+1e-15)).sum()/np.log(n)) if n>1 else 0.0
    sled=rc['sled_weight']
    st=rc['horse_starts']; car=rc['career']
    shallow=[ (st[k]<=3) or (rc['no_history'][k]==1) or (car[k]==car[k] and car[k]<=3) for k in bidx]
    r=dict(rid=rc['rid'], date=rc['date'], year=rc['year'], layer=rc['layer'], src=rc['src'], band=str(rc['band']),
           n_field=n, gap12=g(0,1), gap13=g(0,2), gap23=g(1,2), gap34=g(2,3), gap14=g(0,3), negent=-ent,
           top3_sum=float(zs[:3].sum()), top3_var=float(np.var(zs[:3])), top3_mean=float(zs[:3].mean()),
           is_age3=int(rc['layer']=='≤3歳'), is_age4=int(rc['layer']=='≥4歳平場'), is_graded=int(rc['layer']=='重賞'),
           m_rain=int(str(rc['band']).startswith('雨')), m_heavy=int(str(rc['band']).startswith('重')), m_unk=int(str(rc['band']) not in ('乾<1.8','雨1.8-2.9','重≥3.0')),
           sled_range=float(np.nanmax(sled)-np.nanmin(sled)) if np.any(~np.isnan(sled)) else np.nan,
           sled_sd=float(np.nanstd(sled)) if np.any(~np.isnan(sled)) else np.nan,
           sled_top3_range=float(np.nanmax(sled[bidx])-np.nanmin(sled[bidx])) if np.any(~np.isnan(sled[bidx])) else np.nan,
           class_change_abs_top3=nm(np.abs(rc['class_change'][bidx])),
           top3_last5_std=nm(rc['last5_fin_std'][bidx]), top3_log_days=nm(rc['log_days_since'][bidx]),
           top3_starts_log=nm(np.log1p(st[bidx])), top3_shallow=int(sum(shallow)), top3_nohist=int(np.nansum(rc['no_history'][bidx])),
           mem=int(rc['mi'] is not None), top3_prevfin=nm(rc['pf'][bidx]))
    rows.append(r)
X=pd.DataFrame(rows)
FEATS_BASE=['n_field','gap12','gap13','gap23','gap34','gap14','negent','top3_sum','top3_var','top3_mean','is_age3','is_age4','is_graded',
            'm_rain','m_heavy','m_unk','sled_range','sled_sd','sled_top3_range','class_change_abs_top3','top3_last5_std','top3_log_days',
            'top3_starts_log','top3_shallow','top3_nohist','mem','top3_prevfin']
y_hit=HIT[:,0]; y_zero=ZERO[:,0]; y_nin=NIN[:,0]

# 温度: 学習期間で、PL的中確率の対数損失（的中）を最小化。層ごとに選ぶ版も。
def logloss(p,y):
    p=np.clip(p,1e-6,1-1e-6); return float(-np.mean(y*np.log(p)+(1-y)*np.log(1-p)))
def choose_T(mask):
    best=None
    for T in TEMPS:
        l=logloss(PL[T][mask,3], y_hit[mask])
        if best is None or l<best[0]: best=(l,T)
    return best[1]
def pl_feats(mask_train):
    Tg=choose_T(mask_train); Tl={L:choose_T(mask_train&(layer==L)) for L in LAYERS}
    P=np.zeros((N,4))
    for i in range(N): P[i]=PL[Tl[layer[i]]][i]
    return Tg, Tl, P

# ======================= 既存の自信度（比較用） =======================
BANDS=json.load(open('/home/workdir/banma-hyo/ops/work/main_ro/frontend/src/data/confidence_bands.json'))
def pf_band(v):
    if v!=v: return 'unk'
    return 'lt065' if v<0.65 else '065_070' if v<0.70 else '070_080' if v<0.80 else '080_plus'
def lookup(pf, field, moist, grade):
    pb=pf_band(pf); fb='le8' if field<=8 else 'eq9' if field==9 else 'ge10'
    mb='unk' if moist!=moist else 'dry' if moist<1.5 else 'mid' if moist<1.8 else 'wet' if moist<3.0 else 'heavy'
    gb='grade' if grade else 'normal'
    for tab,k in (('joint',f'{pb}|{fb}|{mb}|{gb}'),('coarse',f'{pb}|{fb}|{gb}'),('pf_only',pb)):
        row=BANDS[tab].get(k)
        if row and row.get('N') and row.get('confidence') is not None: return float(row['confidence'])
    return float(BANDS['baseline']['confidence'])
MOIST={'乾<1.8':1.2,'雨1.8-2.9':2.3,'重≥3.0':3.5}
approx=[]
for i,rc in enumerate(races):
    k0=int(np.argmax(rc['s'])) if rc['mi'] is None else rc['mi']
    pf=rc['pf'][k0]; pfv=0.5 if pf!=pf else pf
    c=lookup(pfv, len(rc['u']), MOIST.get(str(rc['band']),np.nan), rc['layer']=='重賞')
    rec = rc['mem'].any() or pfv>=0.65
    if not rec: c=min(c,0.25)
    if rc['mem'].any(): c=min(0.95,c+0.05)
    approx.append(c)
X['approx_conf']=approx
def pct_rank_ref(ref, x):
    ref=np.sort(np.asarray(ref,float)); return np.searchsorted(ref, x, side='right')/max(len(ref),1)

# ======================= モデル =======================
def design(P):
    D=X[FEATS_BASE].copy()
    D['pl_hit']=P[:,3]; D['pl_zero']=P[:,0]; D['pl_2in']=P[:,2]; D['pl_1in']=P[:,1]
    return D
def fit_predict(kind, Dtr, ytr, ltr, Dte, lte):
    med=Dtr.median()
    A=Dtr.fillna(med).to_numpy(float); B=Dte.fillna(med).to_numpy(float)
    if kind=='logit':
        mu=A.mean(0); sd=A.std(0); sd[sd<1e-12]=1
        m=LogisticRegression(C=0.5, max_iter=2000).fit((A-mu)/sd, ytr)
        return m.predict_proba((B-mu)/sd)[:,1], dict(med=med.to_dict(), mu=mu.tolist(), sd=sd.tolist(), coef=m.coef_[0].tolist(), intercept=float(m.intercept_[0]), cols=list(Dtr.columns))
    if kind=='layer_logit':
        out=np.zeros(len(B)); info={}
        gm=LogisticRegression(C=0.5, max_iter=2000)
        mu=A.mean(0); sd=A.std(0); sd[sd<1e-12]=1
        gm.fit((A-mu)/sd, ytr)
        for L in LAYERS:
            mt=ltr==L; me=lte==L
            if me.sum()==0: continue
            if mt.sum()>=200 and len(np.unique(ytr[mt]))==2:
                mu2=A[mt].mean(0); sd2=A[mt].std(0); sd2[sd2<1e-12]=1
                m=LogisticRegression(C=0.5, max_iter=2000).fit((A[mt]-mu2)/sd2, ytr[mt])
                out[me]=m.predict_proba((B[me]-mu2)/sd2)[:,1]
            else:
                out[me]=gm.predict_proba((B[me]-mu)/sd)[:,1]
        return out, info
    if kind=='gbdt':
        m=HistGradientBoostingClassifier(max_iter=150, learning_rate=0.05, max_leaf_nodes=7, min_samples_leaf=60, l2_regularization=1.0, random_state=0).fit(A, ytr)
        return m.predict_proba(B)[:,1], dict(med=med.to_dict())
    raise ValueError(kind)

KINDS=['logit','layer_logit','gbdt']
def run_scheme(train_fn, eval_years):
    """各評価年について学習→予測。戻り値: dict target -> kind -> array(N) (評価行のみ)、学習情報"""
    preds={t:{k:np.full(N,np.nan) for k in KINDS+['pl','pl_global']} for t in ['hit','zero']}
    info=[]
    for Y in eval_years:
        trm=train_fn(Y); tem=years==Y
        Tg,Tl,P=pl_feats(trm)
        D=design(P)
        preds['hit']['pl'][tem]=P[tem,3]; preds['zero']['pl'][tem]=P[tem,0]
        preds['hit']['pl_global'][tem]=PL[Tg][tem,3]; preds['zero']['pl_global'][tem]=PL[Tg][tem,0]
        for k in KINDS:
            ph,_=fit_predict(k, D[trm], y_hit[trm], layer[trm], D[tem], layer[tem])
            pz,_=fit_predict(k, D[trm], y_zero[trm], layer[trm], D[tem], layer[tem])
            preds['hit'][k][tem]=ph; preds['zero'][k][tem]=pz
        info.append(dict(eval_year=Y, train_races=int(trm.sum()), train_from=str(dates[trm].min()), train_to=str(dates[trm].max()), T_global=Tg, T_layer=Tl))
    return preds, info

expand=lambda Y: (years>=2020)&(years<Y)
roll2=lambda Y: (years>=Y-2)&(years<Y)
# 内部検証（2022・2023）で方式を選ぶ
inner={}
for sname,fn in [('expanding',expand),('rolling2y',roll2)]:
    inner[sname]=run_scheme(fn,[2022,2023])
IN=(years==2022)|(years==2023)
def auc(p,y):
    if len(np.unique(y))<2: return np.nan
    return float(roc_auc_score(y,p))
def brier(p,y): return float(np.mean((p-y)**2))
sel_rows=[]
for sname in inner:
    pr,_=inner[sname]
    for t,y in [('hit',y_hit),('zero',y_zero)]:
        for k in KINDS+['pl']:
            p=pr[t][k][IN]
            sel_rows.append(dict(scheme=sname,target=t,model=k,inner_races=int(IN.sum()),auc=round(auc(p,y[IN]),4),brier=round(brier(p,y[IN]),5),logloss=round(logloss(p,y[IN]),5)))
SEL=pd.DataFrame(sel_rows); save_csv('inner_selection_2022_2023.csv', SEL)
log(SEL.to_string())
# 選択: 内部検証の Brier（拡大型と移動窓の平均）が最小のモデル。的中モデルで選ぶ。
avg=SEL[SEL.target=='hit'].groupby('model').brier.mean()
CHOSEN=str(avg.idxmin())
avgz=SEL[SEL.target=='zero'].groupby('model').brier.mean()
CHOSEN_Z=str(avgz.idxmin())
log('chosen hit model', CHOSEN, avg.to_dict(), 'chosen zero model', CHOSEN_Z, avgz.to_dict())

# ======================= 前向き評価 =======================
FWD={}
for sname,fn in [('expanding',expand),('rolling2y',roll2)]:
    FWD[sname]=run_scheme(fn,[2024,2025,2026])
# 凍結: 2020〜2023で学習し、2024〜2026を一度だけ
FR={}
trm=TR; Tg,Tl,P=pl_feats(trm); D=design(P)
FR['T_global']=Tg; FR['T_layer']=Tl
for t,y in [('hit',y_hit),('zero',y_zero)]:
    FR[t]={}
    for k in KINDS:
        p,inf=fit_predict(k, D[trm], y[trm], layer[trm], D[EV], layer[EV])
        arr=np.full(N,np.nan); arr[EV]=p; FR[t][k]=arr
    arr=np.full(N,np.nan); arr[EV]=P[EV,3] if t=='hit' else P[EV,0]; FR[t]['pl']=arr

# 比較対象: 近似本番confidence、代わりの指標。確率への変換は学習期間でロジスティック較正（Platt）
def platt(score_tr, ytr, score_te):
    ok=np.isfinite(score_tr); m=LogisticRegression(C=1e6, max_iter=1000).fit(score_tr[ok].reshape(-1,1), ytr[ok])
    s=np.where(np.isfinite(score_te), score_te, np.nanmedian(score_tr))
    return m.predict_proba(s.reshape(-1,1))[:,1]
def comp_score(refmask):
    return np.mean([pct_rank_ref(X[k].to_numpy()[refmask], X[k].to_numpy()) for k in ('gap13','gap34','negent')],axis=0)
COMP_TR=comp_score(TR)
BASELINES=['approx_conf','gap13','gap34','negent','composite']
def base_scores(refmask):
    return dict(approx_conf=X.approx_conf.to_numpy(), gap13=X.gap13.to_numpy(), gap34=X.gap34.to_numpy(), negent=X.negent.to_numpy(), composite=comp_score(refmask))

def collect(scheme):
    """評価対象の予測を集める。scheme: frozen / expanding / rolling2y"""
    out={}
    if scheme=='frozen':
        for t in ['hit','zero']:
            for k in KINDS+['pl']: out[(t,k)]=FR[t][k]
        refmask=TR
    else:
        pr,_=FWD[scheme]
        for t in ['hit','zero']:
            for k in KINDS+['pl','pl_global']: out[(t,k)]=pr[t][k]
        refmask=TR
    bs=base_scores(refmask)
    for b in BASELINES:
        for t,y in [('hit',y_hit),('zero',y_zero)]:
            arr=np.full(N,np.nan)
            if scheme=='frozen':
                arr[EV]=platt(bs[b][TR], y[TR], bs[b][EV])
            else:
                fn=expand if scheme=='expanding' else roll2
                for Y in [2024,2025,2026]:
                    trm2=fn(Y); tem=years==Y
                    arr[tem]=platt(bs[b][trm2], y[trm2], bs[b][tem])
            out[(t,b)]=arr
        out[('score',b)]=bs[b]
    return out

MODELS=KINDS+['pl']
res_rows=[]; cal_rows=[]; band_rows=[]; year_rows=[]; layer_rows=[]
PRED_SAVE=pd.DataFrame(dict(rid=X.rid,date=X.date,year=years,layer=layer,band=band,hit=y_hit,zero=y_zero,n_in=y_nin,base_pay=PAY[:,0]))
for scheme in ['frozen','expanding','rolling2y']:
    O=collect(scheme)
    for b in BASELINES: PRED_SAVE[f'{scheme}_score_{b}']=O[('score',b)]
    for t,y in [('hit',y_hit),('zero',y_zero)]:
        for k in MODELS+(['pl_global'] if scheme!='frozen' else [])+BASELINES:
            p=O[(t,k)]
            PRED_SAVE[f'{scheme}_{t}_{k}']=p
            for L in ['全体']+LAYERS:
                m=EV if L=='全体' else EV&(layer==L)
                base_rate=y[m].mean()
                res_rows.append(dict(scheme=scheme,target=t,model=k,layer=L,races=int(m.sum()),positives=int(y[m].sum()),base_rate=round(float(base_rate),4),
                                     auc=round(auc(p[m],y[m]),4),brier=round(brier(p[m],y[m]),5),brier_const=round(float(np.mean((base_rate-y[m])**2)),5),
                                     logloss=round(logloss(p[m],y[m]),5),mean_pred=round(float(np.nanmean(p[m])),4)))
            # calibration deciles (全体)
            m=EV
            q=pd.qcut(pd.Series(p[m]).rank(method='first'),10,labels=False).to_numpy()
            for d in range(10):
                mm=q==d
                cal_rows.append(dict(scheme=scheme,target=t,model=k,decile=d+1,races=int(mm.sum()),mean_pred=round(float(p[m][mm].mean()),4),actual_rate=round(float(y[m][mm].mean()),4),
                                     base_hits=int(HIT[m,0][mm].sum()), base_roi=round(float(PAY[m,0][mm].sum()/(mm.sum()*STAKE)*100),2)))
            # ECE
            # bands by quartiles: 的中モデルは予測的中確率、0頭モデルは予測0頭確率の低い順＝自信が高い順に並べる
            qq=pd.qcut(pd.Series(p[m]).rank(method='first'),4,labels=False).to_numpy()
            for d in range(4):
                mm=qq==d
                for L in ['全体']+LAYERS:
                    ml = mm if L=='全体' else mm & (layer[m]==L)
                    if ml.sum()==0: continue
                    band_rows.append(dict(scheme=scheme,target=t,model=k,layer=L,quartile=d+1,races=int(ml.sum()),mean_pred=round(float(p[m][ml].mean()),4),
                                          hit_rate=round(float(HIT[m,0][ml].mean()*100),2),hits=int(HIT[m,0][ml].sum()),
                                          roi=round(float(PAY[m,0][ml].sum()/(ml.sum()*STAKE)*100),2),zero_rate=round(float(ZERO[m,0][ml].mean()*100),2),
                                          mean_n_in=round(float(NIN[m,0][ml].mean()),3)))
            for Y in [2024,2025,2026]:
                my=EV&(years==Y)
                year_rows.append(dict(scheme=scheme,target=t,model=k,year=Y,races=int(my.sum()),auc=round(auc(p[my],y[my]),4),brier=round(brier(p[my],y[my]),5),
                                      brier_const=round(float(np.mean((y[my].mean()-y[my])**2)),5)))
RES=pd.DataFrame(res_rows); save_csv('forward_metrics.csv', RES)
CAL=pd.DataFrame(cal_rows); save_csv('calibration_deciles.csv', CAL)
BND=pd.DataFrame(band_rows); save_csv('confidence_band_performance.csv', BND)
YR=pd.DataFrame(year_rows); save_csv('yearly_metrics.csv', YR)
save_csv('race_predictions_forward.csv', PRED_SAVE[EV])
save_csv('walkforward_train_info.csv', pd.DataFrame([dict(scheme=s, **d) for s in FWD for d in FWD[s][1]]+[dict(scheme='inner_'+s, **d) for s in inner for d in inner[s][1]]))
log(RES[(RES.layer=='全体')][['scheme','target','model','auc','brier','brier_const','logloss','mean_pred','base_rate']].to_string())

# ======================= 使い道: 低自信帯で入れ替え（固定ルール） =======================
# 内部検証（2022・2023、拡大型）の予測で、選択モデルの的中確率の下位25%/33%/50%を低自信帯とする。
# 低自信帯だけ STRATS のどれかに入れ替える。選択期間 2022〜2023 で、的中と回収率がともに基準以上のうち的中最大→払戻最大。無ければ base。
ipr,_=inner['expanding']
p_in = ipr['hit'][CHOSEN]
SELMASK=(years==2022)|(years==2023)
qs_grid=[0.25,0.33,0.5]
cand=[]
for q in qs_grid:
    thr=float(np.quantile(p_in[SELMASK], q))
    low=SELMASK&(p_in<=thr)
    bh=HIT[SELMASK,0].sum(); bp=PAY[SELMASK,0].sum()
    for j,st in enumerate(STRATS):
        h=HIT[SELMASK,0].sum()-HIT[low,0].sum()+HIT[low,j].sum()
        p=PAY[SELMASK,0].sum()-PAY[low,0].sum()+PAY[low,j].sum()
        cand.append(dict(q=q,thr=thr,strategy=st,low_races=int(low.sum()),changed=int((np.array([BOXES[i][j]!=BOXES[i][0] for i in range(N)])&low).sum()),
                         hits=int(h),pay=float(p),roi=round(float(p/(SELMASK.sum()*STAKE)*100),2),base_hits=int(bh),base_roi=round(float(bp/(SELMASK.sum()*STAKE)*100),2),
                         both_up=bool(h>=bh and p>=bp and (h>bh or p>bp))))
CAND=pd.DataFrame(cand); save_csv('switch_selection_grid_2022_2023.csv', CAND)
ok=CAND[CAND.both_up]
if len(ok):
    best=ok.sort_values(['hits','pay'],ascending=False).iloc[0]; chosen_switch=dict(q=float(best.q),strategy=str(best.strategy),reason='both_up_in_selection')
else:
    chosen_switch=dict(q=None,strategy='base',reason='no_candidate_both_up_in_selection')
# 参考: 選択期間で最良（条件なし）
ref=CAND[CAND.strategy!='base'].sort_values(['hits','pay'],ascending=False).iloc[0]
frozen=dict(frozen_at=now(), chosen_model_hit=CHOSEN, chosen_model_zero=CHOSEN_Z, inner_brier_hit=avg.to_dict(), switch=chosen_switch,
            reference_best_unconstrained=dict(q=float(ref.q),strategy=str(ref.strategy),hits=int(ref.hits),roi=float(ref.roi)),
            selection_period='2022-2023 (predictions from expanding models trained on 2020-2021 / 2020-2022)',
            forward_application='frozen model trained on 2020-2023; threshold = quantile of frozen model predictions on 2020-2023 training rows')
dump('frozen_rule.json', frozen)
log('frozen', json.dumps(frozen,ensure_ascii=False,default=str))

# 凍結モデル（2020-2023学習）の学習期間内予測でしきい値を決める → 前向き
p_tr_in,_=fit_predict(CHOSEN, D[TR], y_hit[TR], layer[TR], D[TR], layer[TR])
p_fw=FR['hit'][CHOSEN]
def apply_switch(q, st, p, mask):
    thr=float(np.quantile(p_tr_in, q)); j=STRATS.index(st)
    low=mask&(p<=thr)
    h=HIT[:,0].copy(); pp=PAY[:,0].copy(); zz=ZERO[:,0].copy()
    h[low]=HIT[low,j]; pp[low]=PAY[low,j]; zz[low]=ZERO[low,j]
    return h,pp,zz,low,thr
sw_rows=[]
bm=metrics(HIT[EV,0],PAY[EV,0],ZERO[EV,0])
sw_rows.append(dict(rule='基準 H_prev_all3', **bm, changed=0, low_races=0))
evals=[('固定ルール', chosen_switch['q'], chosen_switch['strategy'])]
for q in qs_grid:
    for st in STRATS[1:]:
        evals.append(('事後参考', q, st))
chg=np.array([[BOXES[i][j]!=BOXES[i][0] for j in range(len(STRATS))] for i in range(N)])
for tag,q,st in evals:
    if st=='base' or q is None:
        h,pp,zz=HIT[:,0],PAY[:,0],ZERO[:,0]; low=np.zeros(N,bool); thr=None
    else:
        h,pp,zz,low,thr=apply_switch(q,st,p_fw,EV)
    m=metrics(h[EV],pp[EV],zz[EV])
    row=dict(rule=f'{tag}: 下位{q} {st}' if q is not None else f'{tag}: base', **m, low_races=int((low&EV).sum()), changed=int((low&EV&chg[:,STRATS.index(st)]).sum()) if st!='base' else 0,
             d_hits=m['hits']-bm['hits'], d_roi=round(m['roi']-bm['roi'],2), both_up=bool(m['hits']>=bm['hits'] and m['roi']>=bm['roi'] and (m['hits']>bm['hits'] or m['roi']>bm['roi'])))
    for Y in [2024,2025,2026]:
        my=EV&(years==Y); row[f'hits_{Y}']=int(h[my].sum()); row[f'base_hits_{Y}']=int(HIT[my,0].sum()); row[f'roi_{Y}']=round(float(pp[my].sum()/(my.sum()*STAKE)*100),2); row[f'base_roi_{Y}']=round(float(PAY[my,0].sum()/(my.sum()*STAKE)*100),2)
    for L in LAYERS:
        ml=EV&(layer==L); row[f'hits_{L}']=int(h[ml].sum()); row[f'roi_{L}']=round(float(pp[ml].sum()/(ml.sum()*STAKE)*100),2)
    sw_rows.append(row)
# 参考: H2 全レース
for j,st in enumerate(STRATS[1:],1):
    m=metrics(HIT[EV,j],PAY[EV,j],ZERO[EV,j]); sw_rows.append(dict(rule=f'参考: 全レース {st}', **m, d_hits=m['hits']-bm['hits'], d_roi=round(m['roi']-bm['roi'],2)))
SW=pd.DataFrame(sw_rows); save_csv('switch_forward_eval.csv', SW)
log(SW[['rule','hits','roi','zero','roi_ex3','low_races','changed','d_hits','d_roi','both_up']].to_string())

# 低自信帯の中で、各入れ替えが基準より良いか（帯の中だけの比較、前向き）
low_rows=[]
for q in qs_grid:
    thr=float(np.quantile(p_tr_in,q)); low=EV&(p_fw<=thr)
    for j,st in enumerate(STRATS):
        m=metrics(HIT[low,j],PAY[low,j],ZERO[low,j]); low_rows.append(dict(q=q,strategy=st,**m))
save_csv('low_band_strategy_forward_reference.csv', pd.DataFrame(low_rows))

# ブートストラップ（開催日単位）: 固定ルール vs 基準、選択モデルのAUC
rng=np.random.default_rng(0)
days=np.array([d for d in dates]); ud=np.unique(days[EV]); idx_by={d:np.where(EV&(days==d))[0] for d in ud}
bs_rows=[]
if chosen_switch['strategy']!='base':
    h,pp,zz,low,thr=apply_switch(chosen_switch['q'],chosen_switch['strategy'],p_fw,EV)
else:
    h,pp,zz=HIT[:,0],PAY[:,0],ZERO[:,0]
dh=[];dr=[]
aucs={k:[] for k in [CHOSEN,'approx_conf','composite']}
O=collect('frozen')
for b in range(1000):
    samp=rng.choice(ud,len(ud),replace=True); ii=np.concatenate([idx_by[d] for d in samp])
    dh.append(h[ii].sum()-HIT[ii,0].sum()); dr.append((pp[ii].sum()-PAY[ii,0].sum())/(len(ii)*STAKE)*100)
    for k in aucs:
        if len(np.unique(y_hit[ii]))==2: aucs[k].append(auc(O[('hit',k)][ii], y_hit[ii]))
bs_rows.append(dict(item='固定ルール−基準 的中差', mean=float(np.mean(dh)), lo=float(np.percentile(dh,2.5)), hi=float(np.percentile(dh,97.5)), p_le0=float(np.mean(np.array(dh)<=0))))
bs_rows.append(dict(item='固定ルール−基準 回収率差pt', mean=float(np.mean(dr)), lo=float(np.percentile(dr,2.5)), hi=float(np.percentile(dr,97.5)), p_le0=float(np.mean(np.array(dr)<=0))))
for k,v in aucs.items():
    bs_rows.append(dict(item=f'AUC(的中) frozen {k}', mean=float(np.mean(v)), lo=float(np.percentile(v,2.5)), hi=float(np.percentile(v,97.5)), p_le0=float(np.mean(np.array(v)<=0.5))))
# AUC差
BS=pd.DataFrame(bs_rows); save_csv('bootstrap_meeting_day.csv', BS); log(BS.to_string())

# 係数（凍結ロジスティック、的中）
_,inf=fit_predict('logit', D[TR], y_hit[TR], layer[TR], D[EV], layer[EV])
coef=pd.DataFrame(dict(feature=inf['cols'], coef_std=inf['coef'])).sort_values('coef_std', key=np.abs, ascending=False)
save_csv('frozen_logit_coef_hit.csv', coef); log(coef.to_string())
_,infz=fit_predict('logit', D[TR], y_zero[TR], layer[TR], D[EV], layer[EV])
save_csv('frozen_logit_coef_zero.csv', pd.DataFrame(dict(feature=infz['cols'], coef_std=infz['coef'])).sort_values('coef_std', key=np.abs, ascending=False))
save_csv('race_features.csv', X)

# 学習期間の成績（参考）
tr_rows=[]
for per,pm in [('2020-2022',(years>=2020)&(years<=2022)),('2023',years==2023)]:
    for L in ['全体']+LAYERS:
        m=pm if L=='全体' else pm&(layer==L)
        tr_rows.append(dict(period=per,layer=L,**metrics(HIT[m,0],PAY[m,0],ZERO[m,0]),hit_rate=round(float(HIT[m,0].mean()*100),2),zero_rate=round(float(ZERO[m,0].mean()*100),2)))
save_csv('train_period_baseline.csv', pd.DataFrame(tr_rows))

prot_after={p:sha(p) for p in PROT}
save_csv('protected_after.csv', pd.DataFrame([dict(path=p,sha256=h,same=h==prot_before[p]) for p,h in prot_after.items()]))
log('protected same', all(prot_after[p]==prot_before[p] for p in PROT))
log('end', now())
with open(os.path.join(OUT,'run.log'),'w') as f: f.write('\n'.join(LOG))
dump('summary.json', dict(chosen_hit=CHOSEN, chosen_zero=CHOSEN_Z, frozen=frozen, T_global=Tg, T_layer=Tl, baseline=base_ev))
