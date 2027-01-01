#!/usr/bin/env python3
"""Extend v3_replay canonical/unified (<=2026-12-14) with 12/19 (results) and 12/20-21 (cards only). Read-only on inputs."""
import json, re, html, unicodedata
import pandas as pd
REP = "/home/workdir/banma-hyo/validations/v3_replay_20261108_1214/outputs"
DATA = "/home/workdir/banma-hyo/validations/sel_pick_deploy_20261217/repo/frontend/src/data"
PR = "/home/workdir/banma-hyo/validations/predictions_20261219_21"
DS = "/home/workdir/banma-hyo/data/banei_dataset_2023_20261214"
W = "/home/workdir/banma-hyo/validations/k_top3mass_forward_20261220/work"
N = lambda s: unicodedata.normalize("NFKC", str(s or ""))
LAD = {"A1": 1, "A2": 2, "B1": 3, "B2": 4, "B3": 5, "B4": 6, "C1": 7, "C2": 8}
def parse_class(name):  # copied from v3_replay 01_build_upstream.py
    n = N(name).replace(" ", "").replace("\u3000", "")
    ms = list(re.finditer(r"([23])歳([A-D])(?:-(\d+))?", n))
    m = ms[-1] if ms else None
    if m:
        return ("Y", "ABCD".index(m.group(2)) + 1 + (int(m.group(3)) / 20 if m.group(3) else 0.0), m.group(0))
    ms = list(re.finditer(r"([ABC][12]|B[34])(?:-(\d+))?", n))
    m = ms[-1] if ms else None
    if m:
        return ("G", LAD[m.group(1)] + (int(m.group(2)) / 20 if m.group(2) else 0.0), m.group(0))
    if "オープン" in n: return ("G", 0.0, "オープン")
    if "選抜" in n: return (("Y", 0.5, "2歳選抜") if "2歳選抜" in n else ("G", 0.0, "選抜"))
    if n.endswith("2歳新馬"): return ("Y", 5.0, "2歳新馬")
    return (None, None, None)

canon = json.load(open(f"{REP}/canonical_races_20261214.json"))
uni = json.load(open(f"{REP}/races_unified_20261214.json"))
birth = {}
for r in canon:
    for e in r["entries"]:
        birth.setdefault(N(e["name"]).replace(" ", ""), set()).add(e["birth_date"])
ep = pd.read_csv(f"{DS}/entries_pre.csv")
for n_, b_ in zip(ep.name, ep.birth_date):
    if pd.notna(b_):
        s = str(b_).strip(); s = s[:-2] if s.endswith(".0") else s
        birth.setdefault(N(n_).replace(" ", ""), set()).add(s)
ver = json.load(open(f"{DATA}/verified_results.json"))["races"]

