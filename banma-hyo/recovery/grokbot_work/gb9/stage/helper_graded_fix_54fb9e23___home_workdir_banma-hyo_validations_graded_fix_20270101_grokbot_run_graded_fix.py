#!/usr/bin/env python3
"""重賞立て直し検証（分析のみ）。1月1日 Grok Bot。
入力は既存キャッシュの読み取りのみ。出力は graded_fix_20270101_grokbot/ に新規作成。"""
import pandas as pd, numpy as np, json, itertools, os, sys
V="/home/workdir/banma-hyo/validations/"
OUT=V+"graded_fix_20270101_grokbot/"
m=pd.read_pickle(V+"dug_data_effect_20270101/horse_features.pkl")
m["date"]=m["date_x"].astype(str)
race=pd.read_csv(V+"missed_horse_profile_20270101/race_dataset.csv")
base=pd.read_csv(V+"adjusted_time_salvage_20261228/baseline_race_outcomes.csv",encoding="utf-8-sig")
race["pays_l"]=race.pays.map(json.loads)
race=race.merge(base[["rid","zero"]].rename(columns={"zero":"zero_file"}),on="rid")
race["date"]=race.date.astype(str)
race["fwd"]=race.half>="2024前半"
race["split"]=np.where(race.year==2023,"select_only","S"+race.year.astype(str))
PAYS={r.rid:[(tuple(int(x) for x in c),float(p)) for c,p in r.pays_l] for r in race.itertuples()}
m["placed"]=((m.finish<=3)).astype(int)
PLACED=m[m.placed==1].groupby("rid").umaban.apply(lambda s:set(int(x) for x in s)).to_dict()
TOP3SET={r.rid:set(json.loads(r.top3set)) for r in race.itertuples()}
BASEBOX=m[m.in_box==1].groupby("rid").umaban.apply(lambda s:tuple(sorted(int(x) for x in s))).to_dict()

# ---------- features ----------
def race_z(s):
    g=s.groupby(m.rid); mu=g.transform("mean"); sd=g.transform("std")
    return ((s-mu)/sd).where(sd>0,0.0).fillna(0.0)
def pct_rank(s):
    r=s.groupby(m.rid).rank(method="average"); n=s.groupby(m.rid).transform(lambda x:x.notna().sum())
    return ((r-1)/(n-1)).where(n>1,0.5)
m["score_z"]=race_z(m.score)
# 2019-2021 走歴（発走後情報だが、2023年以降のレースから見ると全て過去）
H=pd.read_csv("/home/workdir/banma-v2-rebuild/share_for_lambda/history_2019_2021.csv",encoding="utf-8-sig")
H=H[(H.parse_flag.isna())|(H.parse_flag!="cancelled_race")]
H["fin"]=pd.to_numeric(H.finish,errors="coerce")
H["fs"]=pd.to_numeric(H.field_size_started,errors="coerce")
H["fin_pct"]=(H.fin-1)/(H.fs-1)
hg=H.groupby("horse").agg(h19_starts=("rid","size"),h19_top3=("fin",lambda x:(x<=3).sum()),h19_win=("fin",lambda x:(x==1).sum()),h19_fin_pct=("fin_pct","mean"),h19_maxsled=("sled_weight","max"))
hg["h19_top3_rate"]=hg.h19_top3/hg.h19_starts; hg["h19_win_rate"]=hg.h19_win/hg.h19_starts
m=m.merge(hg[["h19_starts","h19_top3_rate","h19_win_rate","h19_fin_pct","h19_maxsled"]],left_on="horse",right_index=True,how="left")
m["h19_fin_good"]=-m.h19_fin_pct
# 過去の重賞成績（2023年1月2日以降、当該日より前のみ）
gm=m[m.layer=="重賞"][["horse","date","placed","finish"]].copy()
rows=[]
for hz,d in m[m.layer=="重賞"].groupby("horse"):
    pass
gstarts={};gtop3={}
gsorted=gm.sort_values("date")
hist_by_horse={}
for r in gsorted.itertuples():
    hist_by_horse.setdefault(r.horse,[]).append((r.date,int(r.placed)))
def g_feat(h,d):
    L=[p for (dd,p) in hist_by_horse.get(h,[]) if dd<d]
    return len(L),(sum(L)+0.5)/(len(L)+1.5)   # 縮小した3着内率
