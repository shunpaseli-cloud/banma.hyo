#!/usr/bin/env python3
"""Step1: LTR (lgb_xendcg_050) ROI-oriented redesign. Read-only experiment.
Selection protocol identical to existing LTR: inner time-ordered CV inside 2023-24
(2023 -> 2024H1, 2023-01..2024-06 -> 2024H2); frozen pick retrained on 2023-01-02..2024-12-31, confirm 2025-01-01..2026-11-07."""
import sys, os, json, time, pickle, hashlib
os.environ.setdefault("OMP_NUM_THREADS","1")
import numpy as np, pandas as pd, lightgbm as lgb
sys.path.insert(0,"/workspace/banma_alt_methods_20261214/ltr/scripts")
import ltrlib as L
from multiprocessing import Pool
OUTD="/home/workdir/banma-hyo/validations/ltr_roi_redesign_20261220"; OUT=OUTD+"/outputs"; MOD=OUTD+"/models"
SEED=20261214; NB=1000; BSEED=20261206
CFG=dict(family="lgb_xendcg",fs="FB",label="graded",scope="pooled",n=200,lr=0.05,leaves=15,mcs=100,id="lgb_xendcg_050")
T0=time.time()
def log(*a): print(time.strftime("%H:%M:%S"),*a,flush=True)

F,R=L.load(); K=L.kit(); COLS=L.featset("FB")
assert (F.ri.values[:-1]<=F.ri.values[1:]).all()
NR=len(R)
# race payout (trifecta, yen per 100) from kit races 'pays' string
def parse_pay(s):
    try: return float(sum(float(x.split(":")[1]) for x in str(s).split(";") if ":" in x))
    except Exception: return 0.0
RPAY=R.pays.map(parse_pay).values
# labels
F["rel_top3eq"]=F["rel_binary"].astype(int)

# ---------- SEL_PICK per-horse score (Y/O_normal from base.pkl score_sel; graded = prod_score) ----------
BASE=pickle.load(open("/home/workdir/banma-hyo/validations/o_normal_ev_box_20261220/outputs/base.pkl","rb"))["races"]
BD={r["rid"]:r for r in BASE}
SEL_SC=np.full(len(F),np.nan)
ridarr=F.rid.values; uarr=F.umaban.values
for k in range(len(F)):
    pass
idx_by_rid={}
for k,(rid,u) in enumerate(zip(ridarr,uarr)): idx_by_rid[(rid,int(u))]=k
for i in range(NR):
    rid=R.rid.values[i]; lay=R.layer.values[i]
    s,e=K.start[i],K.end[i]
    if lay=="O_graded":
        SEL_SC[s:e]=F.prod_score.values[s:e]
    else:
        b=BD[rid]; m=dict(zip(b["order_sel"],b["score_sel"]))
        for k in range(s,e): SEL_SC[k]=m.get(int(uarr[k]),np.nan)
log("features",len(COLS),"rows",len(F),"sel score nan",int(np.isnan(SEL_SC).sum()))

# ---------- weights (training races only; payout of that training race) ----------
def race_weight(scheme):
    p=RPAY; r=p/600.0
    if scheme=="none": w=np.ones(NR)
    elif scheme.startswith("log"):
        a=float(scheme[3:])/100; w=np.log1p(np.clip(r,0,200))**a; w=np.maximum(w,0.25)
    elif scheme=="sqrt": w=np.sqrt(np.clip(r,0,200)); w=np.maximum(w,0.25)
    elif scheme=="hi15": w=np.where(p>=10000,1.5,1.0)
    elif scheme=="hi20": w=np.where(p>=10000,2.0,1.0)
    return w/w.mean()
WEIGHTS=["none","log025","log050","log100","sqrt","hi15","hi20"]
LABELS=["graded","top3eq"]
BLENDS=[1.0,0.7,0.5,0.3]

