import json, hashlib, pandas as pd, numpy as np
import matplotlib; matplotlib.use("Agg"); import matplotlib.pyplot as plt
OUT="outputs"
S=json.load(open(OUT+"/step1_summary.json")); T=json.load(open(OUT+"/step2_recent.json"))
C=pd.DataFrame(S["confirm"].values()).set_index("id")
prot_before=open(OUT+"/protected_before.txt").read()
paths=[l.split()[1] for l in prot_before.strip().splitlines()]
after="".join(hashlib.sha256(open(p,"rb").read()).hexdigest()+" "+p+"\n" for p in paths)
open(OUT+"/protected_after.txt","w").write(after)
same = after.strip()==prot_before.strip()
picks=S["prereg"]["picks"]; win=picks["axis1_composite"]
post_comp=C.composite.idxmax(); post_hits=C.hits.idxmax(); post_roi=C.roi.idxmax()
def row(cid):
    c=C.loc[cid]; a=T["candidates"][cid]["1108_1214"]; b=T["candidates"][cid]["1121_1214"]
    return dict(confirm=dict(Y=int(c.Y_hits),O=int(c.O_normal_hits),G=int(c.O_graded_hits),hits=int(c.hits),roi=float(c.roi),composite=float(c.composite),roi_excl_top1=float(c.roi_excl_top1),roi_excl_top3=float(c.roi_excl_top3),
        d_hits_vs_sel=int(c.boot_d_hits),d_hits_ci=c.boot_d_hits_ci,d_roi_pt=float(c.boot_d_roi_pt),d_roi_ci=c.boot_d_roi_ci),
        recent_1108_1214=a, recent_1121_1214=b)
summary=dict(title="LTR (lgb_xendcg_050) ROI-oriented redesign", repro=S["repro"], selpick_confirm=S["selpick_confirm"], prereg=S["prereg"],
  prereg_winner=win, prereg_winner_result=row(win),
  posthoc=dict(composite_best=post_comp, hits_best=post_hits, roi_best=post_roi, **{k:row(v) for k,v in dict(composite_best=post_comp,hits_best=post_hits,roi_best=post_roi).items()}),
  verdict=dict(rule="pre-registered AND confirmation 3-layer hits >= 262 (SEL_PICK 261 + 1)", prereg_confirm_hits=int(C.loc[win,"hits"]), passed=False),
  seed_stability=S["seed_stability"], recent_seed_stability=T["seed_stability"], leak=S["leak"],
  n_candidates=len(C), n_candidates_hits_ge262=int((C.hits>=262).sum()), n_candidates_roi_gt_selpick=int((C.roi>94.0714).sum()),
  selpick_recent=T["selpick"], recent_feature_notes=dict(nan_imputed_cells=T["nan_imputed_cells"], build_check=T["build_check"], p0=T["p0_missing_handling"], graded=T["graded_recent_selpick_score"]),
  protected_same=same, all_confirm={k:v for k,v in S["confirm"].items()})
json.dump(summary,open(OUT+"/summary.json","w"),ensure_ascii=False,indent=1,default=str)
fig,ax=plt.subplots(1,2,figsize=(13,5.5))
ax[0].scatter(C.hits,C.roi,c=["#D85A2A" if i==win else "#888" for i in C.index],s=30)
for k in {win,post_comp,post_hits,post_roi}: ax[0].annotate(k, (C.loc[k,"hits"],C.loc[k,"roi"]), fontsize=7)
ax[0].axvline(261,ls="--",c="k",lw=.8); ax[0].axhline(94.07,ls="--",c="k",lw=.8); ax[0].set_xlabel("confirm hits (3175R)"); ax[0].set_ylabel("confirm ROI %"); ax[0].set_title("Confirmation 2025-2026/11/07")
labs=["SEL_PICK",win,post_comp,"graded|hi15|ltr"]
x=np.arange(len(labs)); w=.27
ax[1].bar(x-w,[94.07,C.loc[win,"roi"],C.loc[post_comp,"roi"],C.loc["graded|hi15|ltr","roi"]],w,label="confirm ROI%",color="#221E18")
ax[1].bar(x,[38.12,T["candidates"][win]["1108_1214"]["roi"],T["candidates"][post_comp]["1108_1214"]["roi"],T["candidates"]["graded|hi15|ltr"]["1108_1214"]["roi"]],w,label="11/08-12/14 ROI%",color="#D85A2A")
ax[1].bar(x+w,[33.11,T["candidates"][win]["1121_1214"]["roi"],T["candidates"][post_comp]["1121_1214"]["roi"],T["candidates"]["graded|hi15|ltr"]["1121_1214"]["roi"]],w,label="11/21-12/14 ROI%",color="#C9B79C")
ax[1].set_xticks(x); ax[1].set_xticklabels(labs,fontsize=7,rotation=10); ax[1].legend(fontsize=8); ax[1].set_title("ROI by period")
fig.tight_layout(); fig.savefig(OUT+"/ltr_roi_chart.png",dpi=120)
print("protected same",same); print(after)
print(json.dumps({k:summary[k] for k in ["prereg_winner","posthoc","verdict","recent_seed_stability"]},ensure_ascii=False,default=str)[:5000])
