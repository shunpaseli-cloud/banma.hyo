#!/usr/bin/env python3
"""Step 1: Extend canonical_races.json and races_unified.json from 2026-11-07 to 2026-12-14 (read-only on all inputs)."""
import json, re, unicodedata
from collections import defaultdict
import pandas as pd

DS = "/home/workdir/banma-hyo/data/banei_dataset_2023_20261214"
OUT = "/home/workdir/banma-hyo/validations/v3_replay_20261108_1214/outputs"

N = lambda s: unicodedata.normalize("NFKC", str(s or ""))
LAD = {"A1": 1, "A2": 2, "B1": 3, "B2": 4, "B3": 5, "B4": 6, "C1": 7, "C2": 8}

def parse_class(name):
    n = N(name).replace(" ", "").replace("\u3000", "")
    ms = list(re.finditer(r"([23])歳([A-D])(?:-(\d+))?", n))
    m = ms[-1] if ms else None
    if m:
        return ("Y", "ABCD".index(m.group(2)) + 1 + (int(m.group(3)) / 20 if m.group(3) else 0.0), m.group(0))
    ms = list(re.finditer(r"([ABC][12]|B[34])(?:-(\d+))?", n))
    m = ms[-1] if ms else None
    if m:
        return ("G", LAD[m.group(1)] + (int(m.group(2)) / 20 if m.group(2) else 0.0), m.group(0))
    if "オープン" in n:
        return ("G", 0.0, "オープン")
    if "選抜" in n:
        return (("Y", 0.5, "2歳選抜") if "2歳選抜" in n else ("G", 0.0, "選抜"))
    if n.endswith("2歳新馬"):
        return ("Y", 5.0, "2歳新馬")
    return (None, None, None)

def fmt_birth(v):
    if pd.isna(v): return ""
    s = str(v).strip()
    if s.endswith(".0"): s = s[:-2]
    return s

