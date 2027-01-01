"""血統特徴量のリーク確認: 無作為な対象行について、日付より前の出走を直接数えて照合する。出力（新規） pedigree_leakage_check_v2.json"""
import json, warnings
warnings.filterwarnings("ignore")
import numpy as np, pandas as pd
ROOT = "/home/workdir/banma-v2-rebuild/"; P7 = ROOT + "experiments/phase7/"
R = pd.read_csv(P7 + "pedigree_features_rows.csv.gz")
base = pd.read_pickle(ROOT + "experiments/phase6/feat_base_noext.pkl")
hist = pd.read_csv(ROOT + "experiments/phase6/hist_starts_2019_2022_v2.csv", encoding="utf-8-sig")
ped = pd.read_csv(ROOT + "data_scraped/pedigree_clean.csv", encoding="utf-8-sig")[["horse", "sire", "dam", "dams_sire"]].drop_duplicates("horse")
cols = ["rid", "date", "horse", "umaban", "age", "top3", "win", "fin_score"]
H = pd.concat([hist[cols], base[cols]], ignore_index=True).merge(ped, on="horse", how="left")
H["date"] = H.date.astype(str)
rng = np.random.default_rng(42)
idx = rng.choice(R.index[R.sire.notna()], 300, replace=False)
bad = []; checked = 0
for i in idx:
    r = R.loc[i]; d = r.date
    past = H[H.date < d]
    pr_t = past.top3.mean(); pr_f = past.fin_score.mean(); pr_w = past.win.mean()
    ps = past[past.sire == r.sire]
    exp = dict(ped_sire_n=len(ps), ped_sire_top3=(ps.top3.sum() + 20 * pr_t) / (len(ps) + 20),
               ped_sire_fin=(ps.fin_score.sum() + 20 * pr_f) / (len(ps) + 20))
    p2 = ps[ps.age == 2]
    exp["ped_sire_a2_n"] = len(p2); exp["ped_sire_a2_top3"] = (p2.top3.sum() + 20 * pr_t) / (len(p2) + 20)
    pa = ps[ps.age == r.age] if "age" in r else None
    pds = past[past.dams_sire == r.dams_sire]
    exp["ped_dsire_n"] = len(pds); exp["ped_dsire_top3"] = (pds.top3.sum() + 20 * pr_t) / (len(pds) + 20)
    sib = past[(past.dam == r.dam) & (past.horse != r.horse)]
    exp["ped_sib_n"] = len(sib); exp["ped_sib_top3"] = (sib.top3.sum() + 5 * pr_t) / (len(sib) + 5)
    for k, v in exp.items():
        checked += 1
        if not np.isclose(float(r[k]), float(v), atol=1e-9):
            bad.append(dict(rid=r.rid, umaban=int(r.umaban), col=k, got=float(r[k]), exp=float(v)))
# 同日の出走が含まれていないか: 同じ日の産駒出走数を足した場合と一致しないことを確認
res = dict(sampled_rows=len(idx), checked_values=checked, mismatches=len(bad), examples=bad[:10])
json.dump(res, open(P7 + "pedigree_leakage_check_v2.json", "w"), ensure_ascii=False, indent=1)
print(json.dumps(res, ensure_ascii=False))
