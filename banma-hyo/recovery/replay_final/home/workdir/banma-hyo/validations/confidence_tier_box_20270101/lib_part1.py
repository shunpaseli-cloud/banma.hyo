#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""自信度帯ごとに3頭BOXの選び方を変える案の検証（1月1日）。入力は読み取りのみ。出力はこのフォルダのみ（既存ファイルは上書きしない）。
- 2020〜2022年: 水分を作り直した再現スコア（moisture_backfill horse_scores_2019_2026_v4.csv）
- 2023年1月2日〜2026年12月21日: 既存基準 H_prev_all3
- 雨モデル／通常モデルの切り替えは、両方のスコアの保存が無いため今回は対象外。
"""
import sys, os, json, itertools, hashlib, datetime
import numpy as np, pandas as pd
V='/home/workdir/banma-hyo/validations'
OUT=V+'/confidence_tier_box_20270101'
sys.path.insert(0, f'{V}/feature29_importance_20261227')
import baseline_check as BC
DD='/home/workdir/banma-hyo/data_dig_lambda2/outputs'
STAKE=600
LAYERS=['≤3歳','≥4歳平場','重賞']
def sha(p):
    h=hashlib.sha256()
    with open(p,'rb') as f:
        for b in iter(lambda: f.read(1<<20), b''): h.update(b)
    return h.hexdigest()
def now(): return datetime.datetime.now().strftime('%Y-%m-%d %H:%M:%S')
def dump(name, obj):
    p=os.path.join(OUT,name); assert not os.path.exists(p), p
    with open(p,'w',encoding='utf-8') as f: json.dump(obj,f,ensure_ascii=False,indent=1,default=lambda o: o.item() if hasattr(o,'item') else str(o))
def save_csv(name, df):
    p=os.path.join(OUT,name); assert not os.path.exists(p), p
    df.to_csv(p,index=False,encoding='utf-8-sig')

# ---------------- データ ----------------
def load():
    ex=BC.load_races(); BH=pd.read_csv(f'{V}/one_hit_vs_zero_hit_20261228/_baseline_horse_scores.csv')
    key={(r,int(u)):s for r,u,s in zip(BH.rid,BH.umaban,BH.score)}
    RD=pd.read_csv(f'{V}/missed_horse_profile_20270101/race_dataset.csv',encoding='utf-8-sig').set_index('rid')
    races=[]
    for rc in ex:
        rc=dict(rc); rc['s']=np.array([key[(rc['rid'],int(u))] for u in rc['u']],float); rc['src']='existing'
        rc['band']=RD.band_prerace.get(rc['rid'],'unk'); races.append(rc)
    S=pd.read_csv(f'{V}/moisture_backfill_2019_2022_lambda2/horse_scores_2019_2026_v4.csv',encoding='utf-8-sig')
    C=pd.read_pickle(f'{V}/baseline_backfill_2019_2022_lambda2/C_horse_scores_v4.pkl')
    S=S.merge(C[['rid','umaban','mem','finish']].rename(columns={'rid':'race_id'}),on=['race_id','umaban'],how='left')
    RL=pd.read_csv(f'{V}/baseline_backfill_2019_2022_lambda2/D2_race_level.csv',encoding='utf-8-sig').set_index('rid')
    rep=[]
    for rid,g in S[(S.date>='2020-01-01')&(S.date<='2022-12-31')].groupby('race_id',sort=True):
        if rid not in RL.index: continue
        r=RL.loc[rid]; g=g.sort_values('umaban'); mem=(g.mem.values==1) | (g.mem.values==True)
        pays=[(frozenset(c),int(y)) for c,y in json.loads(r.pays)]
        rc=dict(rid=rid,date=r.date,layer=r.layer,method='age4_pl' if r.layer=='≥4歳平場' else 'top3',u=g.umaban.values.astype(int),
                s=g.score.values.astype(float),mem=np.asarray(mem,bool),horse=g.name.values,finish=g.finish.values.astype(float),
                pays=pays,src='repro_v4mb',band=r.band_prerace)
        rc['mi']=int(np.where(rc['mem'])[0][0]) if rc['mem'].any() else None
        rc['paysets']=[c for c,y in pays]; rc['top3set']=frozenset().union(*rc['paysets']) if pays else frozenset()
        rc['deadheat']=len(pays)>1
        rep.append(rc)
    races=rep+races
    # H2（2019〜2021年走歴、発走日より前 かつ 2022年1月1日より前）
    a=pd.read_csv(f'{DD}/a_history_2019_2022_v2.csv',usecols=['date','horse_key','post_finish','post_time_sec'],low_memory=False)
    a=a[a.date.astype(str)<'2022']
    bk=pd.read_csv(f'{DD}/b_runner_prerace_attrs_2019_2026_v2.csv',usecols=['rid','umaban','horse_key']).drop_duplicates(['rid','umaban'])
    bk['umaban']=bk.umaban.astype(int); HK=bk.set_index(['rid','umaban']).horse_key
    AG={k:g.sort_values('date') for k,g in a.groupby('horse_key')}
    F=pd.read_pickle(f'{V}/moisture_backfill_2019_2022_lambda2/B_feat_v5mb.pkl').set_index(['rid','umaban'])
    PF=F.horse_prev_fin_mean.to_dict(); ST=F.horse_starts.to_dict()
    def zr_nan(v):
        v=pd.Series(np.asarray(v,float)); s=v.std(); return ((v-v.mean())/s).to_numpy() if (s==s and s>1e-12) else np.where(v.isna(),np.nan,0.0)
    for rc in races:
        keys=[(rc['rid'],int(u)) for u in rc['u']]
        h=[]; raw3=[]
        for k in keys:
            g=AG.get(HK.get(k))
            if g is None: h.append((0,np.nan,np.nan)); continue
            p=g[g.date.astype(str)<min(rc['date'],'2022-01-01')]; v=p[p.post_finish.notna()]
            h.append((len(p),(v.post_finish<=3).mean() if len(v) else np.nan,v.post_time_sec.min() if v.post_time_sec.notna().any() else np.nan))
        h=np.array(h,float); rc['h2raw']=h
        rc['H2']=np.column_stack([zr_nan(h[:,j]) for j in range(3)])
        s=rc['s']; sd=s.std(); rc['zb']=(s-s.mean())/sd if sd>1e-12 else np.zeros_like(s)
        rc['pf']=np.array([PF.get(k,np.nan) for k in keys],float)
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

STRATS=['base','r124','r12h2','r134','r135','r145','h2']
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
        idx={'r124':[0,1,3],'r134':[0,2,3],'r135':[0,2,4],'r145':[0,3,4]}[name]
        if max(idx)>=n: return BC.box_idx(rc, rc['s'])
        pick=[order[i] for i in idx]
    return tuple(sorted(pick))

def outcome(rc, bidx):
    b,h,p,cat=BC.outcome(rc,bidx)
    return h, p, int(cat=='0頭絡み')

# ---------------- 自信度 ----------------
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

def conf_features(rc, order):
    s=rc['s'][order]; sd=rc['s'].std(); n=len(s)
    g13=(s[0]-s[2])/sd if n>=3 and sd>1e-12 else 0.0
    g34=(s[2]-s[3])/sd if n>=4 and sd>1e-12 else 0.0
    z=(rc['s']-rc['s'].mean())/sd if sd>1e-12 else np.zeros(n)
    p=np.exp(z-z.max()); p/=p.sum(); ent=float(-(p*np.log(p+1e-15)).sum()/np.log(n)) if n>1 else 0.0
    # 近似の本番confidence: 軸=スコア1位（メムロ固定前の素の順位）、past_form=再現特徴 horse_prev_fin_mean
    k0=int(np.argmax(rc['s'])) if rc['mi'] is None else rc['mi']
    pf=rc['pf'][k0]; pfv=0.5 if pf!=pf else pf
    moist=MOIST.get(rc['band'],np.nan)
    c=lookup(pfv, n, moist, rc['layer']=='重賞')
    rec = rc['mem'].any() or pfv>=0.65
    if not rec: c=min(c,0.25)
    if rc['mem'].any(): c=min(0.95,c+0.05)
    return dict(gap13=g13, gap34=g34, negent=-ent, approx_conf=c)

def auc(score, y):
    score=np.asarray(score,float); y=np.asarray(y,int)
    ok=np.isfinite(score); score,y=score[ok],y[ok]
    r=pd.Series(score).rank().to_numpy(); n1=y.sum(); n0=len(y)-n1
    if n1==0 or n0==0: return np.nan
    return float((r[y==1].sum()-n1*(n1+1)/2)/(n1*n0))

def spearman(a,b):
    return float(pd.Series(a).corr(pd.Series(b), method='spearman'))

# ---------------- 集計 ----------------
def metrics(hit, pay, zero):
    n=len(hit)
    if n==0: return dict(races=0,hits=0,roi=np.nan,zero=0,roi_ex3=np.nan)
    ps=np.sort(pay)[::-1]; ex=ps[3:].sum()/((n-3)*STAKE)*100 if n>3 else np.nan
    return dict(races=int(n), hits=int(hit.sum()), roi=round(float(pay.sum()/(n*STAKE)*100),2), zero=int(zero.sum()), roi_ex3=round(float(ex),2) if ex==ex else None)

def pct_rank_ref(ref, x):
    ref=np.sort(np.asarray(ref,float)); return np.searchsorted(ref, x, side='right')/max(len(ref),1)
