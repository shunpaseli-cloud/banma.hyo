#!/usr/bin/env python3
"""Step2: build 11/08..12/14 feature table (point-in-time, past results only) and score recent periods with step1 models."""
import sys, os, json, pickle, datetime
os.environ.setdefault("OMP_NUM_THREADS","1")
import numpy as np, pandas as pd, lightgbm as lgb
from collections import defaultdict
sys.path.insert(0,"/workspace/banma_alt_methods_20261214/ltr/scripts")
import ltrlib as L
OUTD="/home/workdir/banma-hyo/validations/ltr_roi_redesign_20261220"; OUT=OUTD+"/outputs"; MOD=OUTD+"/models"
DS="/home/workdir/banma-hyo/data/banei_dataset_2023_20261214"
F,R=L.load(); COLS=L.featset("FB")
E=pd.read_csv(f"{DS}/entries_pre.csv",low_memory=False)
LB=pd.read_csv(f"{DS}/labels_results_horse.csv",low_memory=False)
BW=pd.read_csv(f"{DS}/entries_raceday_bodyweight.csv")
RP=pd.read_csv(f"{DS}/races_pre.csv")
MO=pd.read_csv(f"{DS}/race_moisture_official.csv")
UNI=json.load(open("/home/workdir/banma-hyo/validations/v3_replay_20261108_1214/outputs/races_unified_20261214.json"))
cv={r["rid"]:r.get("cval") for r in UNI}
H=E[["rid","date","race_no","horse_no","gate","derived_horse_identity","birth_date","sex","age","coat","sire","dam","damsire","trainer","owner","sled_weight_kg"]].copy()
H=H.merge(LB[["rid","horse_no","label_finish","label_status","label_actual_starter","label_finish_time_raw"]],on=["rid","horse_no"],how="left")
H=H.merge(BW[["rid","horse_no","raceday_body_weight_kg","raceday_body_weight_change_kg"]],on=["rid","horse_no"],how="left")
H=H.merge(RP[["rid","layer"]],on="rid",how="left")
H["hid"]=H.derived_horse_identity.astype(str)
H["cval"]=H.rid.map(cv).astype(float)
H["moist"]=H.rid.map(MO.set_index("rid").official_moisture_pct).astype(float)
def tsec(s):
    s=str(s or "").strip()
    if ":" in s:
        try:
            m,rest=s.split(":"); return int(m)*60+float(rest)
        except Exception: return np.nan
    if s.isdigit() and len(s)==4: return int(s[0])*60+int(s[1:3])+int(s[3])/10
    return np.nan
H["t"]=H.label_finish_time_raw.map(tsec)
H["starter"]=H.label_actual_starter.astype(str).str.lower().isin(["true","1"])
H=H.sort_values(["date","race_no","horse_no"]).reset_index(drop=True)
tw=H[H.starter].groupby("rid").t.min(); H["tw"]=H.rid.map(tw)
H["gap"]=(H.t-H.tw)/H.tw
fs=H[H.starter].groupby("rid").size(); H["field_n"]=H.rid.map(fs)
BASE=pickle.load(open("/home/workdir/banma-hyo/validations/o_normal_ev_box_20261220/outputs/base.pkl","rb"))["races"]
BD={b["rid"]:b for b in BASE}
recent_rids=sorted({b["rid"] for b in BASE if b["period"]=="recent"})
rec=H[(H.date>="2026-11-08")&(H.date<="2026-12-14")&H.starter].copy()
rec=rec[rec.rid.isin(recent_rids)]
print("recent races",rec.rid.nunique(),"of",len(recent_rids),"rows",len(rec))
Hh=H[H.starter].copy()
hist=defaultdict(list)
for r in Hh.itertuples(): hist[r.hid].append(r)
feat={}
for hid,Lr in hist.items():
    Lr=sorted(Lr,key=lambda r:(r.date,r.race_no))
    for i,r in enumerate(Lr):
        pr=Lr[:i][::-1]; d={}
        d["prev_time_gap1"]=pr[0].gap if pr else np.nan
        g=[p.gap for p in pr[:3] if np.isfinite(p.gap)]
        d["prev_time_gap3mean"]=np.mean(g) if g else np.nan
        d["prev_time_sec"]=pr[0].t if pr else np.nan
        d["days_since_last"]=(datetime.date.fromisoformat(r.date)-datetime.date.fromisoformat(pr[0].date)).days if pr else np.nan
        ws=[p.raceday_body_weight_kg for p in pr if np.isfinite(p.raceday_body_weight_kg)]
        d["prev_body_weight"]=ws[0] if ws else np.nan
        d["bw_last_change"]=ws[0]-ws[1] if len(ws)>1 else np.nan
        d["bw_trend3"]=ws[0]-np.mean(ws[1:4]) if len(ws)>1 else np.nan
        pc=pr[0].cval if pr else np.nan
        if pr and np.isfinite(pc) and np.isfinite(r.cval):
            d["class_up"]=1.0 if r.cval<pc else 0.0; d["class_down"]=1.0 if r.cval>pc else 0.0
        else:
            d["class_up"]=0.0 if not pr else np.nan; d["class_down"]=0.0 if not pr else np.nan
        def nf(p):
            n=p.field_n
            if p.label_status in ("did_not_finish","disqualified") or not np.isfinite(p.label_finish): return 0.0
            return (n-p.label_finish)/(n-1) if n>1 else np.nan
        nfs=[nf(p) for p in pr]
        d["top3_streak"]=0.0
        for p in pr:
            if np.isfinite(p.label_finish) and p.label_finish<=3 and p.label_status=="finished": d["top3_streak"]+=1
            else: break
        v=[x for x in nfs if np.isfinite(x)]
        d["form_slope"]=v[0]-np.mean(v[1:4]) if len(v)>=2 else np.nan
        feat[(r.rid,int(r.horse_no))]=d
