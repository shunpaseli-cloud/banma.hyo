#!/usr/bin/env python3
"""Build per-race base table (read-only reuse of v3_replay_20261108_1214 outputs):
orders/scores for SEL_PICK (>=4 O_H50, Y PROD s2, Y nos2), boxes, hits, payouts; 2023-01-02..2026-12-14."""
import json, math, itertools, pickle
from collections import defaultdict
import numpy as np, pandas as pd
SRC = "/home/workdir/banma-hyo/validations/v3_replay_20261108_1214/outputs"
DS = "/home/workdir/banma-hyo/data/banei_dataset_2023_20261214"
KIT = "/workspace/banma_band_winner_profiles/prevday_v2/kit"
OUT = "/home/workdir/banma-hyo/validations/o_normal_ev_box_20261220/outputs"
COEF = (0.7770628077596384, 0.48529863341640816, 0.3223385080660951)

Y = np.load(f"{SRC}/y_data_and_raw_20261214.npz", allow_pickle=True)
rid_y=Y["rid"]; u_y=Y["u"]; mem_y=Y["mem"]; hs_y=Y["hs"]; cu_y=Y["class_up"]
LAG_y=Y["LAG"]; S2_eff_y=Y["S2_eff"]; rawN,rawR,rawH=Y["N"],Y["R"],Y["H"]; fin_y=Y["fin"]
by_rid=defaultdict(list)
for i,r in enumerate(rid_y): by_rid[r].append(i)
by_rid={r:np.array(ix,dtype=int) for r,ix in by_rid.items()}
O_scores=json.load(open(f"{SRC}/o_scores_20261214.json"))
z_cu=np.zeros(len(rid_y))
for r,ix in by_rid.items():
    x=cu_y[ix]; ok=np.isfinite(x)
    if ok.sum()<2: continue
    m=x[ok].mean(); sd=x[ok].std()
    if sd>0: z_cu[ix]=np.where(ok,(x-m)/sd,0.0)
kit=pd.read_csv(f"{KIT}/races.csv")
yhat=dict(zip(kit["rid"],kit["pred_prevday_moisture"].astype(float)))
rp=pd.read_csv(f"{DS}/races_pre.csv")
mo=pd.read_csv(f"{DS}/race_moisture_official.csv")
df_m=rp[["rid","date","race_no","layer"]].merge(mo[["rid","official_moisture_pct"]],on="rid",how="left")
lbd=df_m.sort_values(["date","race_no"]).groupby("date")["official_moisture_pct"].last()
alld=list(lbd.index); prevL={alld[i]:float(lbd.iloc[i-1]) for i in range(1,len(alld))}
W_prev=json.load(open("/workspace/banma_moisture_review/work/weather_daily.json"))["prevrun_d1"]
bp=json.load(open("/home/workdir/banma-hyo/validations/sel_pick_deploy_20261217/repo/frontend/src/data/band_prevday.json"))["days"]
for _,row in df_m[df_m["date"]>="2026-11-08"].iterrows():
    d=row["date"]; L=prevL[d]
    p0=float(W_prev[d]["precipitation_sum"]) if d in W_prev else (float(bp[d]["P0_mm"]) if d in bp else 0.0)
    yhat[row["rid"]]=round(COEF[0]+COEF[1]*L+COEF[2]*math.log1p(p0),4)
pay_map=defaultdict(dict)
for _,row in pd.read_csv(f"{DS}/labels_trifecta_payouts_kitformat.csv").iterrows():
    cs=frozenset(int(x) for x in str(row["combo_set"]).split("-"))
    pay_map[row["rid"]][cs]=pay_map[row["rid"]].get(cs,0)+int(row["yen_per_100"])

def y_raw_vec(use_s2):
    raw=rawN.copy(); rc=(LAG_y>=1.8)&np.isfinite(rawR); raw[rc]=rawR[rc]
    if use_s2:
        hc=(S2_eff_y>=3.0)&np.isfinite(rawH); raw[hc]=rawH[hc]
    return raw
raw_s2=y_raw_vec(True); raw_nos2=y_raw_vec(False)
sel_y=[r for r in kit[(kit.period=="sel")&(kit.layer=="Y")].rid]
S0=np.maximum(raw_s2,0.001)-np.where(mem_y==1,0.0,0.05*np.minimum(hs_y,3.0))
SCALE_Y=float(np.median([np.std(S0[by_rid[r]]) for r in sel_y]))
SD_Y=float(np.std(z_cu[np.concatenate([by_rid[r] for r in sel_y])]))
sel_o=[r for r in kit[(kit.period=="sel")&(kit.layer=="O_normal")].rid]
SCALE_O=float(np.median([np.std([O_scores["PROD"][r][str(int(u))] for u in u_y[by_rid[r]]]) for r in sel_o]))
SD_O=float(np.std(z_cu[np.concatenate([by_rid[r] for r in sel_o])]))

