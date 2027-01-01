#!/usr/bin/env python3
"""Step2 (scoring part): derived features for recent rows, score with step1 models, evaluate 11/08-12/14 and 11/21-12/14."""
import sys, os, json, pickle
os.environ.setdefault("OMP_NUM_THREADS","1")
import numpy as np, pandas as pd, lightgbm as lgb
sys.path.insert(0,"/workspace/banma_alt_methods_20261214/ltr/scripts")
import ltrlib as L
OUTD="/home/workdir/banma-hyo/validations/ltr_roi_redesign_20261220"; OUT=OUTD+"/outputs"; MOD=OUTD+"/models"
NB=1000; BSEED=20261206
F,R=L.load(); COLS=L.featset("FB")
M=pd.read_pickle(OUT+"/recent_features_partial.pkl")
chk=json.load(open(OUT+"/recent_build_check.json"))
# P0 missing -> previous replay convention P0=0
raw0=F.rid.map(R.set_index("rid").fc_prevday_P0_mm).astype(float)
ok=raw0.notna(); A=np.vstack([raw0[ok],np.ones(ok.sum())]).T; co0=np.linalg.lstsq(A,F.R_fc_prevday_P0_mm[ok],rcond=None)[0]
p0zero_std=float(co0[1])
selmask=F.date<="2024-12-31"
miss_dates=set(chk["p0_missing_dates"])
M.loc[M.date.isin(miss_dates),"R_fc_prevday_P0_mm"]=p0zero_std
M["v3_wet_x_class_up"]=(M.race_lag>=1.8).astype(float)*M.class_up
g=M.groupby("rid")
new={}
for c in ["elo","sled_weight","last5_fin_mean","horse_win_rate_10","prev_time_gap3mean","te_top3_trainer"]:
    new["rk_"+c]=g[c].rank(method="average",ascending=False)/M.race_field.clip(lower=1)
for c in [c for c in F.columns if c.startswith("v3_")]:
    m=g[c].transform("mean"); s=g[c].transform("std").replace(0,np.nan)
    new["z_"+c]=((M[c]-m)/s).fillna(0.0)
for c in [c for c in COLS if c.startswith("z_") and not c.startswith("z_v3_")]:
    base=c[2:]; m=g[base].transform("mean"); s=g[base].transform("std").replace(0,np.nan)
    new[c]=((M[base]-m)/s).fillna(0.0)
new["x_yhat_sled"]=M.race_pred_prevday_moisture*new["z_sled_weight"]
new["x_yhat_bw"]=M.race_pred_prevday_moisture*new["z_prev_body_weight"]
new["x_lag_sled"]=M.race_lag*new["z_sled_weight"]
new["x_off_sled"]=M.race_official_moisture_pct*new["z_sled_weight"]
new["x_off_bw"]=M.race_official_moisture_pct*new["z_prev_body_weight"]
M=pd.concat([M,pd.DataFrame(new,index=M.index)],axis=1)
missing=[c for c in COLS if c not in M.columns]; assert not missing, missing
# impute remaining NaN with selection-period mean (record)
imp={}
for c in COLS:
    n=int(M[c].isna().sum())
    if n:
        M[c]=M[c].fillna(float(F.loc[selmask,c].astype(float).mean())); imp[c]=n
M=M.sort_values(["date","rid","umaban"]).reset_index(drop=True)
M.to_pickle(OUT+"/recent_features.pkl")
print("nan-imputed cells",imp)

# race index
races=M.drop_duplicates("rid")[["rid","date","layer"]].reset_index(drop=True)
starts=M.groupby("rid",sort=False).indices
BASE=pickle.load(open("/home/workdir/banma-hyo/validations/o_normal_ev_box_20261220/outputs/base.pkl","rb"))["races"]
BD={b["rid"]:b for b in BASE}
OS=json.load(open("/home/workdir/banma-hyo/validations/v3_replay_20261108_1214/outputs/o_scores_20261214.json"))["PROD"]
# SEL_PICK score
SEL=np.full(len(M),np.nan)
for rid,ix in starts.items():
    b=BD[rid]
    if b["layer"]=="O_graded":
        for k in ix: SEL[k]=OS[rid][str(int(M.umaban.values[k]))]
    else:
        m=dict(zip(b["order_sel"],b["score_sel"]))
        for k in ix: SEL[k]=m[int(M.umaban.values[k])]
def evalbox(score, rids, use_mem):
    H=[];P=[];B=[]
    for rid in rids:
        ix=starts[rid]; uu=M.umaban.values[ix]; sc=np.nan_to_num(score[ix],nan=-1e18)
        o=np.lexsort((uu,-sc))
        if use_mem and M.layer.values[ix[0]]=="Y":
            mm=M.mem.values[ix]; o=np.array([k for k in o if mm[k]==1]+[k for k in o if mm[k]!=1],dtype=int)
        box=frozenset(int(x) for x in uu[o[:3]]); B.append("-".join(map(str,sorted(box))))
        pays=BD[rid]["pays"]; pp=int(pays.get(tuple(sorted(box)),0))
        H.append(int(pp>0)); P.append(pp)
    return np.array(H),np.array(P),B
def zrace(sc):
    out=np.zeros(len(sc))
    for rid,ix in starts.items():
        x=sc[ix]; sd=x.std(); out[ix]=(x-x.mean())/sd if sd>0 else 0.0
    return out
S1=json.load(open(OUT+"/step1_summary.json"))
periods={"1108_1214":("2026-11-08","2026-12-14"),"1121_1214":("2026-11-21","2026-12-14")}
def metrics(H,P,lay):
    n=len(H); roi=P.sum()/n/600*100
    d=dict(races=int(n),hits=int(H.sum()),hit_rate=float(H.mean()*100),roi=float(roi),composite=float(H.sum()+0.5*roi))
    for l in ["Y","O_normal","O_graded"]:
        m=lay==l; d[l]=dict(n=int(m.sum()),hits=int(H[m].sum()),roi=float(P[m].sum()/max(m.sum(),1)/600*100))
    return d
