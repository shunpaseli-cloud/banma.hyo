import sys, json, warnings
warnings.filterwarnings("ignore")
import numpy as np, pandas as pd
sys.path.insert(0, "/home/workdir/banma-v2-rebuild/experiments")
import features_phase3 as F3
import rebuild_features as RF
P6 = "/home/workdir/banma-v2-rebuild/experiments/phase6/"
ref = F3.load_phase3_table()
ref = ref[ref.horse_key.notna()]
base, extra = RF.model_input_columns()
import json as J
meta = J.loads(open("/home/workdir/banma-v2-rebuild/experiments/frozen_candidate/model_meta.json").read())
p3 = [c for c in F3.P3_FEATURES]
cols = [c for c in dict.fromkeys(base + extra + p3) if c not in ("rid", "umaban")]

def cmp(a_df, b_df, cols, label):
    m = a_df[["rid", "umaban"] + cols + ["jockey", "prev_layer"]].merge(b_df[["rid", "umaban"] + cols + ["jockey", "prev_layer"]], on=["rid", "umaban"], suffixes=("_a", "_b"), validate="1:1")
    rows = []
    for c in cols + ["jockey", "prev_layer"]:
        a = m[c + "_a"]; b = m[c + "_b"]
        if c in ("jockey", "prev_layer"):
            eq = a.astype(str) == b.astype(str)
            rows.append(dict(column=c, n=len(m), exact=float(eq.mean()), corr=np.nan, na_a=int(a.isna().sum()), na_b=int(b.isna().sum())))
            continue
        a = pd.to_numeric(a, errors="coerce").astype(float); b = pd.to_numeric(b, errors="coerce").astype(float)
        both_na = a.isna() & b.isna()
        eq = both_na | np.isclose(a.fillna(-1e9), b.fillna(-1e9), atol=1e-6, rtol=0)
        ok = a.notna() & b.notna()
        corr = float(np.corrcoef(a[ok], b[ok])[0, 1]) if ok.sum() > 2 and a[ok].std() > 0 and b[ok].std() > 0 else np.nan
        rows.append(dict(column=c, n=len(m), exact=float(eq.mean()), corr=corr, na_a=int(a.isna().sum()), na_b=int(b.isna().sum())))
    out = pd.DataFrame(rows)
    print(label, "rows", len(m), "cols", len(out), "exact>=0.999", int((out.exact >= 0.999).sum()), "exact>=0.99", int((out.exact >= 0.99).sum()),
          "corr>=0.99 or exact>=0.999", int(((out['corr'] >= 0.99) | (out.exact >= 0.999)).sum()))
    return out

B = pd.read_pickle(P6 + "feat_base_noext.pkl")
E = pd.read_pickle(P6 + "feat_ext_hist.pkl")
miss = [c for c in cols if c not in B.columns]
print("missing cols", miss)
cols = [c for c in cols if c in B.columns]
res = {}
for period, (s, e) in {"2023-2026": ("2023-01-01", "2026-12-21"), "2026": ("2026-01-01", "2026-12-21")}.items():
    rr = ref[(ref.date >= s) & (ref.date <= e)]
    o = cmp(rr, B[(B.date >= s) & (B.date <= e)], cols, f"再現 既存表 vs 作り直し(延長なし) {period}")
    o.to_csv(P6 + f"match_rebuild_vs_ref_{period}.csv", index=False, encoding="utf-8-sig", float_format="%.6f")
    print(o[o.exact < 0.999].sort_values("exact").head(25).to_string())
    o2 = cmp(B[(B.date >= s) & (B.date <= e)], E[(E.date >= s) & (E.date <= e)], cols, f"延長の影響 作り直し(延長なし) vs 延長 {period}")
    o2.to_csv(P6 + f"change_by_extension_{period}.csv", index=False, encoding="utf-8-sig", float_format="%.6f")
    print(o2.sort_values("exact").head(40).to_string())
# 欠損
rows = []
for y in [2019, 2020, 2021, 2022, 2023, 2024, 2025, 2026]:
    for nm, D in (("延長なし", B), ("延長あり", E)):
        g = D[D.date.str[:4] == str(y)]
        if len(g) == 0:
            continue
        rows.append(dict(year=y, ver=nm, rows=len(g), no_prev=int((g.has_prev != 1).sum()), prev_bw_na=int(g.prev_bw.isna().sum()),
                         prev_finish_na=int(g.prev_finish.isna().sum()) , career_starts_mean=float(g.career_starts.mean()),
                         h_n_mean=float(g.h_n.mean()), past_form_na=int(g.past_form.isna().sum()), days_since_na=int(g.days_since.isna().sum()),
                         prev_moisture_na=int(g.prev_moisture.isna().sum()), bw_before_prev_na=int(g.bw_before_prev.isna().sum())))
M = pd.DataFrame(rows)
print(M.to_string())
M.to_csv(P6 + "missing_by_year.csv", index=False, encoding="utf-8-sig")