HF=pd.DataFrame([dict(rid=k[0],umaban=k[1],**v) for k,v in feat.items()])
K=30.0
cats=["sire","damsire","dam","trainer","owner","coat"]
T=Hh.copy()
T["y_top3"]=((T.label_finish<=3)&(T.label_status=="finished")).astype(float); T["y_win"]=((T.label_finish==1)&(T.label_status=="finished")).astype(float)
ex3=(T.y_top3-3.0/T.field_n).values; exw=(T.y_win-1.0/T.field_n).values; wet=(T.moist>=1.8).values
S3={c:defaultdict(float) for c in cats}; N3={c:defaultdict(float) for c in cats}; SW={c:defaultdict(float) for c in cats}; NW={c:defaultdict(float) for c in cats}
SX={c:defaultdict(float) for c in cats}; NX={c:defaultdict(float) for c in cats}
te={}
order=np.argsort(T.date.values,kind="stable"); dts=T.date.values[order]; i=0
cols_c={c:T[c].astype(str).values for c in cats}
rids=T.rid.values; nos=T.horse_no.values
while i<len(order):
    j=i
    while j<len(order) and dts[j]==dts[i]: j+=1
    ix=order[i:j]
    for k in ix:
        d={}
        for c in cats:
            key=cols_c[c][k]; n=N3[c][key]; d[f"te_top3_{c}"]=S3[c][key]/(n+K)
            if c in ("sire","trainer"): d[f"te_win_{c}"]=SW[c][key]/(NW[c][key]+K)
            if c in ("sire","damsire","trainer"): d[f"te_top3wet_{c}"]=SX[c][key]/(NX[c][key]+K)
        te[(rids[k],int(nos[k]))]=d
    for k in ix:
        for c in cats:
            key=cols_c[c][k]; S3[c][key]+=ex3[k]; N3[c][key]+=1; SW[c][key]+=exw[k]; NW[c][key]+=1
            if wet[k]: SX[c][key]+=ex3[k]; NX[c][key]+=1
    i=j
