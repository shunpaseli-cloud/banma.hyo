#!/usr/bin/env python3
"""Horse-level pre-race (point-in-time) features for sel/con/recent races. Read-only upstream.
History features use only races on strictly earlier meeting days (same as production feature convention).
Popularity/odds are never read."""
import sys, os, json, math, re
from collections import defaultdict
import numpy as np, pandas as pd

MY = "/home/workdir/banma-hyo/validations/high_moisture_3pct_analysis_20261220"
EXT = "/home/workdir/banma-hyo/validations/k_top3mass_forward_20261220/work"
DS = "/home/workdir/banma-hyo/data/banei_dataset_2023_20261214"

rt = pd.read_csv(f"{MY}/work/race_variants.csv")
# fill 12/20 official moisture from saved NAR RaceMarkTable pages (馬場：x.x)
import glob
for i in range(1, 13):
    rid = f"20261220-R{i:02d}"
    for f in sorted(glob.glob(f"/home/workdir/banma-hyo/validations/results_20261220_live/raw/mark_R{i:02d}*.html"), reverse=True):
        m = re.search(r"馬場：([0-9.]+)", open(f, encoding="utf-8", errors="ignore").read())
        if m:
            rt.loc[rt.rid == rid, "official"] = float(m.group(1)); break
rt.to_csv(f"{MY}/work/race_table.csv", index=False)
off = dict(zip(rt.rid, rt.official))

uni = json.load(open(f"{EXT}/races_unified_ext.json"))
day20 = {r["rid"]: r for r in json.load(open("/home/workdir/banma-hyo/validations/history_refresh_20261220_eod/day20_unified.json"))}
marks20 = json.load(open("/home/workdir/banma-hyo/validations/history_refresh_20261220_eod/marks_1220.json"))
U = {}
for r in uni:
    U[r["rid"]] = r
for rid, r in day20.items():
    U[rid] = r  # replace with result-filled version