def sn_body(day, rno):
    s = open(f"{PR}/results/raw/sn_R{rno:02d}.html", encoding="utf-8", errors="ignore").read()
    t = html.unescape(re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", s)))
    i = t.find("競走成績 着順"); seg = t[i:i + 6000]
    out = {}
    for m in re.finditer(r"(\S+?)\s+(牡|牝|セン?)(\d+)\s*/\s*(\d+)\s*\(", seg):
        out[N(m.group(1)).replace(" ", "")] = float(m.group(4))
    return out

layers = {}; new_canon = []; new_uni = []; notes = []
for day in ("19", "20", "21"):
    card = json.load(open(f"{DATA}/racecards/racecard_2026-12-{day}.json"))
    nar = json.load(open(f"{PR}/d{day}/nar.json"))
    date = f"2026-12-{day}"
    for rc in card["races"]:
        rid = rc["race_id"]; rno = rc["race_no"]
        L = {"≤3歳": "Y", "≧4歳": "O_normal", "≥4歳": "O_normal"}[rc["layer"]]
        if rc.get("grade"): L = "O_graded"
        layers[rid] = L
        narent = {int(e["umaban"]): e for e in nar[str(rno)]["entries"]}
        res = ver.get(rid) if day == "19" else None
        fin = {}; stat = {}
        if res:
            for f in res["finishes"]:
                fin[int(f["umaban"])] = f["finish"]; stat[int(f["umaban"])] = f["status"]
        bw = sn_body(day, rno) if day == "19" else {}
        moist = None
        if day == "19":
            s = open(f"{PR}/results/raw/mark_R{rno:02d}.html", encoding="utf-8", errors="ignore").read()
            t = html.unescape(re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", s)))
            moist = float(re.search(r"馬場：\s*([\d.]+)", t).group(1))
        ents_c = []; hs = []
        for e in rc["entries"]:
            u = int(e["umaban"]); nm = N(e["name"]).replace(" ", "")
            b = birth.get(nm)
            if not b or len(b) != 1:
                notes.append((rid, u, e["name"], "birth", sorted(b) if b else None)); b = ""
            else: b = list(b)[0]
            jk = narent[u]["jockey_abbr"]
            st_raw = stat.get(u, "finished" if res else None)
            scratched = st_raw in ("excluded", "withdrawn", " scratched", "scratch", "cancelled")
            if st_raw == "dnf": st_c, st_u = "競走中止", "did_not_finish"
            elif st_raw == "disqualified": st_c, st_u = "失格", "disqualified"
            elif scratched: st_c, st_u = None, st_raw
            elif st_raw in ("finished", None): st_c, st_u = "finished", "finished"
            else:
                notes.append((rid, u, "status", st_raw)); st_c, st_u = "finished", "finished"
            f_ = fin.get(u) if st_u == "finished" else None
            body = bw.get(nm)
            if day == "19" and body is None and not scratched: notes.append((rid, u, e["name"], "bw missing"))
            if not scratched:
                ents_c.append({"horse_id": f"{rid}-{u:02d}", "name": str(e["name"]), "birth_date": b, "umaban": u,
                               "gate": float(e["gate"]), "sex": str(e["sex"]), "age": float(e["age"]),
                               "sled_weight": float(e["sled_weight"]), "body_weight": body, "jockey": jk,
                               "finish": int(f_) if f_ is not None else None, "status": st_c})
            hs.append({"no": u, "key": nm + "|" + b, "age": int(e["age"]), "sex": str(e["sex"]), "birth": b,
                       "w": float(e["sled_weight"]), "jockey": jk, "finish": int(f_) if f_ is not None else None,
                       "status": st_u, "starter": not scratched, "popularity": None})
        tris = res["payouts"]["trifecta"] if res else []
        rname = N(rc["race_name"]).replace(" ", "")
        new_canon.append({"race_id": rid, "date": date, "year": 2026, "race_no": rno, "name": rname, "moisture": moist,
                          "distance": 200.0, "actual_starters": len(ents_c), "status": "eligible" if res else "upcoming",
                          "trifecta_payouts": [{"combo": t["combo"], "yen": t["yen"]} for t in tris], "entries": ents_c})
        ct, cv, craw = parse_class(rname)
        new_uni.append({"rid": rid, "cid": f"{date}:03:{rno:02d}", "date": date, "name": rname, "ctype": ct, "cval": cv,
                        "craw": craw, "age_cond": None, "horses": hs, "trifecta": [t["combo"] for t in tris],
                        "tri_yen": [t["yen"] for t in tris], "pdf_verified": False, "src": "racecard_results_20261219_21"})
canon2 = sorted(canon + new_canon, key=lambda x: x["race_id"])
uni2 = sorted(uni + new_uni, key=lambda x: (x["date"], x["rid"]))
json.dump(canon2, open(f"{W}/canonical_races_ext.json", "w"), ensure_ascii=False)
json.dump(uni2, open(f"{W}/races_unified_ext.json", "w"), ensure_ascii=False)
json.dump(layers, open(f"{W}/layers_new.json", "w"), ensure_ascii=False, indent=1)
print("added", len(new_canon), "notes", notes)
for r in new_canon:
    print(r["race_id"], layers[r["race_id"]], r["name"], r["moisture"], len(r["entries"]), [(e["umaban"], e["finish"], e["status"], e["body_weight"], e["jockey"]) for e in r["entries"]] if r["date"] == "2026-12-19" else "", r["trifecta_payouts"])
for r in new_uni:
    if r["ctype"] is None: print("class parse fail", r["rid"], r["name"])
print({k: v for k, v in layers.items()})