def fit(label,scheme,tr,seed):
    lab=F["rel_"+label].values
    X=F.loc[tr,COLS].values.astype(np.float32); y=lab[tr]; ri=F.ri.values[tr]
    _,first,grp=np.unique(ri,return_index=True,return_counts=True)
    wr=race_weight(scheme); sw=wr[ri] if scheme!="none" else None
    m=lgb.LGBMRanker(objective="rank_xendcg",n_estimators=CFG["n"],learning_rate=CFG["lr"],num_leaves=CFG["leaves"],min_child_samples=CFG["mcs"],
                     subsample=0.8,subsample_freq=1,colsample_bytree=0.8,reg_lambda=1.0,random_state=seed,n_jobs=1,verbose=-1)
    m.fit(X,y,group=grp,sample_weight=sw)
    return m

def zrace(sc, races):
    out=np.full(len(sc),np.nan)
    for i in races:
        s,e=K.start[i],K.end[i]; x=sc[s:e]; x=np.nan_to_num(x,nan=np.nanmean(x) if np.isfinite(x).any() else 0.0)
        sd=x.std(); out[s:e]=(x-x.mean())/sd if sd>0 else 0.0
    return out

def boxes(score, idx, use_mem):
    u=F.umaban.values; mem=F.mem.values
    H=np.zeros(len(idx),int); P=np.zeros(len(idx),int); B=[]
    for j,i in enumerate(idx):
        s,e=K.start[i],K.end[i]; sc=np.nan_to_num(score[s:e],nan=-1e18); uu=u[s:e]
        o=np.lexsort((uu,-sc))
        if use_mem and R.layer.values[i]=="Y":
            mm=mem[s:e]; o=np.array([k for k in o if mm[k]==1]+[k for k in o if mm[k]!=1],dtype=int)
        box=sorted(int(x) for x in uu[o[:3]]); B.append("-".join(map(str,box)))
        t3=K.t3[i]
        if i in K.spec:
            pp=K.spec[i].get(frozenset(box),0); P[j]=pp; H[j]=1 if (pp>0 or (len(t3)>=3 and set(box)==set(t3))) else 0
        else:
            hh=len(t3)==3 and box==t3; H[j]=int(hh); P[j]=int(K.pay_t3[i]) if hh else 0
    return H,P,B

def selpick_boxes(idx): return boxes(SEL_SC, idx, True)

def cand_id(label,scheme,w):
    return f"{label}|{scheme}|"+("ltr" if w==1.0 else f"blend{w}")

def blend_score(ltr, w, races):
    if w==1.0: return ltr, False
    zl=zrace(ltr,races); zs=zrace(SEL_SC,races)
    return w*zl+(1-w)*zs, True

# ---------- jobs ----------
def cv_job(args):
    label,scheme=args; F_,R_=L.load(); res={}
    for k,((a,b),(c,d)) in enumerate(L.FOLDS):
        assert b<c and d<=L.SEL[1]
        m=fit(label,scheme,L.row_mask(a,b),SEED)
        pr=L.row_mask(c,d); sc=np.full(len(F),np.nan); sc[pr]=m.predict(F.loc[pr,COLS].values.astype(np.float32))
        res[k]=(sc, L.period_races(c,d))
    return (label,scheme),res

def metrics(H,P,lay):
    n=len(H); roi=P.sum()/n/600*100 if n else 0.0
    return dict(races=int(n),hits=int(H.sum()),roi=float(roi),composite=float(H.sum()+0.5*roi))