TE=pd.DataFrame([dict(rid=k[0],umaban=k[1],**v) for k,v in te.items()])
sys.path.insert(0,"/workspace/banma_exp_high_moisture/scripts")
import hm_feats
moist_map=MO.set_index("rid").official_moisture_pct.astype(float).to_dict()
elo=hm_feats.build(UNI,moist_map)
ELO=pd.DataFrame([dict(rid=k[0],umaban=k[1],elo_calc=v["elo"]) for k,v in elo.items()])
hr=json.load(open("/home/workdir/banma-hyo/validations/v3_replay_20261108_1214/outputs/horse_rows_20261214.json"))
HR=pd.DataFrame([dict(rid=r["rid"],umaban=int(r["u"]),mem_h=r["mem"],**{"h_"+k:v for k,v in zip(hr["features"],r["x"])}) for r in hr["rows"]])
cf=json.load(open("/home/workdir/banma-hyo/validations/o_normal_ev_box_20261220/outputs/card_features_20261214.json"))
CF=pd.DataFrame([dict(rid=rid,umaban=int(u),**{"c_"+k:v for k,v in row.items()}) for rid,x in cf.items() for u,row in x["rows"].items()])
X=rec[["rid","date","race_no","horse_no","gate","birth_date","layer","hid"]].rename(columns={"horse_no":"umaban"})
X["umaban"]=X.umaban.astype(int)
X=X.merge(HR,on=["rid","umaban"],how="left").merge(CF,on=["rid","umaban"],how="left").merge(HF,on=["rid","umaban"],how="left")
X=X.merge(TE,on=["rid","umaban"],how="left").merge(ELO,on=["rid","umaban"],how="left")
X["layer"]=X.rid.map({r:BD[r]["layer"] for r in recent_rids})
hist_cols=["prev_time_gap1","prev_time_gap3mean","prev_time_sec","days_since_last","prev_body_weight","bw_last_change","bw_trend3","class_up","class_down","top3_streak","form_slope"]+[c for c in COLS if c.startswith("te_")]
ov=F[(F.date>="2026-10-01")][["rid","umaban","elo"]+hist_cols].copy()
ov=ov.merge(HF,on=["rid","umaban"],suffixes=("","_r")).merge(TE,on=["rid","umaban"],suffixes=("","_r")).merge(ELO,on=["rid","umaban"],how="left")
ovchk={}
for c in hist_cols:
    a=ov[c].astype(float); b=ov[c+"_r"].astype(float); ok=a.notna()&b.notna()
    ovchk[c]=dict(n=int(ok.sum()),agree=float(np.mean(np.isclose(a[ok],b[ok],rtol=1e-3,atol=1e-3))),corr=float(np.corrcoef(a[ok],b[ok])[0,1]) if ok.sum()>2 and b[ok].std()>0 and a[ok].std()>0 else None,nan_kit=float(a.isna().mean()),nan_rebuilt=float(b.isna().mean()))
a=ov.elo.astype(float); b=ov.elo_calc.astype(float); ok=a.notna()&b.notna()
ovchk["elo"]=dict(n=int(ok.sum()),agree=float(np.mean(np.isclose(a[ok],b[ok],rtol=1e-3,atol=1e-3))),corr=float(np.corrcoef(a[ok],b[ok])[0,1]))
for k,v in ovchk.items(): print("overlap",k,{kk:(round(vv,4) if isinstance(vv,float) else vv) for kk,vv in v.items()})
M=pd.DataFrame(index=X.index)
M["rid"]=X.rid; M["date"]=X.date; M["layer"]=X.layer; M["umaban"]=X.umaban
M["mem"]=X.mem_h.fillna(0)
direct={"age":"h_age","sex_male":"h_sex_male","sex_gelding":"h_sex_gelding","sled_weight":"h_sled_weight","sled_rel":"c_w_rel","sled_change_prev":"h_sled_change_prev",
 "sled_change_vs_last3mean":"h_sled_change_vs_last3mean","sled_vs_best_top3":"c_w_minus_best_top3","last5_fin_mean":"h_last5_fin_mean","last5_fin_std":"h_last5_fin_std",
 "horse_prev_fin_mean":"h_horse_prev_fin_mean","horse_win_rate_10":"h_horse_win_rate_10","horse_starts":"h_horse_starts","gate_card":"h_gate",
 "v3_jockey_count":"h_jockey_count","v3_same_jockey_n":"h_same_jockey_n","v3_same_jockey_fin_mean":"h_same_jockey_fin_mean","v3_horse_win_streak":"h_horse_win_streak",
 "v3_jockey_win_streak":"h_jockey_win_streak","v3_jockey_win_rate_100":"h_jockey_win_rate_100","v3_sled_rel_band":"c_w_rel",
 "v3_same_moist_bucket_n":"h_same_moist_bucket_n","v3_same_moist_bucket_fin_mean":"h_same_moist_bucket_fin_mean","race_lag":"h_est_moist"}