def excl(P,k):
    o=np.argsort(-P); keep=np.ones(len(P),bool); keep[o[:k]]=False; return float(P[keep].sum()/keep.sum()/600*100)
def boot(dates,Hb,Ha,Pb,Pa):
    days=sorted(set(dates)); di={d:k for k,d in enumerate(days)}; G=np.zeros((len(days),5))
    for d,a,b,c,e in zip(dates,Hb,Ha,Pb,Pa): G[di[d]]+=(1,a,b,c,e)
    S=G[np.random.default_rng(BSEED).integers(0,len(G),(NB,len(G)))].sum(1)
    dh=S[:,2]-S[:,1]; dr=(S[:,4]-S[:,3])/S[:,0]/6
    q=lambda x:[float(np.percentile(x,2.5)),float(np.percentile(x,97.5))]
    return dict(days=len(days),d_hits_ci=q(dh),d_roi_ci=q(dr))
res={}; per=races.copy()
selpick={}
for pn,(lo,hi) in periods.items():
    rids=races.rid[(races.date>=lo)&(races.date<=hi)].tolist()
    H,P,B=evalbox(SEL,rids,True)
    ref=np.array(["-".join(map(str,sorted(BD[r]["box_sel"]))) for r in rids])
    lay=races.set_index("rid").loc[rids,"layer"].values
    selpick[pn]=metrics(H,P,lay); selpick[pn]["box_mismatch_vs_base"]=int((np.array(B)!=ref).sum()); selpick[pn]["roi_excl_top1"]=excl(P,1)
    print(pn,"SEL_PICK",selpick[pn])
# candidates
cands=list(S1["confirm"].keys())
models={}
def get_model(label,scheme,seed):
    k=(label,scheme,seed)
    if k not in models: models[k]=lgb.Booster(model_file=f"{MOD}/ltr_{label}_{scheme}_seed{seed}.txt")
    return models[k]
Xm=M[COLS].values.astype(np.float32)
ltr_scores={}
for label in ["graded","top3eq"]:
    for scheme in S1["weights"]:
        ltr_scores[(label,scheme)]=get_model(label,scheme,20261214).predict(Xm)
zl={k:zrace(v) for k,v in ltr_scores.items()}; zs=zrace(SEL)
for cid in cands:
    label,scheme,ws=cid.split("|"); w=1.0 if ws=="ltr" else float(ws[5:])
    if w==1.0: sc=ltr_scores[(label,scheme)]; um=False
    else: sc=w*zl[(label,scheme)]+(1-w)*zs; um=True
    for pn,(lo,hi) in periods.items():
        rids=races.rid[(races.date>=lo)&(races.date<=hi)].tolist()
        H,P,B=evalbox(sc,rids,um); lay=races.set_index("rid").loc[rids,"layer"].values
        d=metrics(H,P,lay); d["roi_excl_top1"]=excl(P,1); d["roi_excl_top3"]=excl(P,3)
        Hs,Ps,_=evalbox(SEL,rids,True)
        d["boot_vs_selpick"]=boot(races.set_index("rid").loc[rids,"date"].values,Hs,H,Ps,P)
        res.setdefault(cid,{})[pn]=d
        if pn=="1108_1214":
            per[cid+"_box"]=B; per[cid+"_hit"]=H; per[cid+"_pay"]=P
# seed stability for prereg winners
stab={}
need=sorted(set(S1["prereg"]["picks"].values()))
for cid in need:
    label,scheme,ws=cid.split("|"); w=1.0 if ws=="ltr" else float(ws[5:])
    out=[]
    for sd in [20261214,20261215,20261216]:
        ls=get_model(label,scheme,sd).predict(Xm)
        sc=ls if w==1.0 else w*zrace(ls)+(1-w)*zs
        row=dict(seed=sd)
        for pn,(lo,hi) in periods.items():
            rids=races.rid[(races.date>=lo)&(races.date<=hi)].tolist()
            H,P,_=evalbox(sc,rids,w!=1.0); row[pn]=dict(hits=int(H.sum()),roi=float(P.sum()/len(rids)/600*100))
        out.append(row)
    stab[cid]=out
Hs,Ps,Bs=evalbox(SEL,races.rid.tolist(),True)
per["selpick_box"]=Bs; per["selpick_hit"]=Hs; per["selpick_pay"]=Ps
per.to_csv(OUT+"/recent_per_race.csv",index=False)
json.dump(dict(selpick=selpick,candidates=res,seed_stability=stab,nan_imputed_cells=imp,build_check=chk,
               p0_missing_handling="P0欠損10開催日(120R)は前回再現検証と同じくP0=0で近似", graded_recent_selpick_score="o_scores PROD（重賞2R。キットprod_scoreとは別系統のため近似）"),
          open(OUT+"/step2_recent.json","w"),ensure_ascii=False,indent=1,default=str)
rows=[]
for cid,v in res.items():
    rows.append(dict(id=cid,h_all=v["1108_1214"]["hits"],roi_all=round(v["1108_1214"]["roi"],2),comp=round(v["1108_1214"]["composite"],2),
                     Y=v["1108_1214"]["Y"]["hits"],O=v["1108_1214"]["O_normal"]["hits"],G=v["1108_1214"]["O_graded"]["hits"],
                     h_sl=v["1121_1214"]["hits"],roi_sl=round(v["1121_1214"]["roi"],2)))
D=pd.DataFrame(rows).sort_values("comp",ascending=False); print(D.to_string())
print("stab",stab)