if __name__=="__main__":
    # ===== selection: inner CV 2023-24 =====
    jobs=[(l,s) for l in LABELS for s in WEIGHTS]
    with Pool(7) as pool: cvs=dict(pool.map(cv_job,jobs))
    log("cv done", round(time.time()-T0,1))
    val_idx=np.concatenate([L.period_races(*L.FOLDS[k][1]) for k in range(2)])
    vlay=R.layer.values[val_idx]
    Hs,Ps,_=selpick_boxes(val_idx)
    rows=[]
    store={}
    for (label,scheme),res in cvs.items():
        ltr=np.full(len(F),np.nan)
        for k in range(2):
            sc,_=res[k]; ltr=np.where(np.isnan(ltr),sc,ltr)
        vraces=np.concatenate([np.arange(K.start[i],K.end[i]) for i in val_idx])
        for w in BLENDS:
            sc,um=blend_score(ltr,w,val_idx)
            H,P,B=boxes(sc,val_idx,um)
            d=dict(id=cand_id(label,scheme,w),label=label,weight=scheme,w_ltr=w)
            d.update({"val_"+k:v for k,v in metrics(H,P,vlay).items()})
            for L_ in ["Y","O_normal","O_graded"]: d["val_"+L_]=int(H[vlay==L_].sum())
            rows.append(d); store[d["id"]]=(H,P)
    SEL_=pd.DataFrame(rows)
    Hs_,Ps_,_=selpick_boxes(val_idx)
    base_val=SEL_[SEL_.id=="graded|none|ltr"].iloc[0]
    selpick_val=metrics(Hs_,Ps_,vlay)
    log("base repro val hits",int(base_val.val_hits),"(existing lgb_xendcg_050 = 154)", "selpick val", selpick_val)
    thr=0.9*base_val.val_hits
    # axis 1 composite; axis 2 ROI with hits>=90% base; axis 3 hits
    a1=SEL_.sort_values(["val_composite","val_hits","id"],ascending=[False,False,True]).iloc[0]
    elig=SEL_[SEL_.val_hits>=thr]
    a2=elig.sort_values(["val_roi","val_hits","id"],ascending=[False,False,True]).iloc[0]
    a3=SEL_.sort_values(["val_hits","val_composite","id"],ascending=[False,False,True]).iloc[0]
    picks={"axis1_composite":a1.id,"axis2_roi":a2.id,"axis3_hits":a3.id}
    SEL_.sort_values("val_composite",ascending=False).to_csv(OUT+"/selection_all_candidates.csv",index=False)
    prereg=dict(protocol="inner time-ordered CV inside 2023-24 (2023->2024H1; 2023-01..2024-06->2024H2), identical to existing lgb_xendcg_050 selection",
                val_races=int(len(val_idx)),base_val_hits=int(base_val.val_hits),roi_axis_min_hits=float(thr),picks=picks,
                selpick_val=selpick_val,written=time.strftime("%Y-%m-%d %H:%M:%S %Z"))
    json.dump(prereg,open(OUT+"/prereg_picks.json","w"),ensure_ascii=False,indent=1)
    log("prereg",picks)

    # ===== confirm: train 2023-24, predict 2025-01-01..2026-11-07 =====
    tr=L.row_mask(*L.SEL); con_idx=L.period_races(*L.CON); clay=R.layer.values[con_idx]
    assert F.date.values[tr].max()<=L.SEL[1] and F.date.values[con_idx].min()>=L.CON[0]
    def train_all(label,scheme,seed,train_mask=tr):
        m=fit(label,scheme,train_mask,seed); pr=F.date.values>=L.CON[0]
        sc=np.full(len(F),np.nan); sc[pr]=m.predict(F.loc[pr,COLS].values.astype(np.float32)); return m,sc
    models={}; scores={}
    with Pool(7) as pool:
        res=pool.starmap(_dummy:=None or (lambda l,s: ((l,s),)+tuple(train_all(l,s,SEED))) if False else (lambda x:x), [])
    for l,s in jobs:
        m,sc=train_all(l,s,SEED); models[(l,s)]=m; scores[(l,s)]=sc
        m.booster_.save_model(f"{MOD}/ltr_{l}_{s}_seed{SEED}.txt")
    log("confirm models trained", round(time.time()-T0,1))
    # reproduction check vs existing boxes
    ex=pd.read_csv("/workspace/banma_alt_methods_20261214/ltr/outputs/confirm_per_race.csv").set_index("rid")
    H0,P0,B0=boxes(scores[("graded","none")],con_idx,False)
    exb=ex.loc[R.rid.values[con_idx],"lgb_xendcg_050_box"].values
    repro=dict(hits=int(H0.sum()),roi=float(P0.sum()/len(con_idx)/600*100),box_mismatch_vs_existing=int((np.array(B0)!=exb).sum()))
    log("repro",repro)
    HS,PS,BS=selpick_boxes(con_idx)
    BB=pd.read_csv("/home/workdir/banma-hyo/validations/roi_filter_selpick_20261220/outputs/races_bases.csv").set_index("rid")
    selchk=int((np.array(BS)!=BB.loc[R.rid.values[con_idx],"box_A"].values).sum())
    log("SEL_PICK confirm",int(HS.sum()),round(PS.sum()/len(con_idx)/600*100,3),"box mismatch vs races_bases",selchk)

    dates=R.date.values[con_idx]
    def excl_roi(H,P,k):
        order=np.argsort(-P); keep=np.ones(len(P),bool); keep[order[:k]]=False
        return float(P[keep].sum()/keep.sum()/600*100)
    def boot(Hb,Ha,Pb,Pa):
        days=sorted(set(dates)); di={d:k for k,d in enumerate(days)}; G=np.zeros((len(days),5))
        for d,a,b,c,e in zip(dates,Hb,Ha,Pb,Pa): G[di[d]]+=(1,a,b,c,e)
        S=G[np.random.default_rng(BSEED).integers(0,len(G),(NB,len(G)))].sum(1); T=G.sum(0)
        dh=S[:,2]-S[:,1]; dr=S[:,4]/S[:,0]/6 - S[:,3]/S[:,0]/6
        q=lambda x:[float(np.percentile(x,2.5)),float(np.percentile(x,97.5))]
        return dict(days=len(days),d_hits=int(T[2]-T[1]),d_hits_ci=q(dh),p_hits_gt=float(((dh<=0).sum()+1)/(NB+1)),
                    d_roi_pt=float(T[4]/T[0]/6-T[3]/T[0]/6),d_roi_ci=q(dr),p_roi_gt=float(((dr<=0).sum()+1)/(NB+1)))
    per=pd.DataFrame(dict(rid=R.rid.values[con_idx],date=dates,layer=clay,selpick_box=BS,selpick_hit=HS,selpick_pay=PS))
    conf={}
    for (label,scheme),ltr in scores.items():
        for w in BLENDS:
            cid=cand_id(label,scheme,w); sc,um=blend_score(ltr,w,con_idx)
            H,P,B=boxes(sc,con_idx,um)
            d=dict(id=cid,label=label,weight=scheme,w_ltr=w)
            for L_ in ["Y","O_normal","O_graded"]:
                d[L_+"_hits"]=int(H[clay==L_].sum()); d[L_+"_n"]=int((clay==L_).sum()); d[L_+"_roi"]=float(P[clay==L_].sum()/max((clay==L_).sum(),1)/600*100)
            d.update(metrics(H,P,clay)); d["roi_excl_top1"]=excl_roi(H,P,1); d["roi_excl_top3"]=excl_roi(H,P,3)
            d["avg_hit_pay"]=float(P[H==1].mean()) if H.sum() else 0.0
            d["box_changed_vs_selpick"]=int((np.array(B)!=np.array(BS)).sum())
            d.update({"boot_"+k:v for k,v in boot(HS,H,PS,P).items()})
            conf[cid]=d; per[cid+"_box"]=B; per[cid+"_hit"]=H; per[cid+"_pay"]=P
    per.to_csv(OUT+"/confirm_per_race.csv",index=False)
    sel_conf=metrics(HS,PS,clay); sel_conf.update({L_+"_hits":int(HS[clay==L_].sum()) for L_ in ["Y","O_normal","O_graded"]})
    sel_conf.update(roi_excl_top1=excl_roi(HS,PS,1),roi_excl_top3=excl_roi(HS,PS,3))

    # ===== seed stability for prereg winners + base =====
    seeds=[20261214,20261215,20261216]; stab={}
    need=sorted(set(picks.values())|{"graded|none|ltr"})
    for cid in need:
        label,scheme,ws=cid.split("|"); w=1.0 if ws=="ltr" else float(ws[5:])
        out=[]
        for sd in seeds:
            if sd==SEED: m_sc=scores[(label,scheme)]
            else:
                m=fit(label,scheme,tr,sd); pr=F.date.values>=L.CON[0]
                m_sc=np.full(len(F),np.nan); m_sc[pr]=m.predict(F.loc[pr,COLS].values.astype(np.float32))
                m.booster_.save_model(f"{MOD}/ltr_{label}_{scheme}_seed{sd}.txt")
            sc,um=blend_score(m_sc,w,con_idx); H,P,_=boxes(sc,con_idx,um)
            out.append(dict(seed=sd,hits=int(H.sum()),roi=float(P.sum()/len(con_idx)/600*100)))
        stab[cid]=out
    log("stability done", round(time.time()-T0,1))

    # ===== leak check: scramble results (fin labels + payouts) of all races dated >= 2025-01-01 =====
    rng=np.random.default_rng(7)
    F2=F.copy(); m25=F2.date.values>="2025-01-01"
    # shuffle fin within each race
    for col in ("fin","rel_graded","rel_binary","rel_top3eq"):
        v=F2[col].values.copy()
        for i in np.where(R.date.values>="2025-01-01")[0]:
            s,e=K.start[i],K.end[i]; v[s:e]=rng.permutation(v[s:e])
        F2[col]=v
    RPAY_orig=RPAY.copy(); r25=R.date.values>="2025-01-01"; RPAY[r25]=rng.permutation(RPAY[r25])
    keepF=L._F; L._F=F2
    leak={}
    for cid in need:
        label,scheme,ws=cid.split("|"); w=1.0 if ws=="ltr" else float(ws[5:])
        m=fit(label,scheme,tr,SEED); pr=F.date.values>=L.CON[0]
        sc=np.full(len(F),np.nan); sc[pr]=m.predict(F.loc[pr,COLS].values.astype(np.float32))
        scb,um=blend_score(sc,w,con_idx); _,_,B=boxes(scb,con_idx,um)
        _,_,B0c=boxes(blend_score(scores[(label,scheme)],w,con_idx)[0],con_idx,um)
        leak[cid]=dict(max_abs_score_diff=float(np.nanmax(np.abs(sc-scores[(label,scheme)]))),box_changed=int((np.array(B)!=np.array(B0c)).sum()))
    L._F=keepF; RPAY[:]=RPAY_orig
    log("leak",leak)
    summary=dict(repro=repro,selpick_confirm=sel_conf,selpick_box_mismatch_vs_races_bases=selchk,prereg=prereg,
                 confirm=conf,seed_stability=stab,leak=leak,weights=WEIGHTS,labels=LABELS,blends=BLENDS,
                 note_moisture="FB includes race official_moisture_pct (NAR official measured moisture) - pre-race publication timing to be confirmed",
                 elapsed_sec=round(time.time()-T0,1))
    json.dump(summary,open(OUT+"/step1_summary.json","w"),ensure_ascii=False,indent=1,default=str)
    C=pd.DataFrame(conf.values()).sort_values("composite",ascending=False); C.to_csv(OUT+"/confirm_all_candidates_POSTHOC.csv",index=False)
    print(C[["id","Y_hits","O_normal_hits","O_graded_hits","hits","roi","composite","roi_excl_top1"]].head(60).to_string())
    log("done")