def y_order(rid, raw_vec):
    ix=by_rid[rid]; raw=raw_vec[ix]
    S=np.maximum(raw,0.001)-np.where(mem_y[ix]==1,0.0,0.05*np.minimum(hs_y[ix],3.0))
    yh=yhat.get(rid,np.nan)
    if np.isfinite(yh) and yh>=2.7: S=S+0.5*SCALE_Y*z_cu[ix]/SD_Y
    S=np.where(np.isnan(S),0.0,S)
    u=u_y[ix]; mem=mem_y[ix]
    o=np.lexsort((u,-S))
    if np.any(mem==1): o=np.array([k for k in o if mem[k]==1]+[k for k in o if mem[k]!=1])
    return [int(u[k]) for k in o], [float(S[k]) for k in o]

def o_scores_sorted(rid, variant):
    ix=by_rid[rid]; u=u_y[ix]
    base=np.array([O_scores[variant][rid][str(int(uu))] for uu in u],dtype=float)
    yh=yhat.get(rid,np.nan)
    w=0.5 if (np.isfinite(yh) and yh>=2.5) else (0.25 if (np.isfinite(yh) and yh>=1.8) else 0.0)
    sc=base-w*SCALE_O*z_cu[ix]/SD_O
    # order by final score desc, ties by umaban (deterministic)
    o=np.lexsort((u,-sc))
    return [int(u[k]) for k in o],[float(sc[k]) for k in o], u, sc

# races list: kit sel+con plus >=2026-11-08
kr=kit[kit.period.isin(["sel","con"])]
recs=[]
for _,row in kr.iterrows():
    recs.append(dict(rid=row.rid,date=row.date,layer=row.layer,period=row.period,prod_hit=int(row.prod_hit),prod_pay=int(row.prod_pay)))
for _,row in rp[rp.date>="2026-11-08"].sort_values(["date","race_no"]).iterrows():
    recs.append(dict(rid=row.rid,date=row.date,layer=row.layer,period="recent",prod_hit=None,prod_pay=None))
graded_recent={"20261108-R11":frozenset([2,5,9]),"20261122-R11":frozenset([5,6,8])}

live=pd.read_csv("/home/workdir/banma-hyo/validations/losing_streak_20261215/outputs/race_level_live_20261108_1214.csv").set_index("rid")
out=[]
for rec in recs:
    rid=rec["rid"]; L=rec["layer"]; d=dict(rec)
    d["yhat"]=yhat.get(rid,np.nan)
    d["pays"]={tuple(sorted(k)):v for k,v in pay_map[rid].items()}
    ix=by_rid.get(rid)
    if ix is not None:
        d["umaban"]=[int(x) for x in u_y[ix]]; d["fin"]={int(u_y[i]):float(fin_y[i]) for i in ix}
    if L=="Y":
        o1,s1=y_order(rid,raw_s2); o2,s2=y_order(rid,raw_nos2)
        d["order_sel"]=o1; d["order_nos2"]=o2; d["score_sel"]=s1
        d["box_sel"]=frozenset(o1[:3]); d["box_nos2"]=frozenset(o2[:3])
    elif L=="O_normal":
        o,s,_,_=o_scores_sorted(rid,"O_H50"); op,sp,_,_=o_scores_sorted(rid,"PROD")
        d["order_sel"]=o; d["score_sel"]=s; d["order_prod"]=op; d["score_prod"]=sp
        d["box_sel"]=frozenset(o[:3]); d["box_prod"]=frozenset(op[:3])
    else:
        if rec["period"]=="recent":
            d["box_sel"]=graded_recent[rid]
        else:
            d["box_sel"]=None
    if d["box_sel"] is not None:
        d["pay_sel"]=int(pay_map[rid].get(d["box_sel"],0))
    else:
        d["pay_sel"]=rec["prod_pay"]
    if rid in live.index: d["live_box"]=live.loc[rid,"box"]; d["live_hit"]=int(live.loc[rid,"hit"]); d["live_pay"]=int(live.loc[rid,"pay"])
    out.append(d)
pickle.dump(dict(races=out,SCALE_O=SCALE_O,SD_O=SD_O),open(f"{OUT}/base.pkl","wb"))
# consistency
def summ(rows,key):
    res={}
    for L in ("Y","O_normal","O_graded","ALL"):
        s=[r for r in rows if L=="ALL" or r["layer"]==L]
        n=len(s); p=sum(key(r) for r in s); h=sum(1 for r in s if key(r)>0)
        res[L]=(n,h,round(p/(n*600)*100,2) if n else 0)
    return res
con=[r for r in out if r["period"]=="con"]
print("con n",len(con))
print("SEL_PICK",summ(con,lambda r:r["pay_sel"]))
def v3pay(r):
    if r["layer"]=="O_normal": return int(pay_map[r["rid"]].get(r["box_prod"],0))
    return r["pay_sel"]
print("v3",summ(con,v3pay))
def nos2(r):
    if r["layer"]=="Y": return int(pay_map[r["rid"]].get(r["box_nos2"],0))
    return r["pay_sel"]
print("SELnos2",summ(con,nos2))
rec_=[r for r in out if r["period"]=="recent"]
print("recent SEL",summ(rec_,lambda r:r["pay_sel"]), "nos2", summ(rec_,nos2))
print("recent live",summ(rec_,lambda r:r.get("live_pay",0)))
print("periods", pd.Series([r["period"] for r in out]).value_counts().to_dict())
print("graded con box None", sum(1 for r in con if r["layer"]=="O_graded"))
