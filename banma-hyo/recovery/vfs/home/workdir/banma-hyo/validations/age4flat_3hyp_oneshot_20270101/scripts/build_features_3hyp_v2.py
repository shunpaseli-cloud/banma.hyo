#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""≥4歳平場 3仮説の一発検証 — 特徴量づくり（発走前のみ）。出力 features_3hyp.pkl（新規作成のみ、上書きしない）。
入力は読み取りのみ:
 - data_dig_lambda2/outputs/a_history_2019_2022_v2.csv（2019〜2022年の走歴）
 - /workspace/banma_official_pdf_audit_2023_onward/clean_results_2023_onward.json（2023年以降の走歴）
 - missed_horse_profile_20270101/horse_dataset.pkl（2023〜2026年の対象馬の一覧: rid, umaban, layer, age）
 - moisture_backfill_2019_2022_lambda2/horse_scores_2019_2026_v4e.csv（2019〜2022年の対象馬の一覧）
 - baseline_backfill_2019_2022_lambda2/A_races.pkl（2019〜2022年の前開催最終レースの公式水分＝発走前の水分）
使わないもの: オッズ・人気・発走後情報・当日の馬体重・同じ日の前のレースの公式水分・騎手×馬・厩舎×騎手。
過去走は「その日より前の日付」のレースだけ（同じ日の前のレースは使わない）。"""
import os, json, re, unicodedata
import numpy as np, pandas as pd
V='/home/workdir/banma-hyo/validations'; OUT=V+'/age4flat_3hyp_oneshot_20270101'
FO=OUT+'/features_3hyp_v2.pkl'  # v1（features_3hyp.pkl）は2026年11月中旬以降の走歴が欠けていたので残したまま v2 を作る
if os.path.exists(FO): raise SystemExit('exists '+FO)
N=lambda s: unicodedata.normalize('NFKC', str(s) if s is not None else '').replace(' ','').replace('\u3000','')
LAD={'A1':1,'A2':2,'B1':3,'B2':4,'B3':5,'B4':6,'C1':7,'C2':8}
def parse_class(name):
    n=N(name)
    ms=list(re.finditer(r'([23])歳([A-D])(?:-(\d+))?', n)); m=ms[-1] if ms else None
    if m: return ('Y', 'ABCD'.index(m.group(2))+1 + (int(m.group(3))/20 if m.group(3) else 0.0))
    ms=list(re.finditer(r'([ABC][12]|B[34])(?:-(\d+))?', n)); m=ms[-1] if ms else None
    if m: return ('G', LAD[m.group(1)] + (int(m.group(2))/20 if m.group(2) else 0.0))
    if 'オープン' in n: return ('G', 0.0)
    return (None, None)
# ---------------- 走歴 ----------------
H=[]   # key,date,rid,ct,cv,fp,fin,sled,bw,margin,moist
A=pd.read_csv('/home/workdir/banma-hyo/data_dig_lambda2/outputs/a_history_2019_2022_v2.csv',encoding='utf-8-sig',low_memory=False)
akey={}
for rid,g in A.groupby('rid'):
    ct,cv=parse_class(g.pre_race_name.iloc[0]); n=len(g)
    fin=pd.to_numeric(g.post_finish,errors='coerce').values.astype(float)
    ts=pd.to_numeric(g.post_time_sec,errors='coerce').values.astype(float)
    w=ts[np.isfinite(fin)&(fin==1)&np.isfinite(ts)]; wt=w.min() if len(w) else np.nan
    for hk,u,f,t,sl,bw,mo in zip(g.horse_key.values,g.umaban.values,fin,ts,pd.to_numeric(g.pre_sled_kg,errors='coerce').values,
                                  pd.to_numeric(g.post_body_weight,errors='coerce').values,pd.to_numeric(g.post_moisture_pct,errors='coerce').values):
        k=N(hk); akey[(rid,int(u))]=k
        fp=(f-1)/(n-1) if (np.isfinite(f) and n>1) else np.nan
        H.append((k,g.date.iloc[0],rid,ct,cv,fp,f,float(sl),float(bw),(t-wt) if np.isfinite(t) and np.isfinite(wt) else np.nan,float(mo)))
def tsec(raw):
    try: t=int(str(raw))
    except Exception: return np.nan
    return (t//1000)*60+(t//10)%100+(t%10)/10
C=json.load(open('/workspace/banma_official_pdf_audit_2023_onward/clean_results_2023_onward.json'))['races']
jkey={}; jsled={}; jcls={}
for r in C:
    if r['status']!='final': continue
    m=r['metadata']; rr=[s for s in r['source_race_ids'] if re.fullmatch(r'\d{8}-R\d\d',s)]
    rid=rr[0] if rr else r['date'].replace('-','')+'-R%02d'%r['race_no']
    ct,cv=parse_class(m.get('race_name_official') or '')
    if ct is None: ct,cv=parse_class(m.get('race_class_raw') or '')
    jcls[rid]=(ct,cv)
    hs=[h for h in r['horses'] if h.get('actual_starter')]; n=len(hs)
    fins=[float(h['finish']) if isinstance(h.get('finish'),(int,float)) else np.nan for h in hs]
    ts=[tsec(h.get('finish_time_raw')) for h in hs]
    w=[t for f,t in zip(fins,ts) if f==1 and np.isfinite(t)]; wt=min(w) if w else np.nan
    mo=m.get('actual_moisture_pct'); mo=float(mo) if isinstance(mo,(int,float)) else np.nan
    for h in r['horses']:
        k=N(h['name'])+'_'+str(h.get('birth_date') or ''); jkey[(rid,int(h['horse_no']))]=k
        jsled[(rid,int(h['horse_no']))]=float(h['sled_weight_kg']) if h.get('sled_weight_kg') is not None else np.nan
    for h,f,t in zip(hs,fins,ts):
        k=jkey[(rid,int(h['horse_no']))]
        fp=(f-1)/(n-1) if (np.isfinite(f) and n>1) else np.nan
        bw=h.get('body_weight_kg'); bw=float(bw) if isinstance(bw,(int,float)) else np.nan
        H.append((k,r['date'],rid,ct,cv,fp,f,jsled[(rid,int(h['horse_no']))],bw,(t-wt) if np.isfinite(t) and np.isfinite(wt) else np.nan,mo))
# v2: clean json に無いレース（2026年11月中旬以降）は horse_dataset で補う（名前で馬を対応。クラス・着差・馬体重は無し）
HALL=pd.read_pickle(V+'/missed_horse_profile_20270101/horse_dataset.pkl')
_nm={}
for (rid,u),k in jkey.items(): _nm.setdefault(k.rsplit('_',1)[0],set()).add(k)
name2key={n:next(iter(s)) for n,s in _nm.items() if len(s)==1}
def key_by_name(nm): n=N(nm); return name2key.get(n, n+'_?')
for rid,g in HALL[~HALL.rid.isin(list(jcls.keys()))].groupby('rid'):
    n=len(g)
    for nm,f,sl,mo in zip(g.horse.values,g.finish.values.astype(float),g.sled.values.astype(float),g.moisture.values.astype(float)):
        fp=(f-1)/(n-1) if (np.isfinite(f) and n>1) else np.nan
        H.append((key_by_name(nm),str(g.date.iloc[0])[:10],rid,None,None,fp,f,sl,np.nan,np.nan,mo))
HD={}
for row in H: HD.setdefault(row[0],{})[row[2]]=row
HS={k:sorted(v.values(),key=lambda x:(x[1],x[2])) for k,v in HD.items()}
def band(m):
    if not np.isfinite(m): return None
    return 0 if m<1.8 else (1 if m<3.0 else 2)
# ---------------- 対象馬 ----------------
T=[]
HP=pd.read_pickle(V+'/missed_horse_profile_20270101/horse_dataset.pkl')
HP=HP[HP.layer=='≥4歳平場']
RD=pd.read_csv(V+'/missed_horse_profile_20270101/race_dataset.csv',encoding='utf-8-sig'); pm=dict(zip(RD.rid,RD.prerace_moist))
for r in HP.itertuples():
    T.append((r.rid,str(r.date)[:10],int(r.umaban),jkey.get((r.rid,int(r.umaban))) or key_by_name(r.horse),int(r.age),jsled.get((r.rid,int(r.umaban)),float(r.sled)),jcls.get(r.rid,(None,None)),pm.get(r.rid,np.nan)))
SV=pd.read_csv(V+'/moisture_backfill_2019_2022_lambda2/horse_scores_2019_2026_v4e.csv',encoding='utf-8-sig')
SV=SV[(SV.layer=='≥4歳平場')&(SV.date<'2023-01-01')]
AR=pd.read_pickle(V+'/baseline_backfill_2019_2022_lambda2/A_races.pkl')
lastm=AR.sort_values(['date','race_no']).groupby('date').moist.last(); dl=sorted(lastm.index)
prevday_m={d:(float(lastm[dl[i-1]]) if i>0 else np.nan) for i,d in enumerate(dl)}
acls={rid:parse_class(nm) for rid,nm in zip(AR.rid,AR.name)}
for r in SV.itertuples():
    T.append((r.race_id,r.date,int(r.umaban),akey.get((r.race_id,int(r.umaban))),int(r.age),float(r.sled_weight),acls.get(r.race_id,(None,None)),prevday_m.get(r.date,np.nan)))
rows=[]
def same_cls(a,b,ca,cb): return a is not None and a==b and ca is not None and cb is not None and abs(ca-cb)<1e-9
for rid,D,u,k,age,s0,(ct,cv),pmo in T:
    past=[q for q in HS.get(k,[]) if q[1]<D] if k else []
    p1=past[-1] if past else None
    # ---- H1（前回の14特徴の近似。2019〜2022年の補助確認用。2023年以降は前回の _features_age4flat.pkl を使う） ----
    cu=cd=np.nan; width=np.nan; scm=np.nan
    if p1 is not None and ct is not None and p1[3]==ct and p1[4] is not None and cv is not None:
        cu=float(p1[4]>cv); cd=float(p1[4]<cv)
        if ct=='G': width=p1[4]-cv
        if abs(p1[4]-cv)<1e-9 and np.isfinite(p1[9]): scm=-p1[9]
    ds=(pd.Timestamp(D)-pd.Timestamp(p1[1])).days if p1 else np.nan
    ds2=(pd.Timestamp(p1[1])-pd.Timestamp(past[-2][1])).days if len(past)>=2 else np.nan
    fps=[q[5] for q in past[-5:] if np.isfinite(q[5])]
    b=band(pmo); apt=np.nan; fb=[(q[5],band(q[10])) for q in past if np.isfinite(q[5])]
    if b is not None and len(fb)>=3:
        allm=np.mean([f for f,_ in fb]); inb=[f for f,bb in fb if bb==b]
        if inb: apt=-(np.mean(inb)-allm)*len(inb)/(len(inb)+3)
    sl=[q[7] for q in past if np.isfinite(q[7])]
    # ---- H2 斤量 ----
    seq=sl[-3:]+[s0]
    dif=np.diff(seq) if len(seq)>=2 else np.array([])
    up=0
    for x in dif[::-1]:
        if x>0: up+=1
        else: break
    t3=[q[7] for q in past[-10:] if np.isfinite(q[6]) and q[6]<=3 and np.isfinite(q[7])]
    # ---- H3 人気薄の型（モデル順位4〜7位の馬にだけ当てる） ----
    sc=[q for q in past[-10:] if same_cls(q[3],ct,q[4],cv)]
    scm_best=-min([q[9] for q in sc if np.isfinite(q[9])]) if any(np.isfinite(q[9]) for q in sc) else np.nan
    sc_t3=(sum(1 for q in sc if np.isfinite(q[6]) and q[6]<=3)+0.9)/(len(sc)+3) if sc else np.nan
    rows.append(dict(rid=rid,date=D,umaban=u,key=k,age=age,sled=s0,n_past=len(past),
        a_class_up=cu,a_class_drop=cd,a_class_width=width,a_same_class_margin=scm,a_sled_rel=s0,
        a_sled_diff=(s0-sl[-1]) if sl and np.isfinite(s0) else np.nan,
        a_layoff=float(ds>=35) if np.isfinite(ds) else np.nan,
        a_tataki2=float(np.isfinite(ds2) and ds2>=35 and ds<35) if np.isfinite(ds) else np.nan,
        a_moist_apt=apt,a_fin_std=-np.std(fps) if len(fps)>=2 else np.nan,
        a_prev_bw_change=(p1[8]-past[-2][8]) if len(past)>=2 and np.isfinite(p1[8]) and np.isfinite(past[-2][8]) else np.nan,
        a_age5=float(age==5),a_age6p=float(age>=6),a_depth=np.log1p(len(past)),
        s_diff1=(s0-sl[-1]) if sl and np.isfinite(s0) else np.nan,
        s_vs_avg3=(s0-np.mean(sl[-3:])) if sl and np.isfinite(s0) else np.nan,
        s_trend3=float(np.sign(dif).sum()) if len(dif) and np.isfinite(s0) else np.nan,
        s_upstreak=float(up) if len(dif) and np.isfinite(s0) else np.nan,
        s_per_prevbw=(s0/p1[8]) if p1 and np.isfinite(p1[8]) and p1[8]>0 and np.isfinite(s0) else np.nan,
        s_over_top3max=(s0-max(t3)) if t3 and np.isfinite(s0) else np.nan,
        p_class_drop=cd,p_class_gap=(cv-p1[4]) if (p1 is not None and ct is not None and p1[3]==ct and p1[4] is not None and cv is not None) else np.nan,
        p_fin_std5=np.std(fps) if len(fps)>=2 else np.nan,p_best_fp5=-min(fps) if fps else np.nan,
        p_sc_best_margin=scm_best,p_sc_top3rate=sc_t3))
F=pd.DataFrame(rows)
F.to_pickle(FO)
print(F.shape, F.date.str[:4].value_counts().sort_index().to_dict())
print('key欠け', F.key.isna().mean().round(4), '過去走0', (F.n_past==0).groupby(F.date.str[:4]).mean().round(3).to_dict())
print(F.drop(columns=['rid','date','umaban','key']).notna().groupby(F.date.str[:4]<'2023').mean().round(3).T.to_string())
