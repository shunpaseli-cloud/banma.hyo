# -*- coding: utf-8 -*-
"""≥4歳平場の専用特徴量14個（age4flat_specific_features_20270101/build_features.py と同じ定義）を、
canonical（公式結果）と出走表から毎日作るための移植。発走前の情報だけを使う（当日の馬体重・オッズ・人気は不使用）。
- 過去走: 2019〜2022年は a_history_2019_2022_v2.csv、2023年以降は canonical_races_ext.json ＋ 前日までの公式結果
- 前走タイム差（same_class_margin 用）: 公式CSVのタイム（2026年11月以降）→ 無ければ horse_dataset.pkl の prev_margin から逆引き
"""
import re, json, unicodedata, datetime, collections
import numpy as np, pandas as pd
V='/home/workdir/banma-hyo/validations'
N=lambda s: unicodedata.normalize('NFKC', s or '').replace(' ','').replace('\u3000','')
LAD={'A1':1,'A2':2,'B1':3,'B2':4,'B3':5,'B4':6,'C1':7,'C2':8}
FEATS=['class_up','class_drop','class_width','same_class_margin','sled_rel','sled_diff','layoff','tataki2','moist_apt','fin_std','prev_bw_change','age5','age6p','depth']
def parse_class(name):
    n=N(name)
    ms=list(re.finditer(r'([23])歳([A-D])(?:-(\d+))?', n)); m=ms[-1] if ms else None
    if m: return ('Y', 'ABCD'.index(m.group(2))+1 + (int(m.group(3))/20 if m.group(3) else 0.0))
    ms=list(re.finditer(r'([ABC][12]|B[34])(?:-(\d+))?', n)); m=ms[-1] if ms else None
    if m: return ('G', LAD[m.group(1)] + (int(m.group(2))/20 if m.group(2) else 0.0))
    if 'オープン' in n: return ('G', 0.0)
    return (None, None)
def bandof(m):
    if m is None or not np.isfinite(m): return None
    return 0 if m<1.8 else (1 if m<3.0 else 2)
def tsec(t):
    t=str(t).strip()
    if not re.fullmatch(r'\d{3,4}', t): return np.nan
    return int(t[:-3])*60+int(t[-3:-1])+int(t[-1])/10
