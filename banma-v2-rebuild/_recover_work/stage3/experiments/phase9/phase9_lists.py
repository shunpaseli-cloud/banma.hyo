import warnings; warnings.filterwarnings("ignore")
import pandas as pd, numpy as np
R = pd.read_pickle("phase9_race_table.pkl"); H = pd.read_pickle("phase9_oos_horses.pkl")
a2 = R[(R.layer == "≤3歳") & R.age2race].copy()
a2["grp"] = np.select([(a2.bhit == 1) & (a2.phit == 0), (a2.phit == 1) & (a2.bhit == 0), (a2.bhit == 1) & (a2.phit == 1)], ["本番のみ", "P4のみ", "両方"], "外れ")
h = H[H.rid.isin(a2.rid)].merge(a2[["rid", "grp", "bbox", "pbox"]], on="rid")
h["placed"] = h.finish.between(1, 3)
h["in_b"] = [str(u) in b.split("-") for u, b in zip(h.umaban, h.bbox)]
h["in_p"] = [str(u) in b.split("-") for u, b in zip(h.umaban, h.pbox)]
h["name"] = h.horse_key.str.split("|").str[0]
out = []
for g, payc in [("本番のみ", "bpay"), ("P4のみ", "ppay"), ("両方", "bpay")]:
    for _, rr in a2[a2.grp == g].sort_values(payc, ascending=False).iterrows():
        pl = h[(h.rid == rr.rid) & h.placed].sort_values("finish")
        rec = {"群": g, "rid": rr.rid, "日付": rr.date, "払戻": int(rr[payc]), "本番BOX": rr.bbox, "P4BOX": rr.pbox, "頭数": int(rr.n_runners)}
        parts = []
        for _, p in pl.iterrows():
            tag = "★" if ((g == "本番のみ" and not p.in_p) or (g == "P4のみ" and not p.in_b)) else ""
            fmt = lambda v, d=0: "-" if pd.isna(v) else (f"{v:.{d}f}")
            parts.append(f"{int(p.finish)}着{tag} {int(p.umaban)}番{p['name']}(出走{fmt(p.career_starts)}回/前走{fmt(p.prev_finish)}着/重量{fmt(p.sled)}/前走馬体重{fmt(p.prev_bw)}/検査{fmt(p["at_time"],1)}秒/父{p.sire if isinstance(p.sire,str) else '-'}/本番{int(p.bkrk)}位/P4 {int(p.p4rk)}位)")
        rec["3着内馬"] = " ｜ ".join(parts)
        out.append(rec)
L = pd.DataFrame(out)
L.to_csv("phase9_exclusive_hit_races.csv", index=False)
for g in ["本番のみ", "P4のみ", "両方"]:
    print("=====", g)
    for _, r in L[L.群 == g].iterrows():
        d = r.日付; ds = f"{int(d[5:7])}月{int(d[8:10])}日"
        print(f"{d[:4]}年{ds} {r.rid[-3:]} 払戻{r.払戻:,}円 本番{r.本番BOX} P4 {r.P4BOX} ｜ {r['3着内馬']}")
