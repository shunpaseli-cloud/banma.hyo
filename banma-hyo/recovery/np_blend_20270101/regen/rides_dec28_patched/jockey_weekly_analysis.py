#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""騎手を軸にした週次網羅分析（2023年1月2日〜2026年12月21日）。
入力はすべてリードオンリーで読む。出力は OUT 配下のみ。
"""
import json, glob, os, math, collections, datetime as dt
import numpy as np, pandas as pd
from scipy import stats

OUT = "/workspace/banma-hyo/recovery/np_blend_20270101/regen/rides_dec28_patched"
CLEAN = "/workspace/banma_official_pdf_audit_2023_onward/clean_results_2023_onward.json"
FEAT = "/workspace/banma_confidence_backtest_2023_2026/horse_feature_audit.jsonl"
SNAP = "/workspace/banma_results_20261228_publish/repo/frontend"
LIVE_MOIST = "/workspace/banma_hist_slumps_2023_26/live_model_moisture_check.csv"
ACT20 = "/workspace/banma_moisture_night_20261220/actuals_20261220.json"
START, END = "2023-01-02", "2026-12-21"
RECENT_FROM = "2026-11-01"

def jp(s):
    d = dt.date.fromisoformat(str(s)[:10])
    return f"{d.year}年{d.month}月{d.day}日"

GRADED_KEYS = ["ばんえい十勝オッズパーク杯", "カーネーションカップ", "北斗賞", "柏林賞", "旭川記念", "ばんえい大賞典",
               "ばんえいグランプリ", "はまなす賞", "岩見沢記念", "銀河賞", "ナナカマド賞", "北見記念", "ばんえい菊花賞",
               "クインカップ", "ドリームエイジカップ", "ばんえいオークス", "ばんえいダービー", "ヤングチャンピオン",
               "帯広記念", "天馬賞", "ヒロインズカップ", "翔雲賞", "黒ユリ賞", "チャンピオンカップ", "ポプラ賞",
               "イレネー記念", "ばんえい記念"]
def is_graded_name(nm):
    nm = nm or ""
    if "まであと" in nm:
        return False
    return any(k in nm for k in GRADED_KEYS)

# ---------------- 1. load historical official results ----------------
clean = json.load(open(CLEAN))
rows = []
race_meta = {}
canceled = 0
for x in clean["races"]:
    if not (START <= x["date"] <= END):
        continue
    if x["status"] != "final":
        canceled += 1
        continue
    rid = f"{x['date'].replace('-', '')}-R{x['race_no']:02d}"
    md = x["metadata"]
    graded = (md.get("race_type_raw") == "重賞") or bool(md.get("grade"))
    race_meta[rid] = dict(date=x["date"], race_no=x["race_no"], name=md.get("race_name_official"),
                          moisture=md.get("actual_moisture_pct"), moisture_src="official_clean_results",
                          graded=graded, src="clean_results_2023_onward")
    for h in x["horses"]:
        if not h.get("actual_starter"):
            continue
        rows.append(dict(race_id=rid, date=x["date"], race_no=x["race_no"], umaban=h.get("horse_no"),
                         gate=h.get("gate"), horse=h["name"], age=h.get("age"), sex=h.get("sex"),
                         sled=h.get("sled_weight_kg"), jockey_raw=h.get("jockey"), trainer=h.get("trainer"),
                         finish=h.get("finish") if h.get("status") == "finished" else None,
                         status=h.get("status"), src="clean_results_2023_onward"))
hist_last = max(m["date"] for m in race_meta.values())

# ---------------- 2. later races (after clean coverage) from snapshot racecards + verified results ----------------
ver = json.load(open(f"{SNAP}/src/data/verified_results.json"))["races"]
later_dates = sorted({v["race_date"] for v in ver.values() if hist_last < v["race_date"] <= END})
moist_later = collections.defaultdict(dict)
# moisture log actuals
ml = json.load(open(f"{SNAP}/public/moisture_prediction_log.json"))["races"]
ml = ml if isinstance(ml, list) else list(ml.values())
for it in ml:
    if it.get("actual_moisture") is not None:
        moist_later[it["race_id"]] = (it["actual_moisture"], "moisture_prediction_log.actual_moisture")
for r in pd.read_csv(LIVE_MOIST).itertuples():
    if pd.notna(r.official_moisture_pct) and str(r.official_moisture_pct) != "":
        moist_later.setdefault(r.rid, (float(r.official_moisture_pct), "live_model_moisture_check.official_moisture_pct"))
a20 = json.load(open(ACT20))
for r in a20["races"]:
    if r.get("馬場水分%") is not None:
        rid = f"20261220-R{int(r['race_no']):02d}"
        moist_later[rid] = (float(r["馬場水分%"]), "actuals_20261220(NAR公式)")
for k, v in ver.items():
    mv = v.get("official_track_moisture_pct", v.get("official_measured_moisture_pct"))
    if mv is not None:
        moist_later[k] = (float(mv), "verified_results.official_moisture")

later_races = 0
for d in later_dates:
    rc = json.load(open(f"{SNAP}/src/data/racecards/racecard_{d}.json"))
    for rr in rc["races"]:
        rid = rr["race_id"]
        v = ver.get(rid)
        if v is None or v.get("status") != "final":
            continue
        later_races += 1
        fin_by_no = {f["umaban"]: f for f in v["finishes"]}
        nm = v.get("race_name") or rr.get("race_name")
        mv = moist_later.get(rid)
        race_meta[rid] = dict(date=d, race_no=rr["race_no"], name=nm, moisture=(mv[0] if mv else None),
                              moisture_src=(mv[1] if mv else None), graded=is_graded_name(nm) or is_graded_name(rr.get("race_name")),
                              src="racecard+verified_results")
        for e in rr["entries"]:
            f = fin_by_no.get(e["umaban"])
            if f is None:
                # not in result list: treat as non-starter only if scratched
                continue
            st = f.get("status")
            if st in ("cancelled", "withdrawn", "excluded", "canceled"):
                continue
            rows.append(dict(race_id=rid, date=d, race_no=rr["race_no"], umaban=e["umaban"], gate=e.get("gate"),
                             horse=e["name"], age=e.get("age"), sex=e.get("sex"), sled=e.get("sled_weight"),
                             jockey_raw=e.get("jockey"), trainer=e.get("trainer"),
                             finish=f.get("finish") if st == "finished" else None, status=st,
                             src="racecard+verified_results"))

df = pd.DataFrame(rows)

# ---------------- 3. jockey name normalization ----------------
later_names = set(df.loc[df.src != "clean_results_2023_onward", "jockey_raw"].dropna())
hist_names = set(df.loc[df.src == "clean_results_2023_onward", "jockey_raw"].dropna())
name_map = {}
for n in hist_names | later_names:
    cands = [m for m in later_names if m.startswith(n)]
    if n in later_names:
        name_map[n] = n
    elif len(cands) == 1:
        name_map[n] = cands[0]
    else:
        name_map[n] = n
name_map["竹ケ茉"] = "竹ケ原茉耶"
df["jockey"] = df["jockey_raw"].map(name_map)

# ---------------- 4. race-level fields: layer, field, moisture band ----------------
# 厩舎欠損（2026年12月4日11R の10頭）は同一馬の他出走の厩舎が一意なら補完
_tr = df.dropna(subset=["trainer"]).groupby("horse")["trainer"].agg(lambda s: s.mode().iloc[0] if s.nunique() == 1 else None)
filled = 0
for i in df.index[df.trainer.isna()]:
    v = _tr.get(df.at[i, "horse"])
    if isinstance(v, str):
        df.at[i, "trainer"] = v; filled += 1
summary_trainer_filled = filled
df["finished"] = df["finish"].notna()
field = df.groupby("race_id").size().rename("field")
df = df.join(field, on="race_id")
min_age = df.groupby("race_id")["age"].min().rename("min_age")
df = df.join(min_age, on="race_id")
def layer_of(rid, minage):
    if race_meta[rid]["graded"]:
        return "重賞"
    return "≤3歳" if (minage is not None and minage <= 3) else "≥4歳平場"
lay = {rid: layer_of(rid, min_age.get(rid)) for rid in race_meta}
df["layer"] = df["race_id"].map(lay)
df["moisture"] = df["race_id"].map(lambda r: race_meta[r]["moisture"])
def mband(m):
    if m is None or (isinstance(m, float) and math.isnan(m)):
        return "欠損"
    return "<1.5%" if m < 1.5 else ("1.5〜<2.5%" if m < 2.5 else "≥2.5%")
df["moist_band"] = df["moisture"].map(mband)
def gband(g):
    if g is None or pd.isna(g):
        return "欠損"
    g = int(g)
    return "1-3" if g <= 3 else ("4-7" if g <= 7 else "8-10")
df["gate_band"] = df["gate"].map(gband)
def sband(s):
    if s is None or pd.isna(s):
        return "欠損"
    return "≤540kg" if s <= 540 else ("550〜590kg" if s < 600 else ("600〜640kg" if s < 650 else ("650〜690kg" if s < 700 else "≥700kg")))
df["sled_band"] = df["sled"].map(sband)

# week: Saturday-start meeting week (土〜金)
dd = pd.to_datetime(df["date"])
wk_start = dd - pd.to_timedelta((dd.dt.weekday - 5) % 7, unit="D")
df["week_start"] = wk_start.dt.strftime("%Y-%m-%d")
weeks_sorted = sorted(df["week_start"].unique())
wk_idx = {w: i for i, w in enumerate(weeks_sorted)}
df["week_idx"] = df["week_start"].map(wk_idx)

df["win"] = (df["finish"] == 1).astype(int)
df["top2"] = (df["finish"] <= 2).fillna(False).astype(int)
df["top3"] = (df["finish"] <= 3).fillna(False).astype(int)

# ---------------- 5. model prediction rank ----------------
scores = collections.defaultdict(dict)
score_model = {}
for line in open(FEAT):
    r = json.loads(line)
    scores[r["race_id"]][int(r["horse_no"])] = r["frozen_finish_score"]
    score_model[r["race_id"]] = r["model"]
pred_rank = {}
pred_src = {}
for rid, sc in scores.items():
    s = pd.Series(sc)
    rk = s.rank(ascending=False, method="min")
    for no, v in rk.items():
        pred_rank[(rid, no)] = float(v)
    pred_src[rid] = f"retrospective_frozen_{score_model[rid]}"
snap = json.load(open(f"{SNAP}/src/data/prediction_snapshot.json"))["races"]
prod = {}
for x in snap:
    prod[x["race_id"]] = (x, "production_snapshot")
for f in sorted(glob.glob(f"{SNAP}/src/data/posthoc/posthoc_*.json")):
    for x in json.load(open(f))["races"]:
        prod.setdefault(x["race_id"], (x, "posthoc_事後生成"))
for rid, (x, kind) in prod.items():
    if rid not in race_meta:
        continue
    for p in x.get("predictions") or []:
        try:
            no = int(str(p["horse_id"]).split("-")[-1])
        except Exception:
            continue
        if p.get("pred_rank") is not None:
            pred_rank[(rid, no)] = float(p["pred_rank"])
    pred_src[rid] = kind
df["pred_rank"] = [pred_rank.get((r, int(n))) if pd.notna(n) else None for r, n in zip(df.race_id, df.umaban)]
df["pred_src"] = df["race_id"].map(pred_src)
df["pred_rank"] = pd.to_numeric(df["pred_rank"], errors="coerce")
# BOX = model top3
box_by_race = {}
for rid, g in df.groupby("race_id"):
    gg = g.dropna(subset=["pred_rank"]).sort_values(["pred_rank", "umaban"])
    box_by_race[rid] = set(gg["umaban"].head(3))
df["in_box"] = [int(u in box_by_race.get(r, set())) if pred_src.get(r) else np.nan for r, u in zip(df.race_id, df.umaban)]
df["rank_gap"] = df["pred_rank"] - df["finish"]  # positive = finished better than predicted

df = df.sort_values(["date", "race_no", "umaban"]).reset_index(drop=True)
df.to_csv(f"{OUT}/horse_rides_dataset.csv", index=False, encoding="utf-8-sig")

# ---------------- helpers ----------------
def agg(g):
    n = len(g)
    fin = g["finish"].dropna()
    return pd.Series(dict(rides=n, wins=int(g.win.sum()), top2=int(g.top2.sum()), top3=int(g.top3.sum()),
                          win_rate=g.win.mean() if n else np.nan,
                          rentai_rate=g.top2.mean() if n else np.nan,
                          top3_rate=g.top3.mean() if n else np.nan,
                          avg_finish=fin.mean() if len(fin) else np.nan,
                          finished_n=len(fin)))

def bh(pvals):
    p = np.asarray(pvals, dtype=float)
    n = len(p)
    if n == 0:
        return p
    order = np.argsort(p)
    ranked = p[order] * n / (np.arange(n) + 1)
    ranked = np.minimum.accumulate(ranked[::-1])[::-1]
    out = np.empty(n)
    out[order] = np.minimum(ranked, 1)
    return out

def binom_p(k, n, p0):
    if n == 0 or p0 is None or np.isnan(p0):
        return np.nan
    p0 = min(max(p0, 1e-9), 1 - 1e-9)
    return float(stats.binomtest(int(k), int(n), p0).pvalue)

summary = {}
n_races = df["race_id"].nunique()
summary["period"] = [START, END]
summary["races"] = int(n_races)
summary["rides"] = int(len(df))
summary["jockeys"] = int(df["jockey"].nunique())
summary["weeks"] = int(df["week_start"].nunique())
summary["race_days"] = int(df["date"].nunique())
summary["first_date"] = df["date"].min()
summary["last_date"] = df["date"].max()
summary["canceled_races_in_clean"] = canceled
summary["later_races_from_snapshot"] = later_races
summary["hist_last"] = hist_last
summary["layers_races"] = df.drop_duplicates("race_id")["layer"].value_counts().to_dict()
summary["finished_rides"] = int(df.finished.sum())
summary["nonfinished_status"] = df.loc[~df.finished, "status"].value_counts().to_dict()
summary["moisture_missing_races"] = int(df.drop_duplicates("race_id")["moisture"].isna().sum())
rm = df.drop_duplicates("race_id")
summary["moisture_missing_dates"] = sorted(rm.loc[rm.moisture.isna(), "date"].unique().tolist())
summary["pred_missing_races"] = int(rm["pred_src"].isna().sum())
summary["pred_src_races"] = rm["pred_src"].fillna("欠損").value_counts().to_dict()
summary["jockey_name_map"] = {k: v for k, v in name_map.items() if k != v}
summary["jockey_missing_rides"] = int(df["jockey"].isna().sum())
summary["trainer_missing_rides"] = int(df["trainer"].isna().sum())
summary["trainer_filled_from_same_horse"] = summary_trainer_filled
summary["week_definition"] = "土曜起点の開催週（土〜金）。帯広は原則 土・日・月（一部 金・火等）開催のため、同一開催節を同一週にまとめる。"

# ---------------- 6-1 weekly x jockey ----------------
base = df.groupby(["week_start", "jockey"]).apply(agg, include_groups=False).reset_index()
gap = df.dropna(subset=["rank_gap"]).groupby(["week_start", "jockey"]).agg(
    pred_eval_rides=("rank_gap", "size"), mean_pred_rank=("pred_rank", "mean"),
    mean_rank_gap=("rank_gap", "mean")).reset_index()
ob = df.dropna(subset=["in_box"])
outbox = ob[(ob.in_box == 0)].groupby(["week_start", "jockey"]).agg(outbox_rides=("top3", "size"), outbox_top3=("top3", "sum")).reset_index()
inbox = ob[(ob.in_box == 1)].groupby(["week_start", "jockey"]).agg(inbox_rides=("top3", "size"), inbox_top3=("top3", "sum")).reset_index()
wk = base.merge(gap, how="left").merge(outbox, how="left").merge(inbox, how="left")
wk["week_idx"] = wk["week_start"].map(wk_idx)
wk = wk.sort_values(["jockey", "week_idx"])
# rolling last 2 meeting weeks (this week + previous meeting week, only if consecutive meeting weeks)
prev = wk.copy()
prev["week_idx"] = prev["week_idx"] + 1
prev = prev[["jockey", "week_idx", "rides", "wins", "top3"]].rename(columns={"rides": "p_rides", "wins": "p_wins", "top3": "p_top3"})
wk = wk.merge(prev, how="left", on=["jockey", "week_idx"])
wk["roll2_rides"] = wk["rides"] + wk["p_rides"].fillna(0)
wk["roll2_wins"] = wk["wins"] + wk["p_wins"].fillna(0)
wk["roll2_top3"] = wk["top3"] + wk["p_top3"].fillna(0)
wk["roll2_win_rate"] = wk["roll2_wins"] / wk["roll2_rides"]
wk["roll2_top3_rate"] = wk["roll2_top3"] / wk["roll2_rides"]
wk = wk.drop(columns=["p_rides", "p_wins", "p_top3"])
wk["week_label"] = wk["week_start"].map(lambda w: jp(w) + "週(土起点)")
wk["row_type"] = "週次"
wk["layer"] = "全層"

# layer rows per week
wl = df.groupby(["week_start", "jockey", "layer"]).apply(agg, include_groups=False).reset_index()
gl = df.dropna(subset=["rank_gap"]).groupby(["week_start", "jockey", "layer"])["rank_gap"].agg(["size", "mean"]).reset_index().rename(columns={"size": "pred_eval_rides", "mean": "mean_rank_gap"})
wl = wl.merge(gl, how="left")
wl["week_idx"] = wl["week_start"].map(wk_idx)
wl["week_label"] = wl["week_start"].map(lambda w: jp(w) + "週(土起点)")
wl["row_type"] = "週次×層"

def period_rank(sub, label):
    a = sub.groupby("jockey").apply(agg, include_groups=False).reset_index()
    g = sub.dropna(subset=["rank_gap"]).groupby("jockey").agg(pred_eval_rides=("rank_gap", "size"), mean_pred_rank=("pred_rank", "mean"), mean_rank_gap=("rank_gap", "mean")).reset_index()
    o = sub.dropna(subset=["in_box"])
    o1 = o[o.in_box == 0].groupby("jockey").agg(outbox_rides=("top3", "size"), outbox_top3=("top3", "sum")).reset_index()
    o2 = o[o.in_box == 1].groupby("jockey").agg(inbox_rides=("top3", "size"), inbox_top3=("top3", "sum")).reset_index()
    a = a.merge(g, how="left").merge(o1, how="left").merge(o2, how="left")
    a["row_type"] = label
    a["layer"] = "全層"
    return a
overall = period_rank(df, "全期間ランキング")
recent = period_rank(df[df.date >= RECENT_FROM], "直近ランキング(2026年11月1日〜12月21日)")
before = period_rank(df[df.date < RECENT_FROM], "直近以前(2023年1月2日〜2026年10月31日)")
cmp_ = recent[["jockey", "rides", "win_rate", "top3_rate", "mean_rank_gap"]].merge(
    before[["jockey", "rides", "win_rate", "top3_rate", "mean_rank_gap"]], on="jockey", how="outer", suffixes=("_recent", "_before"))
cmp_["win_rate_change"] = cmp_["win_rate_recent"] - cmp_["win_rate_before"]
cmp_["top3_rate_change"] = cmp_["top3_rate_recent"] - cmp_["top3_rate_before"]
cmp_["row_type"] = "直近vs以前の変化"
cmp_["layer"] = "全層"
# layer overall
ol = df.groupby(["jockey", "layer"]).apply(agg, include_groups=False).reset_index()
gll = df.dropna(subset=["rank_gap"]).groupby(["jockey", "layer"])["rank_gap"].agg(["size", "mean"]).reset_index().rename(columns={"size": "pred_eval_rides", "mean": "mean_rank_gap"})
ol = ol.merge(gll, how="left")
ol["row_type"] = "全期間×層"
rl = df[df.date >= RECENT_FROM].groupby(["jockey", "layer"]).apply(agg, include_groups=False).reset_index()
rl["row_type"] = "直近×層"

for a in (overall, recent, before, cmp_, ol, rl):
    a["week_start"] = ""
    a["week_label"] = a["row_type"]
cols = ["row_type", "week_start", "week_label", "week_idx", "jockey", "layer", "rides", "wins", "top2", "top3",
        "win_rate", "rentai_rate", "top3_rate", "avg_finish", "finished_n", "roll2_rides", "roll2_wins", "roll2_top3",
        "roll2_win_rate", "roll2_top3_rate", "pred_eval_rides", "mean_pred_rank", "mean_rank_gap",
        "outbox_rides", "outbox_top3", "inbox_rides", "inbox_top3",
        "rides_recent", "win_rate_recent", "top3_rate_recent", "mean_rank_gap_recent",
        "rides_before", "win_rate_before", "top3_rate_before", "mean_rank_gap_before", "win_rate_change", "top3_rate_change"]
allsum = pd.concat([overall, recent, before, cmp_, ol, rl, wk, wl], ignore_index=True)
for c in cols:
    if c not in allsum:
        allsum[c] = np.nan
order = {"全期間ランキング": 0, "直近ランキング(2026年11月1日〜12月21日)": 1, "直近以前(2023年1月2日〜2026年10月31日)": 2,
         "直近vs以前の変化": 3, "全期間×層": 4, "直近×層": 5, "週次": 6, "週次×層": 7}
allsum["_o"] = allsum.row_type.map(order)
allsum = allsum.sort_values(["_o", "week_idx", "layer", "rides"], ascending=[True, True, True, False])
allsum[cols].to_csv(f"{OUT}/jockey_weekly_summary.csv", index=False, encoding="utf-8-sig", float_format="%.4f")

# ---------------- 6-2 consecutive ----------------
df["ride_date"] = pd.to_datetime(df["date"])
df = df.sort_values(["horse", "ride_date", "race_no"]).reset_index(drop=True)
g = df.groupby("horse")
df["prev_horse_jockey"] = g["jockey"].shift(1)
df["prev_horse_date"] = g["ride_date"].shift(1)
df["days_since_prev_horse_ride"] = (df["ride_date"] - df["prev_horse_date"]).dt.days
# consecutive same-jockey streak count on the horse
streak = []
for horse, gg in df.groupby("horse", sort=False):
    s = 0
    prevj = None
    for j in gg["jockey"]:
        s = s + 1 if j == prevj else 1
        streak.append(s)
        prevj = j
df["same_jockey_streak_on_horse"] = streak
def cont_cat(r):
    if pd.isna(r.prev_horse_jockey):
        return "データ内初出走(馬)"
    if r.prev_horse_jockey != r.jockey:
        return "乗り替わり"
    if r.days_since_prev_horse_ride <= 14:
        return "同一騎手継続(14日以内)"
    return "同一騎手だが15日以上空き"
df["cont_category"] = df.apply(cont_cat, axis=1)
def streak_cat(r):
    if r.cont_category != "同一騎手継続(14日以内)":
        return r.cont_category
    s = r.same_jockey_streak_on_horse
    return "継続2回目" if s == 2 else ("継続3回目以上" if s >= 3 else "継続(その他)")
df["cont_detail"] = df.apply(streak_cat, axis=1)
df = df.sort_values(["date", "race_no", "umaban"]).reset_index(drop=True)

rowsA = []
for (cat), gg in df.groupby("cont_detail"):
    a = agg(gg).to_dict(); a.update(scope="全体", jockey="全騎手", category=cat, layer="全層"); rowsA.append(a)
for (lay_, cat), gg in df.groupby(["layer", "cont_detail"]):
    a = agg(gg).to_dict(); a.update(scope="全体×層", jockey="全騎手", category=cat, layer=lay_); rowsA.append(a)
for (jk, cat), gg in df.groupby(["jockey", "cont_detail"]):
    a = agg(gg).to_dict(); a.update(scope="騎手別", jockey=jk, category=cat, layer="全層"); rowsA.append(a)
A = pd.DataFrame(rowsA)
# jockey tendency: continuation vs switch
piv = A[A.scope == "騎手別"].pivot_table(index="jockey", columns="category", values=["rides", "win_rate", "top3_rate"], aggfunc="first")
tend = []
for jk in piv.index:
    def gv(m, c):
        try:
            v = piv.loc[jk, (m, c)]
            return v if pd.notna(v) else np.nan
        except KeyError:
            return np.nan
    cont_n = np.nansum([gv("rides", "継続2回目"), gv("rides", "継続3回目以上")])
    cont_w = np.nansum([gv("rides", "継続2回目") * gv("win_rate", "継続2回目") if pd.notna(gv("win_rate", "継続2回目")) else 0,
                        gv("rides", "継続3回目以上") * gv("win_rate", "継続3回目以上") if pd.notna(gv("win_rate", "継続3回目以上")) else 0])
    cont_t = np.nansum([gv("rides", "継続2回目") * gv("top3_rate", "継続2回目") if pd.notna(gv("top3_rate", "継続2回目")) else 0,
                        gv("rides", "継続3回目以上") * gv("top3_rate", "継続3回目以上") if pd.notna(gv("top3_rate", "継続3回目以上")) else 0])
    sw_n = gv("rides", "乗り替わり"); sw_w = gv("win_rate", "乗り替わり"); sw_t = gv("top3_rate", "乗り替わり")
    cw = cont_w / cont_n if cont_n else np.nan
    ct = cont_t / cont_n if cont_n else np.nan
    p = np.nan
    if cont_n >= 1 and pd.notna(sw_n) and sw_n >= 1:
        tab = [[round(cont_w), cont_n - round(cont_w)], [round(sw_w * sw_n), sw_n - round(sw_w * sw_n)]]
        p = float(stats.fisher_exact(tab)[1])
    tend.append(dict(scope="騎手別傾向(継続vs乗替)", jockey=jk, category="継続(14日以内)−乗り替わり", layer="全層",
                     cont_rides=cont_n, cont_win_rate=cw, cont_top3_rate=ct, switch_rides=sw_n, switch_win_rate=sw_w,
                     switch_top3_rate=sw_t, cont_minus_switch_win=(cw - sw_w) if pd.notna(cw) and pd.notna(sw_w) else np.nan,
                     cont_minus_switch_top3=(ct - sw_t) if pd.notna(ct) and pd.notna(sw_t) else np.nan, fisher_p=p))
T = pd.DataFrame(tend)
A["axis"] = "A:同一馬への継続騎乗"
T["axis"] = "A:同一馬への継続騎乗"

# Axis B: jockey-week momentum
jw = df.groupby(["jockey", "week_idx"]).agg(week_start=("week_start", "first"), rides=("win", "size"), wins=("win", "sum"),
                                             top3=("top3", "sum")).reset_index()
jw["win_rate"] = jw.wins / jw.rides
jw["top3_rate"] = jw.top3 / jw.rides
jw = jw.sort_values(["jockey", "week_idx"])
# consecutive meeting-week streak
cs = []
for jk, gg in jw.groupby("jockey", sort=False):
    s = 0; prev = None
    for w in gg.week_idx:
        s = s + 1 if (prev is not None and w == prev + 1) else 1
        cs.append(s); prev = w
jw["consec_weeks_ridden"] = cs
jw["prev_week_idx"] = jw.groupby("jockey")["week_idx"].shift(1)
jw["prev_win_rate"] = jw.groupby("jockey")["win_rate"].shift(1)
jw["prev_top3_rate"] = jw.groupby("jockey")["top3_rate"].shift(1)
jw["prev_rides"] = jw.groupby("jockey")["rides"].shift(1)
jw["is_consec_prev"] = jw["prev_week_idx"] == jw["week_idx"] - 1
rowsB = []
pair = jw[jw.is_consec_prev & (jw.rides >= 3) & (jw.prev_rides >= 3)]
def corr(a, b):
    if len(a) < 5:
        return (np.nan, np.nan)
    r, p = stats.pearsonr(a, b)
    return (float(r), float(p))
r_, p_ = corr(pair.prev_win_rate, pair.win_rate)
r3, p3 = corr(pair.prev_top3_rate, pair.top3_rate)
rowsB.append(dict(axis="B:騎手モメンタム", scope="全体(連続開催週ペア, 各週3騎乗以上)", jockey="全騎手", n_pairs=len(pair),
                  autocorr_win_rate=r_, autocorr_win_p=p_, autocorr_top3_rate=r3, autocorr_top3_p=p3))
# weighted by rides
for jk, gg in pair.groupby("jockey"):
    r_, p_ = corr(gg.prev_win_rate, gg.win_rate)
    r3, p3 = corr(gg.prev_top3_rate, gg.top3_rate)
    rowsB.append(dict(axis="B:騎手モメンタム", scope="騎手別(連続開催週ペア, 各週3騎乗以上)", jockey=jk, n_pairs=len(gg),
                      autocorr_win_rate=r_, autocorr_win_p=p_, autocorr_top3_rate=r3, autocorr_top3_p=p3))
def cwcat(s):
    return "1週目(前週騎乗なし)" if s == 1 else ("2週連続" if s == 2 else ("3〜4週連続" if s <= 4 else "5週以上連続"))
jw["consec_cat"] = jw.consec_weeks_ridden.map(cwcat)
wk_of_ride = df[["jockey", "week_idx", "win", "top3", "top2", "finish", "layer"]]
jwc = jw[["jockey", "week_idx", "consec_cat", "consec_weeks_ridden"]]
dr = wk_of_ride.merge(jwc, on=["jockey", "week_idx"], how="left")
for cat, gg in dr.groupby("consec_cat"):
    a = agg(gg).to_dict(); a.update(axis="B:連続開催週数と成績", scope="全体", jockey="全騎手", category=cat, layer="全層"); rowsB.append(a)
for (lay_, cat), gg in dr.groupby(["layer", "consec_cat"]):
    a = agg(gg).to_dict(); a.update(axis="B:連続開催週数と成績", scope="全体×層", jockey="全騎手", category=cat, layer=lay_); rowsB.append(a)
for (jk, cat), gg in dr.groupby(["jockey", "consec_cat"]):
    a = agg(gg).to_dict(); a.update(axis="B:連続開催週数と成績", scope="騎手別", jockey=jk, category=cat, layer="全層"); rowsB.append(a)
# previous-week form tercile -> next week
pq = pair.copy()
if len(pq):
    pq["prev_form"] = pd.cut(pq.prev_win_rate, [-0.01, 0.0001, 0.10, 0.20, 1.01], labels=["前週勝率0%", "前週勝率0〜10%", "前週勝率10〜20%", "前週勝率20%超"])
    for cat, gg in pq.groupby("prev_form", observed=True):
        rowsB.append(dict(axis="B:前週成績→翌週成績", scope="全体(連続開催週ペア)", jockey="全騎手", category=str(cat),
                          n_pairs=len(gg), next_week_win_rate=float(np.average(gg.win_rate, weights=gg.rides)),
                          next_week_top3_rate=float(np.average(gg.top3_rate, weights=gg.rides)),
                          next_week_rides=int(gg.rides.sum())))
B = pd.DataFrame(rowsB)
jwl = jw.copy()
jwl["axis"] = "B:騎手×週の連続騎乗週数"
jwl["scope"] = "騎手×週"
jwl["week_label"] = jwl.week_start.map(lambda w: jp(w) + "週(土起点)")
cons = pd.concat([A, T, B, jwl], ignore_index=True)
cons.to_csv(f"{OUT}/jockey_consecutive_2weeks.csv", index=False, encoding="utf-8-sig", float_format="%.4f")

# ---------------- 6-3 combos ----------------
horses_2026 = set(df.loc[df.date >= "2026-01-01", "horse"])
combo = df.groupby(["jockey", "horse"]).apply(agg, include_groups=False).reset_index()
horse_tot = df.groupby("horse").agg(horse_rides=("win", "size"), horse_wins=("win", "sum"), horse_top3=("top3", "sum"),
                                    horse_fin_sum=("finish", "sum"), horse_fin_n=("finish", "count")).reset_index()
combo = combo.merge(horse_tot, on="horse")
combo["other_rides"] = combo.horse_rides - combo.rides
ow = combo.horse_wins - combo.wins
ot = combo.horse_top3 - combo.top3
# skipped placeholder (pandas 3 groupby column selection): ofin_sum = combo.horse_fin_sum - combo.groupby(["horse"])["finish"].transform("sum") * 0  # placeholder
# other avg finish: compute properly
fin_by_jh = df.dropna(subset=["finish"]).groupby(["jockey", "horse"])["finish"].agg(["sum", "count"]).reset_index()
combo = combo.merge(fin_by_jh.rename(columns={"sum": "fin_sum", "count": "fin_n"}), on=["jockey", "horse"], how="left")
combo["fin_sum"] = combo.fin_sum.fillna(0); combo["fin_n"] = combo.fin_n.fillna(0)
combo["other_fin_n"] = combo.horse_fin_n - combo.fin_n
combo["other_win_rate"] = np.where(combo.other_rides > 0, ow / combo.other_rides, np.nan)
combo["other_top3_rate"] = np.where(combo.other_rides > 0, ot / combo.other_rides, np.nan)
combo["other_avg_finish"] = np.where(combo.other_fin_n > 0, (combo.horse_fin_sum - combo.fin_sum) / combo.other_fin_n, np.nan)
combo["uplift_win"] = combo.win_rate - combo.other_win_rate
combo["uplift_top3"] = combo.top3_rate - combo.other_top3_rate
combo["uplift_avg_finish"] = combo.other_avg_finish - combo.avg_finish  # positive = combo finishes better (smaller)
def up_p(r):
    if r.other_rides <= 0:
        return np.nan
    tab = [[r.wins, r.rides - r.wins], [r.horse_wins - r.wins, r.other_rides - (r.horse_wins - r.wins)]]
    try:
        return float(stats.fisher_exact(tab)[1])
    except Exception:
        return np.nan
combo["fisher_p_win"] = combo.apply(up_p, axis=1)
combo["horse_ran_2026"] = combo.horse.isin(horses_2026).astype(int)
combo["last_ride_date"] = combo.apply(lambda r: None, axis=1)
last = df.groupby(["jockey", "horse"])["date"].max().rename("last_ride_date").reset_index()
combo = combo.drop(columns=["last_ride_date"]).merge(last, on=["jockey", "horse"])
combo["first_ride_date"] = combo.merge(df.groupby(["jockey", "horse"])["date"].min().rename("f").reset_index(), on=["jockey", "horse"])["f"]
main_j = df.groupby("horse")["jockey"].agg(lambda s: s.value_counts().index[0]).rename("horse_main_jockey").reset_index()
combo = combo.merge(main_j, on="horse")
combo["combo_share_of_horse"] = combo.rides / combo.horse_rides
for N in (5, 10):
    sub = combo[(combo.rides >= N) & (combo.other_rides >= 3)]
    combo[f"rank_golden_N{N}"] = np.nan
    combo[f"rank_bad_N{N}"] = np.nan
    s1 = sub.sort_values(["uplift_win", "uplift_top3", "rides"], ascending=[False, False, False]).head(30)
    s2 = sub.sort_values(["uplift_win", "uplift_top3", "rides"], ascending=[True, True, False]).head(30)
    combo.loc[s1.index, f"rank_golden_N{N}"] = range(1, len(s1) + 1)
    combo.loc[s2.index, f"rank_bad_N{N}"] = range(1, len(s2) + 1)
combo = combo.sort_values(["rides", "win_rate"], ascending=[False, False])
ccols = ["jockey", "horse", "rides", "wins", "top3", "win_rate", "rentai_rate", "top3_rate", "avg_finish",
         "other_rides", "other_win_rate", "other_top3_rate", "other_avg_finish", "uplift_win", "uplift_top3",
         "uplift_avg_finish", "fisher_p_win", "horse_ran_2026", "horse_main_jockey", "combo_share_of_horse",
         "first_ride_date", "last_ride_date", "rank_golden_N5", "rank_bad_N5", "rank_golden_N10", "rank_bad_N10"]
combo[ccols].to_csv(f"{OUT}/jockey_horse_combos.csv", index=False, encoding="utf-8-sig", float_format="%.4f")

# ---------------- 6-4 H2H ----------------
h2h = collections.defaultdict(lambda: [0, 0, 0, 0.0])  # meetings, j1 ahead, ties, sum(finish diff j2-j1)
fin_df = df.dropna(subset=["finish"])
for rid, gg in fin_df.groupby("race_id"):
    js = gg[["jockey", "finish"]].values.tolist()
    for i in range(len(js)):
        for k in range(i + 1, len(js)):
            a, b = js[i], js[k]
            if a[0] > b[0]:
                a, b = b, a
            rec = h2h[(a[0], b[0])]
            rec[0] += 1
            if a[1] < b[1]:
                rec[1] += 1
            elif a[1] == b[1]:
                rec[2] += 1
            rec[3] += (b[1] - a[1])
H = pd.DataFrame([dict(jockey1=k[0], jockey2=k[1], meetings=v[0], j1_ahead=v[1], ties=v[2], j2_ahead=v[0] - v[1] - v[2],
                       mean_finish_diff_j2_minus_j1=v[3] / v[0]) for k, v in h2h.items()])
H["decided"] = H.meetings - H.ties
H["j1_ahead_rate"] = np.where(H.decided > 0, H.j1_ahead / H.decided, np.nan)
H["binom_p"] = [binom_p(a, d, 0.5) if d > 0 else np.nan for a, d in zip(H.j1_ahead, H.decided)]
H["binom_q_bh"] = bh(H.binom_p.fillna(1).values)
H = H.sort_values("meetings", ascending=False).reset_index(drop=True)
H["meetings_rank"] = H.index + 1
major = H[H.meetings >= 100].copy()
major["abs_dev"] = (major.j1_ahead_rate - 0.5).abs()
major = major.sort_values("abs_dev", ascending=False)
H["major_pair_deviation_rank"] = np.nan
H.loc[major.index, "major_pair_deviation_rank"] = range(1, len(major) + 1)
H["dominant_jockey"] = np.where(H.j1_ahead_rate > 0.5, H.jockey1, np.where(H.j1_ahead_rate < 0.5, H.jockey2, "互角"))
H["weaker_jockey"] = np.where(H.j1_ahead_rate > 0.5, H.jockey2, np.where(H.j1_ahead_rate < 0.5, H.jockey1, "互角"))
H.to_csv(f"{OUT}/jockey_h2h_matrix.csv", index=False, encoding="utf-8-sig", float_format="%.4f")

# ---------------- 6-5 multidim ----------------
M = []
def cut(col, name, sub=None):
    d0 = df if sub is None else sub
    for (jk, v), gg in d0.groupby(["jockey", col]):
        a = agg(gg).to_dict(); a.update(cut=name, jockey=jk, value=v); M.append(a)
    for v, gg in d0.groupby(col):
        a = agg(gg).to_dict(); a.update(cut=name, jockey="全騎手", value=v); M.append(a)
cut("layer", "騎手×3層")
cut("moist_band", "騎手×公式水分帯")
cut("gate_band", "騎手×枠番帯")
cut("sled_band", "騎手×斤量帯")
df["trainer_f"] = df["trainer"].fillna("欠損")
cut("trainer_f", "騎手×厩舎")
pe = df.dropna(subset=["in_box"]).copy()
for (jk, ib), gg in pe.groupby(["jockey", "in_box"]):
    a = agg(gg).to_dict()
    a.update(cut="騎手×予測BOX内外", jockey=jk, value=("予測BOX内(モデル上位3)" if ib == 1 else "予測BOX外"))
    a["mean_pred_rank"] = gg.pred_rank.mean()
    a["mean_rank_gap"] = gg.rank_gap.mean()
    M.append(a)
for ib, gg in pe.groupby("in_box"):
    a = agg(gg).to_dict()
    a.update(cut="騎手×予測BOX内外", jockey="全騎手", value=("予測BOX内(モデル上位3)" if ib == 1 else "予測BOX外"))
    a["mean_pred_rank"] = gg.pred_rank.mean()
    a["mean_rank_gap"] = gg.rank_gap.mean()
    M.append(a)
# model rank bands
def prb(p):
    if pd.isna(p):
        return None
    return "予測1-3位" if p <= 3 else ("予測4-5位" if p <= 5 else "予測6位以下")
pe["pred_band"] = pe.pred_rank.map(prb)
for (jk, v), gg in pe.groupby(["jockey", "pred_band"]):
    a = agg(gg).to_dict(); a.update(cut="騎手×予測順位帯", jockey=jk, value=v, mean_rank_gap=gg.rank_gap.mean()); M.append(a)
MD = pd.DataFrame(M)
MD.to_csv(f"{OUT}/jockey_multidim_patterns.csv", index=False, encoding="utf-8-sig", float_format="%.4f")

# ---------------- 6-6 losing streak rebound ----------------
df = df.sort_values(["date", "race_no", "umaban"]).reset_index(drop=True)
# week win record per jockey
wk_wins = df.groupby(["jockey", "week_idx"])["win"].sum().to_dict()
wk_rides = df.groupby(["jockey", "week_idx"]).size().to_dict()
prior_loss = np.zeros(len(df), dtype=int)
prior_oof = np.zeros(len(df), dtype=int)
prior_winless_weeks = np.zeros(len(df), dtype=int)
state_loss = collections.defaultdict(int)
state_oof = collections.defaultdict(int)
ridden_weeks = collections.defaultdict(list)
for i, r in enumerate(df.itertuples()):
    jk = r.jockey
    prior_loss[i] = state_loss[jk]
    prior_oof[i] = state_oof[jk]
    # prior ridden weeks strictly before current week
    wl_ = [w for w in ridden_weeks[jk] if w < r.week_idx]
    c = 0
    for w in reversed(wl_):
        if wk_wins[(jk, w)] == 0:
            c += 1
        else:
            break
    prior_winless_weeks[i] = c
    # update
    if r.win == 1:
        state_loss[jk] = 0
    else:
        state_loss[jk] += 1
    if r.top3 == 1:
        state_oof[jk] = 0
    else:
        state_oof[jk] += 1
    if not ridden_weeks[jk] or ridden_weeks[jk][-1] != r.week_idx:
        ridden_weeks[jk].append(r.week_idx)
df["prior_loss_streak"] = prior_loss
df["prior_oof_streak"] = prior_oof
df["prior_winless_weeks"] = prior_winless_weeks
def lb(s):
    if s == 0: return "0(前走勝利)"
    if s <= 5: return "1-5"
    if s <= 10: return "6-10"
    if s <= 20: return "11-20"
    if s <= 30: return "21-30"
    return "31+"
def ob_(s):
    if s == 0: return "0(前走3着内)"
    if s <= 5: return "1-5"
    if s <= 10: return "6-10"
    if s <= 20: return "11-20"
    return "21+"
def wb(s):
    return {0: "0(前の騎乗週に勝利あり/初週)", 1: "前週未勝利", 2: "2週連続未勝利"}.get(s, "3週以上連続未勝利")
df["loss_bucket"] = df.prior_loss_streak.map(lb)
df["oof_bucket"] = df.prior_oof_streak.map(ob_)
df["winless_week_bucket"] = df.prior_winless_weeks.map(wb)
df["model_low"] = np.where(df.pred_rank.isna(), np.nan, (df.pred_rank >= 5).astype(float))
df["upset_win"] = np.where(df.pred_rank.isna(), np.nan, ((df.pred_rank >= 5) & (df.win == 1)).astype(float))
LB_ORDER = ["0(前走勝利)", "1-5", "6-10", "11-20", "21-30", "31+"]
S = []
def streak_rows(col, name, order=None):
    for v, gg in df.groupby(col):
        ml = gg.dropna(subset=["model_low"])
        low = ml[ml.model_low == 1]
        S.append(dict(section="全体", streak_type=name, bucket=v, layer="全層", jockey="全騎手", rides=len(gg), wins=int(gg.win.sum()),
                      win_rate=gg.win.mean(), top3_rate=gg.top3.mean(), pred_eval_rides=len(ml),
                      model_low_rides=len(low), model_low_wins=int(low.win.sum()),
                      model_low_win_rate=(low.win.mean() if len(low) else np.nan),
                      upset_win_share_of_rides=(gg.upset_win.sum() / len(ml) if len(ml) else np.nan)))
    for (lay_, v), gg in df.groupby(["layer", col]):
        ml = gg.dropna(subset=["model_low"])
        low = ml[ml.model_low == 1]
        S.append(dict(section="全体×層", streak_type=name, bucket=v, layer=lay_, jockey="全騎手", rides=len(gg), wins=int(gg.win.sum()),
                      win_rate=gg.win.mean(), top3_rate=gg.top3.mean(), pred_eval_rides=len(ml),
                      model_low_rides=len(low), model_low_wins=int(low.win.sum()),
                      model_low_win_rate=(low.win.mean() if len(low) else np.nan),
                      upset_win_share_of_rides=(gg.upset_win.sum() / len(ml) if len(ml) else np.nan)))
streak_rows("loss_bucket", "直前連続未勝利数")
streak_rows("oof_bucket", "直前連続着外数(4着以下/非完走)")
streak_rows("winless_week_bucket", "連続無勝利週数")

# per jockey comparisons
J = []
conds = {
    "10連敗以上": df.prior_loss_streak >= 10,
    "20連敗以上": df.prior_loss_streak >= 20,
    "2週連続以上未勝利後": df.prior_winless_weeks >= 2,
}
for jk, gg in df.groupby("jockey"):
    base_wr = gg.win.mean(); base_t3 = gg.top3.mean()
    for cname, mask in conds.items():
        sub = gg[mask.loc[gg.index]]
        rest = gg[~mask.loc[gg.index]]
        n = len(sub)
        row = dict(section="騎手別", streak_type=cname, jockey=jk, layer="全層", rides=n, wins=int(sub.win.sum()),
                   win_rate=(sub.win.mean() if n else np.nan), top3_rate=(sub.top3.mean() if n else np.nan),
                   jockey_overall_rides=len(gg), jockey_overall_win_rate=base_wr, jockey_overall_top3_rate=base_t3,
                   other_rides=len(rest), other_win_rate=(rest.win.mean() if len(rest) else np.nan),
                   other_top3_rate=(rest.top3.mean() if len(rest) else np.nan))
        if n:
            row["win_rate_diff_vs_other"] = row["win_rate"] - row["other_win_rate"] if len(rest) else np.nan
            row["binom_p_win_vs_other"] = binom_p(sub.win.sum(), n, rest.win.mean()) if len(rest) else np.nan
            row["binom_p_top3_vs_other"] = binom_p(sub.top3.sum(), n, rest.top3.mean()) if len(rest) else np.nan
            low = sub[(sub.model_low == 1)]
            row["model_low_rides"] = len(low); row["model_low_wins"] = int(low.win.sum())
            row["model_low_win_rate"] = low.win.mean() if len(low) else np.nan
        J.append(row)
JJ = pd.DataFrame(J)
for c in ("binom_p_win_vs_other", "binom_p_top3_vs_other"):
    JJ[c.replace("binom_p", "bh_q")] = np.nan
    for cname, gg in JJ.groupby("streak_type"):
        m = gg[c].notna() & (gg.rides >= 30)
        if m.sum():
            JJ.loc[gg.index[m], c.replace("binom_p", "bh_q")] = bh(gg.loc[m, c].values)
# overall condition comparison
for cname, mask in conds.items():
    sub = df[mask]; rest = df[~mask]
    S.append(dict(section="全体条件比較", streak_type=cname, bucket=cname, layer="全層", jockey="全騎手", rides=len(sub),
                  wins=int(sub.win.sum()), win_rate=sub.win.mean(), top3_rate=sub.top3.mean(),
                  other_rides=len(rest), other_win_rate=rest.win.mean(), other_top3_rate=rest.top3.mean(),
                  binom_p_win_vs_other=binom_p(sub.win.sum(), len(sub), rest.win.mean())))
    for lay_, gl_ in df.groupby("layer"):
        s2 = gl_[mask.loc[gl_.index]]; r2 = gl_[~mask.loc[gl_.index]]
        S.append(dict(section="全体条件比較×層", streak_type=cname, bucket=cname, layer=lay_, jockey="全騎手", rides=len(s2),
                      wins=int(s2.win.sum()), win_rate=(s2.win.mean() if len(s2) else np.nan), top3_rate=(s2.top3.mean() if len(s2) else np.nan),
                      other_rides=len(r2), other_win_rate=r2.win.mean(), other_top3_rate=r2.top3.mean(),
                      binom_p_win_vs_other=binom_p(s2.win.sum(), len(s2), r2.win.mean()) if len(s2) else np.nan))
ST = pd.concat([pd.DataFrame(S), JJ], ignore_index=True)
ST.to_csv(f"{OUT}/jockey_losing_streak_rebound.csv", index=False, encoding="utf-8-sig", float_format="%.4f")
df.to_csv(f"{OUT}/horse_rides_dataset.csv", index=False, encoding="utf-8-sig")

json.dump(summary, open(f"{OUT}/summary_stats.json", "w"), ensure_ascii=False, indent=1, default=str)
print(json.dumps(summary, ensure_ascii=False, indent=1, default=str))
