import warnings; warnings.filterwarnings("ignore")
import pandas as pd, numpy as np
OUT = "/home/workdir/banma-v2-rebuild/experiments/phase9/"
R = pd.read_pickle(OUT + "phase9_race_table.pkl")
H = pd.read_pickle(OUT + "phase9_oos_horses.pkl")
a2 = R[(R.layer == "≤3歳") & R.age2race].copy()
a2["grp"] = np.select([(a2.bhit == 1) & (a2.phit == 0), (a2.phit == 1) & (a2.bhit == 0), (a2.bhit == 1) & (a2.phit == 1)],
                      ["本番のみ", "P4のみ", "両方"], "どちらも外れ")
print(a2.groupby("grp").agg(R=("rid", "size"), bpay=("bpay", "sum"), ppay=("ppay", "sum")).assign(
    bret=lambda d: d.bpay / len(a2) / 6 * 100, pret=lambda d: d.ppay / len(a2) / 6 * 100).round(2))
print("BOX一致", (a2.bbox == a2.pbox).sum(), "/", len(a2))
# overlap of boxes
def ov(a, b): return len(set(a.split("-")) & set(b.split("-")))
a2["box_overlap"] = [ov(x, y) for x, y in zip(a2.bbox, a2.pbox)]
print(a2.box_overlap.value_counts().sort_index())
# placed horses
h = H[H.rid.isin(a2.rid)].copy()
h = h.merge(a2[["rid", "grp", "bbox", "pbox", "bpay", "ppay", "year", "month"]], on="rid")
h["placed"] = h.finish.between(1, 3)
pl = h[h.placed].copy()
pl["in_b"] = [str(u) in b.split("-") for u, b in zip(pl.umaban, pl.bbox)]
pl["in_p"] = [str(u) in b.split("-") for u, b in zip(pl.umaban, pl.pbox)]
cols = ["career_starts", "prev_finish", "sled", "prev_bw", "at_time", "at_time__rp", "at_attempts", "bkrk", "p4rk", "ped_sire_a2_top3", "days_since", "n_runners"]
rows = []
for g in ["本番のみ", "P4のみ", "両方"]:
    x = pl[pl.grp == g]
    r = {"群": g, "R": x.rid.nunique(), "3着内馬": len(x), "本番BOX内": round(x.in_b.mean(), 3), "P4BOX内": round(x.in_p.mean(), 3)}
    for c in cols:
        r[c] = round(x[c].astype(float).mean(), 2)
    rows.append(r)
print(pd.DataFrame(rows).to_string(index=False))
# rank distribution of placed horses
for g in ["本番のみ", "P4のみ", "両方"]:
    x = pl[pl.grp == g]
    print(g, "本番順位", x.bkrk.value_counts().sort_index().to_dict())
    print(g, "P4順位  ", x.p4rk.value_counts().sort_index().to_dict())