gf=[g_feat(h,d) for h,d in zip(m.horse,m.date)]
m["g_starts"]=[a for a,b in gf]; m["g_top3_rate"]=[b for a,b in gf]
# 全走の過去最大ばんえい重量（2023以降、当該日より前）: 重い荷物の経験
m=m.sort_values(["horse","date"])
m["prev_maxsled"]=m.groupby("horse").sled.transform(lambda s:s.shift(1).cummax())
m["sled_vs_max"]=m.sled-m.prev_maxsled
m=m.sort_values(["rid","model_rank","umaban"]).reset_index(drop=True)
FEATS=["pt_best3_time","pt_prev_time","h_top3_sh","j_top3_sh","career_top3_rate","career_win_rate","jockey_top3_rate",
       "hist_top3_rate","h19_top3_rate","h19_win_rate","h19_fin_good","h19_starts","g_top3_rate","g_starts","age","sled","sled_vs_max","form_rank_pct","ti_best5"]
H19=["h19_top3_rate","h19_win_rate","h19_fin_good","h19_starts","hist_top3_rate"]
for f in FEATS: m["p_"+f]=pct_rank(m[f])
G=m[m.layer=="重賞"].copy()
GR=race[race.layer=="重賞"].set_index("rid")
grids=list(GR.index)

# ---------- 評価 ----------
def tickets_box(h):
    return set(itertools.permutations(h,3))
def evalt(rid,tk,horses):
    pay=sum(p for c,p in PAYS[rid] if c in tk)
    zero_f=int(len(set(horses)&PLACED.get(rid,set()))==0)
    zero_t=int(len(set(horses)&TOP3SET[rid])==0)
    return dict(stake=100*len(tk),pay=pay,hit=int(pay>0),zero=zero_f,zero_t3=zero_t)

BASEREC={}
for rid in race.rid:
    hb=BASEBOX[rid]; BASEREC[rid]=evalt(rid,tickets_box(hb),hb)
br=race.rid.map(lambda r:BASEREC[r]["hit"]); race["b_hit"]=br; race["b_pay"]=race.rid.map(lambda r:BASEREC[r]["pay"])
race["b_zero"]=race.rid.map(lambda r:BASEREC[r]["zero"]); race["b_zero_t3"]=race.rid.map(lambda r:BASEREC[r]["zero_t3"])

def metrics(df,stake="stake",pay="pay",hit="hit",zero="zero"):
    n=len(df); st=df[stake].sum(); py=df[pay].sum()
    roi=py/st*100 if st>0 else float("nan")
    top=df.sort_values(pay,ascending=False)
    rest=top.iloc[3:]; st2=rest[stake].sum()
    roi_x3=rest[pay].sum()/st2*100 if st2>0 else float("nan")
    return dict(races=n,bet_races=int((df[stake]>0).sum()),hits=int(df[hit].sum()),stake=int(st),payout=int(py),roi=round(roi,2),zero=int(df[zero].sum()),roi_ex_top3=round(roi_x3,2))

# 基準の再現
rep=[]
for scope,d in [("全期間",race),("前向き",race[race.fwd])]+[(f"前向き|{L}",s) for L,s in race[race.fwd].groupby("layer")]+[(f"前向き|{y}",s) for y,s in race[race.fwd].groupby("year")]:
    x=d.assign(stake=600)
    mm=metrics(x,pay="b_pay",hit="b_hit",zero="b_zero")
    mm.update(scope=scope,zero_file=int(d.zero_file.sum()),zero_top3set=int(d.b_zero_t3.sum()),hits_file=int(d.hit.sum()),pay_file=int(d.pay.sum()))
    rep.append(mm)
REP=pd.DataFrame(rep); REP.to_csv(OUT+"baseline_reproduction.csv",index=False)
print(REP.to_string(index=False))

# ---------- 重賞用の候補生成 ----------
def ranked(rid,key,asc=False):
    d=G[G.rid==rid]
    return d
GB={rid:d for rid,d in G.groupby("rid")}
def order_by(rid,feat=None,w=0.0,sign=1):
    d=GB[rid]
    if feat is None or w==0: 
        return list(d.sort_values(["model_rank","umaban"]).umaban.astype(int))
    if w=="pure":
        s=sign*(d["p_"+feat]-0.5)
        s=s.fillna(0.0)
        return list(d.assign(s=s).sort_values(["s","model_rank","umaban"],ascending=[False,True,True]).umaban.astype(int))
    s=d.score_z+w*2*sign*(d["p_"+feat].fillna(0.5)-0.5)
    return list(d.assign(s=s).sort_values(["s","model_rank","umaban"],ascending=[False,True,True]).umaban.astype(int))