class History:
    def __init__(self, canon, official_tables=(), layer_of=None):
        self.S=collections.defaultdict(list)   # name -> [(date, rid, ct, cv, fp, moist, sled, bw, src)]
        A=pd.read_csv(V+'/../data_dig_lambda2/outputs/a_history_2019_2022_v2.csv',encoding='utf-8-sig',low_memory=False) if False else pd.read_csv('/home/workdir/banma-hyo/data_dig_lambda2/outputs/a_history_2019_2022_v2.csv',encoding='utf-8-sig',low_memory=False)
        A=A[A.date<'2023-01-01']
        for rid,g in A.groupby('rid'):
            ct,cv=parse_class(g.pre_race_name.iloc[0]); fin=pd.to_numeric(g.post_finish,errors='coerce').values; n=len(g)
            mo=pd.to_numeric(g.post_moisture_pct,errors='coerce').values
            for nm,f,m in zip(g.horse.values,fin,mo):
                fp=(f-1)/(n-1) if (np.isfinite(f) and n>1) else np.nan
                self.S[N(nm)].append((g.date.iloc[0],rid,ct,cv,fp,m,np.nan,np.nan,'a'))
        self.layer_of=layer_of or {}
        self.rname={}
        for r in canon:
            if r['date']<'2023-01-01': continue
            ct,cv=parse_class(r.get('name','')); ents=r['entries']; n=len(ents); self.rname[r['race_id']]=r.get('name','')
            for e in ents:
                f=e.get('finish'); f=float(f) if f is not None else np.nan
                fp=(f-1)/(n-1) if (np.isfinite(f) and n>1) else np.nan
                self.S[N(e['name'])].append((r['date'],r['race_id'],ct,cv,fp,float(r['moisture']) if r.get('moisture') is not None else np.nan,
                    float(e['sled_weight']) if e.get('sled_weight') is not None else np.nan, float(e['body_weight']) if e.get('body_weight') is not None else np.nan,'c'))
        for k in self.S: self.S[k].sort()
        # 前走タイム差
        self.margin={}
        H=pd.read_pickle(V+'/missed_horse_profile_20270101/horse_dataset.pkl').sort_values(['horse','date','rid'])
        prev={}
        for r in H.itertuples():
            k=N(r.horse)
            if k in prev and np.isfinite(r.prev_margin): self.margin[(k,prev[k])]=float(r.prev_margin)
            prev[k]=r.rid
        for T in official_tables:
            by=collections.defaultdict(list)
            for e in T.get('horselist',[]):
                by[e['競走年月日']+'-R%02d'%int(e['レース番号'])].append(e)
            for rid,es in by.items():
                ts=[tsec(e.get('タイム')) for e in es]; ok=[t for t in ts if np.isfinite(t)]
                if not ok: continue
                w=min(ok)
                for e,t in zip(es,ts):
                    if np.isfinite(t): self.margin[(N(e['馬名']),rid)]=round(t-w,1)
    def features(self, date, race_name, entries, prerace_moist, layer_now='≥4歳平場'):
        """entries: list of dict(umaban, name, age, sled_weight). 返り値 DataFrame（生値、z化前）"""
        ct,cv=parse_class(race_name); b=bandof(prerace_moist); out=[]
        for e in entries:
            k=N(e['name']); hh=self.S.get(k,[]); past=[q for q in hh if q[0]<date]
            pc=[q for q in past if q[8]=='c']
            p1=past[-1] if past else None
            c1=pc[-1] if pc else None; c2=pc[-2] if len(pc)>=2 else None
            sled=float(e['sled_weight']) if e.get('sled_weight') not in (None,'') else np.nan
            d=datetime.date.fromisoformat(date)
            ds=(d-datetime.date.fromisoformat(c1[0])).days if c1 else np.nan
            pdz=(datetime.date.fromisoformat(c1[0])-datetime.date.fromisoformat(c2[0])).days if c2 else np.nan
            cu=cd=np.nan; width=np.nan; scm=np.nan
            if p1 is not None and ct is not None and p1[2] is not None:
                if ct==p1[2] and cv is not None and p1[3] is not None:
                    cu=float(cv<p1[3]); cd=float(cv>p1[3])
                else:
                    cu=float(ct=='G' and p1[2]=='Y'); cd=0.0
                if ct=='G' and p1[2]=='G' and cv is not None and p1[3] is not None: width=p1[3]-cv
                play=self.layer_of.get(p1[1], '≥4歳平場' if p1[2]=='G' else ('≤3歳' if p1[2]=='Y' else None))
                if cu==0 and cd==0 and play==layer_now:
                    m=self.margin.get((k,p1[1]))
                    if m is not None: scm=-m
            fps=[(q[4],bandof(q[5])) for q in past if np.isfinite(q[4])]
            apt=np.nan
            if b is not None and len(fps)>=3:
                allm=np.mean([f for f,_ in fps]); inb=[f for f,bb in fps if bb==b]
                if inb: apt=-(np.mean(inb)-allm)*len(inb)/(len(inb)+3)
            l5=[q[4] for q in past[-5:] if np.isfinite(q[4])]
            fstd=-float(np.std(l5,ddof=1)) if len(l5)>=2 else np.nan
            age=float(e.get('age')) if e.get('age') not in (None,'') else np.nan
            out.append(dict(umaban=int(e['umaban']),name=e['name'],class_up=cu,class_drop=cd,class_width=width,same_class_margin=scm,
                sled_rel=sled,sled_diff=sled-c1[6] if c1 else np.nan,
                layoff=float(ds>=35) if np.isfinite(ds) else np.nan,
                tataki2=float(np.isfinite(pdz) and pdz>=35 and np.isfinite(ds) and ds<35) if np.isfinite(ds) else np.nan,
                moist_apt=apt,fin_std=fstd,prev_bw_change=(c1[7]-c2[7]) if (c1 and c2) else np.nan,
                age5=float(age==5),age6p=float(age>=6),depth=np.log1p(len(past))))
        return pd.DataFrame(out)
def zmat(df):
    M=df[FEATS].values.astype(float); Zm=np.zeros_like(M)
    for j in range(M.shape[1]):
        col=M[:,j]; ok=np.isfinite(col)
        if ok.sum()>=2 and np.nanstd(col[ok])>1e-12: Zm[ok,j]=(col[ok]-col[ok].mean())/col[ok].std()
    return Zm