def main():
    rp = pd.read_csv(f"{DS}/races_pre.csv")
    ep = pd.read_csv(f"{DS}/entries_pre.csv")
    bw = pd.read_csv(f"{DS}/entries_raceday_bodyweight.csv")
    mo = pd.read_csv(f"{DS}/race_moisture_official.csv")
    lh = pd.read_csv(f"{DS}/labels_results_horse.csv")
    lr = pd.read_csv(f"{DS}/labels_results_race.csv")
    lp = pd.read_csv(f"{DS}/labels_payouts.csv")

    # Filter new period 2026-11-08..2026-12-14
    rp_new = rp[rp["date"] >= "2026-11-08"].sort_values(["date", "race_no"])
    mo_map = dict(zip(mo["rid"], mo["official_moisture_pct"]))
    lr_map = lr.set_index("rid").to_dict("index")

    # Trifecta payouts per rid
    tri_map = defaultdict(list)
    lp_tri = lp[lp["bet_type"].isin(["trifecta", "3連単", "三連単"])] if "bet_type" in lp.columns else pd.DataFrame()
    if len(lp_tri) == 0:
        # fallback to kitformat
        lpk = pd.read_csv(f"{DS}/labels_trifecta_payouts_kitformat.csv")
        for _, row in lpk.iterrows():
            c = [int(x) for x in str(row["combo_set"]).split("-")]
            tri_map[row["rid"]].append({"combo": c, "yen": int(row["yen_per_100"])})
    else:
        for _, row in lp_tri.iterrows():
            c = [int(x) for x in re.split(r"[-→]", str(row["combination"]))]
            tri_map[row["rid"]].append({"combo": c, "yen": int(row["yen_per_100"])})

    # Merge horse tables for new period
    ep_new = ep[ep["date"] >= "2026-11-08"].merge(
        bw[["rid", "horse_no", "raceday_body_weight_kg"]], on=["rid", "horse_no"], how="left"
    ).merge(
        lh[["rid", "horse_no", "label_finish", "label_status", "label_actual_starter"]], on=["rid", "horse_no"], how="left"
    )
    by_rid = {rid: g.sort_values("horse_no") for rid, g in ep_new.groupby("rid")}

    st_to_canon = {"finished": "finished", "did_not_finish": "競走中止", "disqualified": "失格"}

    # 1. Extend canonical_races.json
    canon = json.load(open("/workspace/banma_confidence_backtest_2023_2026/canonical_races.json"))
    canon = [r for r in canon if r["date"] <= "2026-11-07"]
    new_canon = []
    for _, r in rp_new.iterrows():
        rid = r["rid"]
        g = by_rid[rid]
        entries = []
        for _, h in g.iterrows():
            if not bool(h["label_actual_starter"]):
                continue
            st = st_to_canon.get(h["label_status"], "finished")
            fin = int(h["label_finish"]) if (st == "finished" and pd.notna(h["label_finish"])) else None
            entries.append({
                "horse_id": f"{rid}-{int(h['horse_no']):02d}",
                "name": str(h["name"]),
                "birth_date": fmt_birth(h["birth_date"]),
                "umaban": int(h["horse_no"]),
                "gate": float(h["gate"]) if pd.notna(h["gate"]) else None,
                "sex": str(h["sex"]),
                "age": float(h["age"]) if pd.notna(h["age"]) else None,
                "sled_weight": float(h["sled_weight_kg"]) if pd.notna(h["sled_weight_kg"]) else None,
                "body_weight": float(h["raceday_body_weight_kg"]) if pd.notna(h["raceday_body_weight_kg"]) else None,
                "jockey": str(h["jockey"]),
                "finish": fin,
                "status": st,
            })
        m_val = float(mo_map[rid]) if pd.notna(mo_map.get(rid)) else None
        new_canon.append({
            "race_id": rid,
            "date": str(r["date"]),
            "year": int(str(r["date"])[:4]),
            "race_no": int(r["race_no"]),
            "name": str(r["race_name_official"]),
            "moisture": m_val,
            "distance": float(r["distance_m"]) if pd.notna(r["distance_m"]) else 200.0,
            "actual_starters": len(entries),
            "status": "eligible",
            "trifecta_payouts": tri_map.get(rid, []),
            "entries": entries,
        })
    canon.extend(new_canon)
    canon.sort(key=lambda x: x["race_id"])
    json.dump(canon, open(f"{OUT}/canonical_races_20261214.json", "w"), ensure_ascii=False)
    print(f"canonical_races_20261214.json: {len(canon)} races (added {len(new_canon)}, max date {canon[-1]['date']})")

    # 2. Extend races_unified.json
    uni_orig = json.load(open("/workspace/banma_card_horse_score_experiment/races_unified.json"))
    uni_1108_orig = {r["rid"]: r for r in uni_orig if r["date"] == "2026-11-08"}
    uni = [r for r in uni_orig if r["date"] <= "2026-11-07"]
    new_uni = []
    for _, r in rp_new.iterrows():
        rid = r["rid"]
        g = by_rid[rid]
        hs = []
        for _, h in g.iterrows():
            st = str(h["label_status"]) if pd.notna(h["label_status"]) else "finished"
            if st == "race_canceled": continue
            starter = bool(h["label_actual_starter"])
            fin = int(h["label_finish"]) if (st == "finished" and pd.notna(h["label_finish"])) else None
            bstr = fmt_birth(h["birth_date"])
            hs.append({
                "no": int(h["horse_no"]),
                "key": N(h["name"]) + "|" + bstr,
                "age": int(h["age"]) if pd.notna(h["age"]) else None,
                "sex": str(h["sex"]),
                "birth": bstr,
                "w": float(h["sled_weight_kg"]) if pd.notna(h["sled_weight_kg"]) else None,
                "jockey": str(h["jockey"]),
                "finish": fin,
                "status": st,
                "starter": starter,
                "popularity": None,  # strictly excluded (point-in-time)
            })
        rname = str(r["race_name_official"]) if pd.notna(r["race_name_official"]) else ""
        ct, cv, craw = parse_class(rname)
        if ct is None and pd.notna(r.get("race_class_raw")):
            ct, cv, craw = parse_class(str(r["race_class_raw"]))
        tris = tri_map.get(rid, [])
        new_uni.append({
            "rid": rid,
            "cid": str(r["race_key"]),
            "date": str(r["date"]),
            "name": rname,
            "ctype": ct,
            "cval": cv,
            "craw": craw,
            "age_cond": str(r["age_condition_raw"]) if pd.notna(r["age_condition_raw"]) else None,
            "horses": hs,
            "trifecta": [x["combo"] for x in tris],
            "tri_yen": [x["yen"] for x in tris],
            "pdf_verified": False,
            "src": "dataset_20261214",
        })
    # Sanity check 2026-11-08 against original races_unified.json
    mism = 0
    for r in new_uni:
        if r["rid"] in uni_1108_orig:
            o = uni_1108_orig[r["rid"]]
            if (r["ctype"], r["cval"]) != (o["ctype"], o["cval"]):
                print(f"  11/08 class diff {r['rid']}: new=({r['ctype']},{r['cval']},{r['name']}) vs orig=({o['ctype']},{o['cval']},{o['name']})")
                mism += 1
            if len(r["horses"]) != len(o["horses"]):
                print(f"  11/08 horses len diff {r['rid']}")
                mism += 1
    print(f"11/08 check vs original races_unified: {mism} diffs")
    uni.extend(new_uni)
    uni.sort(key=lambda x: (x["date"], x["rid"]))
    json.dump(uni, open(f"{OUT}/races_unified_20261214.json", "w"), ensure_ascii=False)
    print(f"races_unified_20261214.json: {len(uni)} races (added {len(new_uni)}, max date {uni[-1]['date']})")

if __name__ == "__main__":
    main()