def make_variant(rid,kind,order,k=3):
    if kind=="skip": return set(),[]
    if kind=="box":
        if k==3 and order is None:
            h=BASEBOX[rid]; return tickets_box(h),list(h)
        h=order[:k]; return tickets_box(h),h
    if kind=="f12_3to5":   # 1・2位を1・2着（裏表）、3着は3〜5位 → 6点
        a,b=order[0],order[1]; c=order[2:5]
        return {(a,b,x) for x in c}|{(b,a,x) for x in c},order[:5]
    if kind=="f1_234":     # 1位1着固定、2・3着は2〜4位 → 6点
        a=order[0]; r=order[1:4]
        return {(a,x,y) for x in r for y in r if x!=y},order[:4]
    if kind=="f12_3to6":   # 8点
        a,b=order[0],order[1]; c=order[2:6]
        return {(a,b,x) for x in c}|{(b,a,x) for x in c},order[:6]
    raise ValueError(kind)

def eval_grade(spec):
    """spec: dict(kind,k,feat,w,sign,bands(set or None),gapthr) -> DataFrame rows per 重賞 race"""
    out=[]
    for rid in grids:
        rr=GR.loc[rid]
        bet=True
        if spec.get("bands") is not None and rr.band_prerace not in spec["bands"]: bet=False
        if spec.get("gapthr") is not None:
            d=GB[rid].sort_values("model_rank"); sz=d.score_z.values
            if len(sz)>=4 and (sz[2]-sz[3])<spec["gapthr"]: bet=False
        if not bet or spec["kind"]=="skip":
            out.append(dict(rid=rid,stake=0,pay=0.0,hit=0,zero=0,zero_t3=0,bet=0,horses="")); continue
        feat=spec.get("feat"); w=spec.get("w",0)
        if spec["kind"]=="box" and spec.get("k",3)==3 and (feat is None or w==0):
            order=None
        else:
            order=order_by(rid,feat,w,spec.get("sign",1))
        tk,hs=make_variant(rid,spec["kind"],order,spec.get("k",3))
        e=evalt(rid,tk,hs); e.update(rid=rid,bet=1,horses="-".join(map(str,hs)))
        out.append(e)
    return pd.DataFrame(out).set_index("rid")

def sign_for(feat,train_rids):
    """向きは選択期間（全層）のAUCで決める"""
    d=m[m.rid.isin(train_rids)&m["p_"+feat].notna()]
    from itertools import combinations
    x=d["p_"+feat].values; y=d.placed.values
    pos=x[y==1]; neg=x[y==0]
    if len(pos)==0 or len(neg)==0: return 1
    # Mann-Whitney AUC
    allv=np.concatenate([pos,neg]); rk=pd.Series(allv).rank().values
    auc=(rk[:len(pos)].sum()-len(pos)*(len(pos)+1)/2)/(len(pos)*len(neg))
    return 1 if auc>=0.5 else -1

SPLITS=[("S2024",["2023"],["2024"]),("S2025",["2023","2024"],["2025"]),("S2026",["2023","2024","2025"],["2026"])]
HALVES=["2023前半","2023後半","2024前半","2024後半","2025前半","2025後半","2026前半","2026後半"]
HSPLITS=[(f"H_{h}",HALVES[:i],[h]) for i,h in enumerate(HALVES) if i>=2]
race_year=race.set_index("rid").year.astype(str).to_dict(); race_half=race.set_index("rid").half.to_dict()