canon = {r["race_id"]: r for r in json.load(open(f"{EXT}/canonical_races_ext.json"))}
bw = {}
tm = {}
def parse_time(s):
    if s is None or (isinstance(s, float) and np.isnan(s)): return np.nan
    s = str(s).strip()
    if not s or not s.replace(".", "").isdigit(): return np.nan
    if "." in s:
        a, b = s.split("."); return int(a) * 60 + float("0." + b) * 10 * 6 if len(a) <= 2 else np.nan
    v = int(s)
    # NAR format: e.g. 2024 -> 2:02.4 ; 3 digits 59.x? treat last digit tenths, preceding 2 = seconds, rest minutes
    t = v % 10; sec = (v // 10) % 100; mnt = v // 1000
    return mnt * 60 + sec + t / 10
for rid, r in canon.items():
    for e in r.get("entries") or []:
        if e.get("body_weight") is not None: bw[(rid, int(e["umaban"]))] = float(e["body_weight"])
lab = pd.read_csv(f"{DS}/labels_results_horse.csv", low_memory=False)
for rid, no, t in zip(lab.rid, lab.horse_no, lab.label_finish_time_raw):
    v = parse_time(t)
    if np.isfinite(v): tm[(rid, int(no))] = v
for rid, hs in marks20.items():
    for no, h in hs.items():
        if h.get("bw") is not None: bw[(rid, int(no))] = float(h["bw"])
        v = parse_time(h.get("time"))
        if np.isfinite(v): tm[(rid, int(no))] = v
# check time parse
chk = [(k, tm[k]) for k in list(tm)[:5]]
print("time sample", chk, "n times", len(tm), "n bw", len(bw))

# gate from entries_pre
ep = pd.read_csv(f"{DS}/entries_pre.csv", usecols=["rid", "horse_no", "gate", "sled_weight_kg"])
gate = {(r, int(n)): g for r, n, g in zip(ep.rid, ep.horse_no, ep.gate)}

# race moisture for history: official if available else none
def race_moist(rid):
    v = off.get(rid, np.nan)
    if v is None or not np.isfinite(v):
        c = canon.get(rid)
        v = c.get("moisture") if c else None
    return float(v) if v is not None else np.nan

bydate = defaultdict(list)
for rid, r in U.items(): bydate[r["date"]].append(r)

hist = defaultdict(list)   # key -> list of past starts
elo = defaultdict(lambda: 1500.0)
K_ELO = 24.0
rows = []
target = set(rt.rid)
from datetime import date as _d
def dd(s): return _d(int(s[:4]), int(s[5:7]), int(s[8:10]))

for date in sorted(bydate):
    todays = []
    for race in sorted(bydate[date], key=lambda r: r["rid"]):
        rid = race["rid"]
        st = [h for h in race["horses"] if h.get("starter")]
        n = len(st)
        if rid in target and n > 0:
            # race median time for speed normalisation (past races only used later)
            for h in st:
                no = int(h["no"]); H = hist[h["key"]]
                f = dict(rid=rid, no=no, key=h["key"], age=h.get("age"), sex=h.get("sex"), sled=h.get("w"),
                         gate=gate.get((rid, no), np.nan), field=n, starts=len(H))
                last = H[-1] if H else None
                f["prev_bw"] = last["bw"] if last else np.nan
                f["prev_bw_change"] = (last["bw"] - H[-2]["bw"]) if (len(H) >= 2 and np.isfinite(last["bw"]) and np.isfinite(H[-2]["bw"])) else np.nan
                f["bw_today_minus_prev"] = (bw.get((rid, no), np.nan) - last["bw"]) if last else np.nan
                f["form_last1"] = last["nf"] if last else np.nan
                l3 = [x["nf"] for x in H[-3:]] if H else []
                f["form_last3_mean"] = float(np.mean(l3)) if l3 else np.nan
                l5 = H[-5:]
                f["top3_rate_last5"] = float(np.mean([x["top3"] for x in l5])) if l5 else np.nan
                f["prev_finish"] = last["fin"] if last else np.nan
                sp = [x["spd"] for x in l3 if np.isfinite(x["spd"])]
                f["speed_last3"] = float(np.mean(sp)) if sp else np.nan
                f["speed_last1"] = last["spd"] if last else np.nan
                best = [x["spd"] for x in H if np.isfinite(x["spd"])]
                f["speed_best"] = float(np.max(best)) if best else np.nan
                # class up/down
                cu = cd = np.nan
                if last and race.get("ctype") and last["ctype"] == race.get("ctype") and last["cval"] is not None and race.get("cval") is not None:
                    cu = 1.0 if race["cval"] < last["cval"] else 0.0
                    cd = 1.0 if race["cval"] > last["cval"] else 0.0
                f["class_up"] = cu; f["class_down"] = cd
                f["class_change"] = (last["cval"] - race["cval"]) if (last and last["cval"] is not None and race.get("cval") is not None and last["ctype"] == race.get("ctype")) else np.nan
                f["elo"] = elo[h["key"]]
                if len(H) >= 1:
                    f["elo_trend3"] = elo[h["key"]] - H[-min(3, len(H))]["elo_pre"]
                else:
                    f["elo_trend3"] = np.nan
                f["days_since"] = (dd(date) - dd(last["date"])).days if last else np.nan
                # past high-moisture record
                wet = [x for x in H if np.isfinite(x["moist"]) and x["moist"] >= 3.0]
                f["wet3_n"] = len(wet)
                f["wet3_top3_rate"] = float(np.mean([x["top3"] for x in wet])) if wet else np.nan
                f["wet3_nf_mean"] = float(np.mean([x["nf"] for x in wet])) if wet else np.nan
                dry = [x for x in H if np.isfinite(x["moist"]) and x["moist"] < 1.8]
                f["dry_top3_rate"] = float(np.mean([x["top3"] for x in dry])) if dry else np.nan
                f["wet3_minus_dry_top3"] = (f["wet3_top3_rate"] - f["dry_top3_rate"]) if (wet and dry) else np.nan
                rain = [x for x in H if np.isfinite(x["moist"]) and x["moist"] >= 1.8]
                f["wet18_top3_rate"] = float(np.mean([x["top3"] for x in rain])) if rain else np.nan
                f["prev_dnf"] = 1.0 if (last and last["dnf"]) else 0.0
                # label (post-race, used only as outcome)
                dnf = h.get("status") in ("did_not_finish", "disqualified") or h.get("finish") is None
                f["finish"] = np.nan if dnf else h.get("finish")
                f["top3"] = int((not dnf) and h.get("finish") is not None and h["finish"] <= 3)
                f["win"] = int((not dnf) and h.get("finish") == 1)
                rows.append(f)
        todays.append((race, st))
    # update history after the meeting day
    newelo = {}
    for race, st in todays:
        n = len(st)
        if n < 2: continue
        rid = race["rid"]
        times = [tm.get((rid, int(h["no"])), np.nan) for h in st]
        tv = [t for t in times if np.isfinite(t)]
        med = float(np.median(tv)) if tv else np.nan
        rk = []
        for h in st:
            dnf = h.get("status") in ("did_not_finish", "disqualified") or h.get("finish") is None
            rk.append(n + 1 if dnf else int(h["finish"]))
        rk = np.array(rk, float); Rr = np.array([elo[h["key"]] for h in st])
        for i, h in enumerate(st):
            others = np.arange(n) != i
            S = (np.sum(rk[others] > rk[i]) + 0.5 * np.sum(rk[others] == rk[i])) / (n - 1)
            E = np.mean(1 / (1 + 10 ** ((Rr[others] - Rr[i]) / 400)))
            newelo[h["key"]] = Rr[i] + K_ELO * (S - E)
            dnf = rk[i] == n + 1
            fin = None if dnf else int(rk[i])
            t = times[i]
            spd = (med - t) if (np.isfinite(t) and np.isfinite(med) and not dnf) else np.nan  # + = faster than race median
            hist[h["key"]].append(dict(date=race["date"], rid=rid, nf=0.0 if dnf else ((n - fin) / (n - 1) if n > 1 else 1.0),
                                       top3=int(fin is not None and fin <= 3), fin=fin, dnf=dnf,
                                       bw=bw.get((rid, int(h["no"])), np.nan), spd=spd,
                                       ctype=race.get("ctype"), cval=race.get("cval"), moist=race_moist(rid),
                                       elo_pre=Rr[i]))
    elo.update(newelo)

hf = pd.DataFrame(rows)
ranks = pd.read_csv(f"{MY}/work/horse_ranks.csv")
hf = hf.merge(ranks, on=["rid", "no"], how="left")
hf = hf.merge(rt[["rid", "date", "period", "layer", "official", "yhat", "LAG", "S2_eff", "box_prod", "hit_prod"]], on="rid", how="left")
hf.to_csv(f"{MY}/work/horse_features.csv", index=False)
print(len(hf), hf.groupby(["period", "layer"]).size())
print(hf[["prev_bw", "speed_last3", "elo", "days_since", "wet3_n", "prod_rank", "gate"]].describe().T)
