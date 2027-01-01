import warnings; warnings.filterwarnings("ignore")
import pandas as pd, numpy as np
OUT = "/home/workdir/banma-v2-rebuild/experiments/phase9/"
R = pd.read_pickle(OUT + "phase9_race_table.pkl")
H = pd.read_pickle(OUT + "phase9_oos_horses.pkl")
a2 = R[(R.layer == "≤3歳") & R.age2race].copy()
a2["grp"] = np.select([(a2.bhit == 1) & (a2.phit == 0), (a2.phit == 1) & (a2.bhit == 0), (a2.bhit == 1) & (a2.phit == 1)],
                      ["本番のみ", "P4のみ", "両方"], "どちらも外れ")
h = H[H.rid.isin(a2.rid)].merge(a2[["rid", "grp", "bbox", "pbox", "bpay", "ppay", "year", "month"]], on="rid")
h["placed"] = h.finish.between(1, 3)
h["in_b"] = [str(u) in b.split("-") for u, b in zip(h.umaban, h.bbox)]
h["in_p"] = [str(u) in b.split("-") for u, b in zip(h.umaban, h.pbox)]
h["name"] = h.horse_key.str.split("|").str[0]
cols = ["career_starts", "prev_finish", "prev_bad", "sled", "prev_bw", "at_time", "at_time__rp", "at_attempts", "ped_sire_a2_top3", "j_top3_sh", "days_since", "opp_diff", "h_top3_sh"]
pl = h[h.placed]
# 決め手の馬: 本番のみ的中レースで P4 が外した3着内馬 / P4のみ的中レースで本番が外した3着内馬
D1 = pl[(pl.grp == "本番のみ") & ~pl.in_p]
D2 = pl[(pl.grp == "P4のみ") & ~pl.in_b]
# その代わりにBOXに入れていた非3着内馬
X1 = h[(h.grp == "本番のみ") & h.in_p & ~h.placed]   # P4が決め手の代わりに選んだ馬
X2 = h[(h.grp == "P4のみ") & h.in_b & ~h.placed]   # 本番が決め手の代わりに選んだ馬
base = h  # 2歳のみ全出走
rows = []
for nm, x in [("本番のみ的中: P4が外した3着内馬", D1), ("　同レースでP4が代わりに入れた非3着内馬", X1),
              ("P4のみ的中: 本番が外した3着内馬", D2), ("　同レースで本番が代わりに入れた非3着内馬", X2),
              ("2歳のみ全出走", base), ("2歳のみ3着内馬全体", pl)]:
    r = {"区分": nm, "頭数": len(x)}
    for c in cols:
        r[c] = round(x[c].astype(float).mean(), 2)
    r["出走0回率"] = round((x.career_starts == 0).mean(), 3)
    r["出走≤2回率"] = round((x.career_starts <= 2).mean(), 3)
    r["前走6着以下率"] = round((x.prev_finish >= 6).mean(), 3)
    r["本番順位平均"] = round(x.bkrk.mean(), 2); r["P4順位平均"] = round(x.p4rk.mean(), 2)
    rows.append(r)
T = pd.DataFrame(rows)
print(T.T.to_string())
T.to_csv(OUT + "phase9_decisive_profile.csv", index=False)
print("D1 本番順位", D1.bkrk.value_counts().sort_index().to_dict())
print("D1 P4順位", D1.p4rk.value_counts().sort_index().to_dict())
print("D2 本番順位", D2.bkrk.value_counts().sort_index().to_dict())
print("D2 P4順位", D2.p4rk.value_counts().sort_index().to_dict())
print("D1 着順", D1.finish.value_counts().sort_index().to_dict(), "D2 着順", D2.finish.value_counts().sort_index().to_dict())
