#!/usr/bin/env python3
import json, pickle, itertools
from collections import defaultdict, Counter
import numpy as np, pandas as pd
OUT="outputs"; STAKE=600; SEED=20261206; NB=1000
B=pickle.load(open(f"{OUT}/base.pkl","rb"))["races"]
CD=pickle.load(open(f"{OUT}/candidates.pkl","rb")); CAND=CD["CAND"]
PER={"select":("2023-01-02","2024-12-31"),"confirm":("2025-01-01","2026-11-07"),
     "recent_1108_1214":("2026-11-08","2026-12-14"),"recent_1121_1214":("2026-11-21","2026-12-14")}
def inper(d,p): lo,hi=PER[p]; return lo<=d<=hi
paymap={r["rid"]:r["pays"] for r in B}
def pay_of(rid, box): return int(paymap[rid].get(tuple(sorted(box)),0))

# other-layer payoffs
def y_pay(r, nos2): return pay_of(r["rid"], r["box_nos2"] if nos2 else r["box_sel"])
names=list(CAND)
ORDER=["SEL_PICK"]+[n for n in names if n!="SEL_PICK"]

def build_rows(cand, nos2=False):
    rows=[]
    for r in B:
        if r["layer"]=="O_normal":
            box=CAND[cand][r["rid"]]; pay=pay_of(r["rid"],box); base=r["box_sel"]
            ch=int(box!=base)
        elif r["layer"]=="Y":
            pay=y_pay(r,nos2); ch=0
        else:
            pay=r["pay_sel"]; ch=0
        rows.append(dict(rid=r["rid"],date=r["date"],layer=r["layer"],pay=pay,hit=int(pay>0),changed=ch))
    return rows

def stats(rows):
    n=len(rows); pays=sorted([x["pay"] for x in rows if x["hit"]],reverse=True); P=sum(pays); h=len(pays)
    roi=P/(n*STAKE)*100 if n else 0.0
    return dict(races=n,hits=h,hit_rate_pct=round(h/n*100,2) if n else 0,pay=P,roi_pct=round(roi,2),
                composite=round(h+0.5*roi,3),
                avg_hit_pay=round(P/h,1) if h else None,
                median_hit_pay=float(np.median(pays)) if pays else None,
                roi_ex_top1_pct=round((P-sum(pays[:1]))/(n*STAKE)*100,2) if n else 0,
                roi_ex_top3_pct=round((P-sum(pays[:3]))/(n*STAKE)*100,2) if n else 0,
                box_changed=int(sum(x["changed"] for x in rows)))

def boot(base, alt):
    days=sorted(set(x["date"] for x in base)); di={d:k for k,d in enumerate(days)}
    G=np.zeros((len(days),5))
    for b,a in zip(base,alt): G[di[b["date"]]]+=(1,b["hit"],a["hit"],b["pay"],a["pay"])
    rng=np.random.default_rng(SEED); S=G[rng.integers(0,len(G),(NB,len(G)))].sum(1)
    dh=S[:,2]-S[:,1]; droi=(S[:,4]-S[:,3])/(S[:,0]*STAKE)*100
    T=G.sum(0)
    return dict(days=len(days),diff_hits=int(T[2]-T[1]),diff_hits_ci95=[float(np.percentile(dh,2.5)),float(np.percentile(dh,97.5))],
                diff_roi_pt=round(float((T[4]-T[3])/(T[0]*STAKE)*100),2),
                diff_roi_ci95=[round(float(np.percentile(droi,2.5)),2),round(float(np.percentile(droi,97.5)),2)])

ALL={}
for nos2 in (False,True):
    for c in ORDER: ALL[(c,nos2)]=build_rows(c,nos2)

def sub(rows,p,L=None): return [x for x in rows if inper(x["date"],p) and (L is None or x["layer"]==L)]