for c,s in direct.items(): M[c]=pd.to_numeric(X[s],errors="coerce")
M["form_last1"]=1.0-pd.to_numeric(X.c_form_last1,errors="coerce")
M["birth_month"]=pd.to_numeric(X.birth_date.astype(str).str[4:6],errors="coerce")
for c in hist_cols: M[c]=pd.to_numeric(X[c],errors="coerce")
M["elo"]=X.elo_calc
M["race_field"]=M.groupby("rid").umaban.transform("count").astype(float)
M["R_field"]=1.29593007*M.race_field-12.14103189
M["R_race_no"]=0.28998829*X.race_no.astype(float)-1.89210253
cvr=X.rid.map(cv).astype(float)
cm=pd.read_csv('/workspace/banma_band_winner_profiles/outputs/horse_features.csv.gz',usecols=['rid','class_val']).drop_duplicates('rid').class_val.mean()
imputed={}
if cvr.isna().any(): imputed["R_class_val(cval欠損→平均)"]=int(X.rid[cvr.isna()].nunique())
cvr=cvr.fillna(cm)
M["R_class_val"]=0.46126313*cvr-2.04986309
M["race_official_moisture_pct"]=X.rid.map(moist_map).astype(float)
M["race_pred_prevday_moisture"]=X.rid.map({r:BD[r]["yhat"] for r in recent_rids}).astype(float)
lbd=MO.sort_values(["date","race_no"]).groupby("date").official_moisture_pct.last()
alld=list(lbd.index); prevL={alld[k]:float(lbd.iloc[k-1]) for k in range(1,len(alld))}
date_of=X.drop_duplicates("rid").set_index("rid").date.to_dict()
Lv=X.rid.map(lambda r: prevL.get(date_of[r],np.nan)).astype(float)
M["race_prev_meeting_last_L"]=Lv
def lin(c,x):
    a=F[c].astype(float); x=pd.Series(np.asarray(x,dtype=float)); ok=a.notna()&x.notna()
    A=np.vstack([x[ok],np.ones(ok.sum())]).T; return np.linalg.lstsq(A,a[ok],rcond=None)[0]
co=lin("R_prev_meeting_last_moisture",F.race_prev_meeting_last_L.values); M["R_prev_meeting_last_moisture"]=co[0]*Lv+co[1]
bp=json.load(open("/home/workdir/banma-hyo/validations/sel_pick_deploy_20261217/repo/frontend/src/data/band_prevday.json"))["days"]
Wp=json.load(open("/workspace/banma_moisture_review/work/weather_daily.json"))["prevrun_d1"]
def p0(d):
    if d in bp and bp[d].get("P0_mm") is not None: return float(bp[d]["P0_mm"])
    if d in Wp: return float(Wp[d]["precipitation_sum"])
    return np.nan
P0=X.date.map(p0).astype(float)
raw0=F.rid.map(R.set_index("rid").fc_prevday_P0_mm).astype(float)
ok=raw0.notna(); A=np.vstack([raw0[ok],np.ones(ok.sum())]).T; co0=np.linalg.lstsq(A,F.R_fc_prevday_P0_mm[ok],rcond=None)[0]
M["R_fc_prevday_P0_mm"]=co0[0]*P0+co0[1]
selmask=F.date<="2024-12-31"
p0miss=M.R_fc_prevday_P0_mm.isna()
if p0miss.any():
    M.loc[p0miss,"R_fc_prevday_P0_mm"]=F.loc[selmask,"R_fc_prevday_P0_mm"].mean(); imputed["R_fc_prevday_P0_mm(選定期間平均)"]=int(M.loc[p0miss,"rid"].nunique())
M["R_fc_prevday_P1_mm"]=F.loc[selmask,"R_fc_prevday_P1_mm"].mean(); imputed["R_fc_prevday_P1_mm(選定期間平均)"]=int(M.rid.nunique())
M["month"]=pd.to_datetime(M.date).dt.month; M["winter"]=M.month.isin([12,1,2]).astype(int)
M["layer_code"]=M.layer.map({"Y":0,"O_normal":1,"O_graded":2}).astype(float)
print("recent rows",len(M),"races",M.rid.nunique(), "imputed", imputed)
cc=[]
for nm,e in {"lag*cu":F.race_lag*F.class_up,"off*cu":F.race_official_moisture_pct*F.class_up,"yhat*cu":F.race_pred_prevday_moisture*F.class_up,
             "(lag>=1.8)*cu":(F.race_lag>=1.8).astype(float)*F.class_up,"(off>=1.8)*cu":(F.race_official_moisture_pct>=1.8).astype(float)*F.class_up}.items():
    ok=e.notna()&F.v3_wet_x_class_up.notna(); cc.append((round(float(np.mean(np.isclose(e[ok],F.v3_wet_x_class_up[ok]))),4),round(float(np.corrcoef(e[ok],F.v3_wet_x_class_up[ok])[0,1]),3),nm))
print("v3_wet_x_class_up",sorted(cc,reverse=True), F.v3_wet_x_class_up.value_counts().head(5).to_dict())
M.to_pickle(OUT+"/recent_features_partial.pkl")
json.dump(dict(overlap_check=ovchk,imputed=imputed,p0_missing_dates=sorted(set(X.date[p0miss.values]))),open(OUT+"/recent_build_check.json","w"),indent=1,default=str)