# ---------- 候補ファミリー ----------
WS=[0,0.1,0.25,0.5,1.0,2.0,"pure"]
BANDSETS=[None,{"乾<1.8"},{"雨1.8-2.9"},{"重≥3.0"},{"乾<1.8","雨1.8-2.9"},{"乾<1.8","重≥3.0"},{"雨1.8-2.9","重≥3.0"}]
def bname(b): return "全帯" if b is None else "+".join(sorted(b))
FAM={}
FAM["A_見送り"]=[dict(name="重賞見送り",kind="skip")]
FAM["B_BOX頭数"]=[dict(name="3頭BOX(基準)",kind="box",k=3),dict(name="4頭BOX",kind="box",k=4),dict(name="5頭BOX",kind="box",k=5)]
FAM["C_選び方3頭"]=[dict(name=f"3頭|{f}|w={w}",kind="box",k=3,feat=f,w=w) for f in FEATS for w in WS if w!=0]+[dict(name="3頭BOX(基準)",kind="box",k=3)]
FAM["D_選び方4頭"]=[dict(name=f"4頭|{f}|w={w}",kind="box",k=4,feat=f,w=w) for f in FEATS for w in WS if w!=0]+[dict(name="4頭BOX",kind="box",k=4)]
FAM["E_水分帯"]=[dict(name=f"水分帯={bname(b)}",kind="box",k=3,bands=b) for b in BANDSETS]+[dict(name="重賞見送り",kind="skip")]
FAM["F_2019-21走歴"]=[dict(name=f"3頭|{f}|w={w}",kind="box",k=3,feat=f,w=w) for f in H19 for w in WS if w!=0]+[dict(name="3頭BOX(基準)",kind="box",k=3)]
FAM["G_フォーメーション"]=[dict(name="1・2位裏表→3着3〜5位(6点)",kind="f12_3to5"),dict(name="1位固定→2〜4位(6点)",kind="f1_234"),dict(name="1・2位裏表→3着3〜6位(8点)",kind="f12_3to6"),dict(name="3頭BOX(基準)",kind="box",k=3)]
FAM["H_自信度"]=[dict(name=f"3位と4位のz差≥{t}",kind="box",k=3,gapthr=t) for t in [0.0,0.1,0.2,0.3,0.5,0.8]]+[dict(name="3頭BOX(基準)",kind="box",k=3),dict(name="重賞見送り",kind="skip")]

CACHE={}
def spec_key(s): return json.dumps({k:(sorted(v) if isinstance(v,set) else v) for k,v in s.items() if k!="name"},sort_keys=True,ensure_ascii=False)
def get_eval(spec,sign):
    s=dict(spec); 
    if s.get("feat"): s["sign"]=sign
    k=spec_key(s)
    if k not in CACHE: CACHE[k]=eval_grade(s)
    return CACHE[k]

def score_train(df):
    st=df.stake.sum(); py=df.pay.sum()
    roi=py/st if st>0 else 0.0   # 見送りは回収率0扱い（=賭けないことの価値は損失0）
    return roi,int(df.hit.sum()),py-st

def select(fam,train_rids,objective):
    best=None
    for i,spec in enumerate(FAM[fam]):
        sign=sign_for(spec["feat"],train_rids) if spec.get("feat") else 1
        ev=get_eval(spec,sign).loc[[r for r in grids if r in train_rids]]
        roi,h,net=score_train(ev)
        if objective=="roi": key=(net,h,-i)          # 選択期間の重賞の損益（=回収率×賭け金）最大
        else: key=(h,net,-i)
        if best is None or key>best[0]: best=(key,spec,sign)
    return best[1],best[2]

rid_sets_year={y:set(race.rid[race.year.astype(str)==y]) for y in ["2023","2024","2025","2026"]}
rid_sets_half={h:set(race.rid[race.half==h]) for h in HALVES}
def run_forward(fam,objective,splits,sets):
    sel=[]; parts=[]
    for name,tr,te in splits:
        trr=set().union(*[sets[t] for t in tr]); ter=set().union(*[sets[t] for t in te])
        spec,sign=select(fam,trr,objective)
        ev=get_eval(spec,sign)
        e=ev.loc[[r for r in grids if r in ter]].copy(); e["split"]=name
        parts.append(e); sel.append(dict(family=fam,objective=objective,split=name,chosen=spec["name"],sign=sign if spec.get("feat") else ""))
    return pd.concat(parts),sel

def overall(gev,label):
    """重賞以外は基準のまま、重賞をgevに置き換えた前向き全体"""
    f=race[race.fwd].set_index("rid")
    df=pd.DataFrame(dict(stake=600,pay=f.b_pay,hit=f.b_hit,zero=f.b_zero,layer=f.layer,year=f.year))
    g=gev.loc[[r for r in gev.index if r in df.index]]
    df.loc[g.index,"stake"]=g.stake; df.loc[g.index,"pay"]=g.pay; df.loc[g.index,"hit"]=g.hit; df.loc[g.index,"zero"]=g.zero
    return df