res={}
for c in ORDER:
    res[c]={}
    for p in PER:
        res[c][p]={}
        for tag,nos2 in (("s2",False),("nos2",True)):
            rows=ALL[(c,nos2)]
            o=sub(rows,p,"O_normal"); a=sub(rows,p)
            d=dict(O_normal=stats(o),ALL3=stats(a),layers={L:stats(sub(rows,p,L)) for L in ("Y","O_normal","O_graded")})
            if c!="SEL_PICK":
                d["boot_O_vs_SEL"]=boot(sub(ALL[("SEL_PICK",nos2)],p,"O_normal"),o)
                d["boot_ALL_vs_SEL"]=boot(sub(ALL[("SEL_PICK",nos2)],p),a)
            res[c][p][tag]=d

# selection
def selkey(c, metric):
    s=res[c]["select"]["s2"]["O_normal"]
    return (s[metric], s["hits"], -ORDER.index(c))
prereg = max(ORDER, key=lambda c: selkey(c,"roi_pct"))
prereg_comp = max(ORDER, key=lambda c: selkey(c,"composite"))
sel_table=sorted([dict(cand=c, **{k:res[c]["select"]["s2"]["O_normal"][k] for k in ("hits","roi_pct","composite","box_changed","avg_hit_pay")}) for c in ORDER], key=lambda x:-x["roi_pct"])
posthoc_conf = max(ORDER, key=lambda c: (res[c]["confirm"]["s2"]["O_normal"]["roi_pct"], res[c]["confirm"]["s2"]["O_normal"]["hits"]))
posthoc_conf_hits = max(ORDER, key=lambda c: (res[c]["confirm"]["s2"]["ALL3"]["hits"], res[c]["confirm"]["s2"]["ALL3"]["roi_pct"]))

# per-race csv
pr=[]
for i,r in enumerate(B):
    d=dict(date=r["date"],rid=r["rid"],layer=r["layer"])
    if r["layer"]=="O_normal":
        for c in ORDER:
            bx=CAND[c][r["rid"]]; d[f"{c}_box"]="-".join(map(str,sorted(bx))); d[f"{c}_pay"]=pay_of(r["rid"],bx)
    pr.append(d)
pd.DataFrame(pr).to_csv(f"{OUT}/per_race_boxes.csv",index=False)

out=dict(prereg_winner_by_select_O_roi=prereg, select_best_by_composite=prereg_comp,
         posthoc_best_confirm_O_roi=posthoc_conf, posthoc_best_confirm_ALL3_hits=posthoc_conf_hits,
         select_table_O=sel_table, gap_median_select=CD["GAP_MED"], train_info=CD["train_info"], results=res,
         periods={p:{L:sum(1 for r in B if inper(r["date"],p) and (L=="ALL" or r["layer"]==L)) for L in ("Y","O_normal","O_graded","ALL")} for p in PER})
json.dump(out,open(f"{OUT}/eval_raw.json","w"),ensure_ascii=False,indent=1,default=str)
print("prereg winner (select O ROI):",prereg,"| select composite best:",prereg_comp)
print("posthoc confirm O ROI best:",posthoc_conf,"| posthoc confirm ALL hits best:",posthoc_conf_hits)
for p in PER:
    print("\n=====",p)
    for c in ORDER:
        for tag in ("s2","nos2"):
            d=res[c][p][tag]; o=d["O_normal"]; a=d["ALL3"]
            bo=d.get("boot_O_vs_SEL",{}); ba=d.get("boot_ALL_vs_SEL",{})
            print(f"{c:16s}{tag:5s} O {o['hits']:3d}/{o['races']} roi {o['roi_pct']:6.2f} comp {o['composite']:7.3f} avg {o['avg_hit_pay']} chg {o['box_changed']:4d} | 3L {a['layers'] if 'layers' in a else ''} {a['hits']:3d}/{a['races']} roi {a['roi_pct']:6.2f} comp {a['composite']:7.3f}"
                  + (f" | dO h{bo['diff_hits']:+d} {bo['diff_hits_ci95']} roi{bo['diff_roi_pt']:+.2f} {bo['diff_roi_ci95']} | d3L h{ba['diff_hits']:+d} {ba['diff_hits_ci95']} roi{ba['diff_roi_pt']:+.2f} {ba['diff_roi_ci95']}" if bo else ""))
        if c=="SEL_PICK":
            for tag in ("s2","nos2"):
                print("   SEL layers",tag,{L:(v["hits"],v["roi_pct"]) for L,v in res[c][p][tag]["layers"].items()})