rows=[];selrows=[];yearrows=[]
def record(fam,variant,objective,gev,method):
    ov=overall(gev,variant)
    mo=metrics(ov); mg=metrics(ov[ov.layer=="重賞"])
    r=dict(family=fam,variant=variant,method=method,objective=objective,
           all_hits=mo["hits"],all_roi=mo["roi"],all_zero=mo["zero"],all_roi_ex_top3=mo["roi_ex_top3"],all_stake=mo["stake"],all_payout=mo["payout"],
           g_bet_races=mg["bet_races"],g_hits=mg["hits"],g_stake=mg["stake"],g_payout=mg["payout"],g_roi=mg["roi"],g_zero=mg["zero"],g_roi_ex_top3=mg["roi_ex_top3"])
    for y in [2024,2025,2026]:
        oy=ov[ov.year==y]; my=metrics(oy); gy=metrics(oy[oy.layer=="重賞"])
        r[f"all_roi_{y}"]=my["roi"]; r[f"all_hits_{y}"]=my["hits"]; r[f"g_roi_{y}"]=gy["roi"]; r[f"g_hits_{y}"]=gy["hits"]; r[f"g_payout_{y}"]=gy["payout"]; r[f"g_stake_{y}"]=gy["stake"]
    rows.append(r); return ov

# 固定ルール（選択なし）の候補を全部記録
fixed_specs={}
for fam,specs in FAM.items():
    for spec in specs:
        if spec.get("feat"): continue
        k=spec["name"]
        if k in fixed_specs: continue
        fixed_specs[k]=spec
        ev=get_eval(spec,1)
        ov=record("固定",k,"-",ev,"固定ルール")
        ev.assign(variant=k).to_csv(OUT+"race_level/fixed__"+k.replace("/","_").replace("|","_")+".csv")
# 前向き選択
fwd_ov={}
for fam in FAM:
    for obj in ["roi","hits"]:
        for sname,spl,sets in [("年3分割",SPLITS,rid_sets_year),("半期6分割",HSPLITS,rid_sets_half)]:
            gev,sel=run_forward(fam,obj,spl,sets)
            for s in sel: s["scheme"]=sname
            selrows+=sel
            lab=f"{fam}|{obj}|{sname}"
            ov=record(fam,lab,obj,gev,"前向き選択:"+sname)
            gev.to_csv(OUT+"race_level/forward__"+lab.replace("|","__")+".csv")
            fwd_ov[lab]=ov
# 参考: 特徴量ブレンドの全期間グリッド（後知恵。採用判断には使わない）
ref=[]
for fam in ["C_選び方3頭","D_選び方4頭"]:
    for spec in FAM[fam]:
        if not spec.get("feat"): continue
        for sign in [1,-1]:
            ev=get_eval(spec,sign); f=ev.loc[[r for r in grids if race_half[r]>="2024前半"]]
            mm=metrics(f); ref.append(dict(family=fam,variant=spec["name"],sign=sign,**{"g_"+k:v for k,v in mm.items()}))
pd.DataFrame(ref).to_csv(OUT+"reference_hindsight_grid_graded.csv",index=False)

R=pd.DataFrame(rows); R.to_csv(OUT+"variant_metrics.csv",index=False)
S=pd.DataFrame(selrows); S.to_csv(OUT+"forward_selections.csv",index=False)

# 会場日ブロック・ブートストラップ（前向き期間、基準との差）
rng=np.random.default_rng(20270101)
f=race[race.fwd].set_index("rid"); days=f.date.values; ud=np.unique(days)
bo=pd.DataFrame(dict(stake=600,pay=f.b_pay))
def daysum(df): 
    g=df.groupby(days); return g.stake.sum().reindex(ud).values,g.pay.sum().reindex(ud).values
bs,bp=daysum(bo)
idx=rng.integers(0,len(ud),(1000,len(ud)))
boot=[]
cands={r.variant:None for r in R.itertuples()}
allov={}
for r in R.itertuples():
    pass
def boot_for(ov,label):
    s,p=daysum(ov[["stake","pay"]])
    d=(p[idx].sum(1)/s[idx].sum(1)-bp[idx].sum(1)/bs[idx].sum(1))*100
    return dict(variant=label,d_roi=round((p.sum()/s.sum()-bp.sum()/bs.sum())*100,2),d_roi_lo=round(np.percentile(d,2.5),2),d_roi_hi=round(np.percentile(d,97.5),2),p_le0=round(float((d<=0).mean()),3))
for lab,ov in fwd_ov.items(): boot.append(boot_for(ov,lab))
for k,spec in fixed_specs.items():
    ev=get_eval(spec,1); boot.append(boot_for(overall(ev,k),"固定|"+k))
pd.DataFrame(boot).to_csv(OUT+"bootstrap_meeting_day.csv",index=False)
print("done",len(R),"variants")
