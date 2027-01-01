import warnings; warnings.filterwarnings("ignore")
import pandas as pd, numpy as np
from sklearn.linear_model import Ridge, LogisticRegression
from sklearn.preprocessing import StandardScaler
from sklearn.impute import SimpleImputer
from sklearn.pipeline import make_pipeline
from sklearn.model_selection import GroupKFold
from sklearn.metrics import r2_score, roc_auc_score
OUT = "/home/workdir/banma-v2-rebuild/experiments/phase9/"
R = pd.read_pickle(OUT + "phase9_race_table.pkl")
H = pd.read_pickle(OUT + "phase9_oos_horses.pkl")
a2 = R[(R.layer == "≤3歳") & R.age2race]
h = H[H.rid.isin(a2.rid)].copy()
h["n"] = h.groupby("rid").umaban.transform("size")
# 順位百分位（1=最上位）
h["b_pct"] = 1 - (h.bkrk - 1) / (h.n - 1)
h["p_pct"] = 1 - (h.p4rk - 1) / (h.n - 1)
h["dpref"] = h.b_pct - h.p_pct   # 正: 本番がP4より高く評価
h["placed"] = h.finish.between(1, 3).astype(int)
h["debut"] = (h.career_starts == 0).astype(int)
h["starts_le2"] = (h.career_starts <= 2).astype(int)
h["prev_fin_bad"] = (h.prev_finish >= 6).astype(float)
h["sled_rel"] = h.sled - h.groupby("rid").sled.transform("mean")
h["bw_rel"] = h.prev_bw - h.groupby("rid").prev_bw.transform("mean")
h["log_starts"] = np.log1p(h.career_starts)
F = {"log_starts": "出走数(log)", "debut": "初出走", "starts_le2": "出走2回以下", "prev_finish": "前走着順", "prev_fin_bad": "前走6着以下",
     "prev_dnf": "前走中止等", "sled": "ばんえい重量", "sled_rel": "重量のレース内差", "sled_diff": "前走からの重量増減", "prev_bw": "前走馬体重",
     "bw_rel": "馬体重のレース内差", "prev_bw_change": "前走馬体重増減", "at_time__rp": "能力検査タイム(レース内順位)", "at_attempts": "検査受検回数",
     "at_days_pass_to_debut": "合格から初出走日数", "ped_sire_a2_top3": "父の2歳時複勝率", "ped_dsire_a2_top3": "母父の2歳時複勝率", "ped_sib_top3": "兄弟の複勝率",
     "j_top3_sh": "騎手複勝率", "jockey_change": "騎手替わり", "days_since": "間隔日数", "opp_diff": "相手関係差", "h_top3_sh": "自身複勝率",
     "career_fs_mean": "通算成績スコア", "last5_fs_mean": "近5走成績スコア", "umaban": "馬番", "sex_male": "牡", "month": "月"}
F = {k: v for k, v in F.items() if k in h.columns}
X = h[list(F)].astype(float)
print("欠損率:", {F[c]: round(X[c].isna().mean(), 3) for c in F if X[c].isna().any()})
# 単変量: 本番が上位に置いた馬（本番のみBOX）とP4が上位に置いた馬（P4のみBOX）
A = h[(h.bkrk <= 3) & (h.p4rk > 3)]; B = h[(h.p4rk <= 3) & (h.bkrk > 3)]
rows = []
for c, nm in F.items():
    sd = X[c].std()
    rows.append({"特徴": nm, "本番のみBOX平均": A[c].astype(float).mean(), "P4のみBOX平均": B[c].astype(float).mean(),
                 "標準化差": (A[c].astype(float).mean() - B[c].astype(float).mean()) / sd,
                 "本番のみBOXの3着内率": np.nan, "corr_dpref": np.corrcoef(X[c].fillna(X[c].median()), h.dpref)[0, 1]})
U = pd.DataFrame(rows)
print("本番のみBOX", len(A), "3着内率", round(A.placed.mean(), 3), "| P4のみBOX", len(B), "3着内率", round(B.placed.mean(), 3))
print(U.sort_values("標準化差", key=abs, ascending=False).round(3).to_string(index=False))
U.round(4).to_csv(OUT + "phase9_boxdiff_univariate.csv", index=False)
# 多変量: Ridge で dpref を説明、レース単位GroupKFoldで汎化R2
pipe = make_pipeline(SimpleImputer(strategy="median"), StandardScaler(), Ridge(alpha=10.0))
gkf = GroupKFold(5); pred = np.zeros(len(h))
for tr, te in gkf.split(X, h.dpref, groups=h.rid):
    pipe.fit(X.iloc[tr], h.dpref.iloc[tr]); pred[te] = pipe.predict(X.iloc[te])
print("Ridge CV R2", round(r2_score(h.dpref, pred), 4))
pipe.fit(X, h.dpref)
co = pd.Series(pipe[-1].coef_, index=[F[c] for c in F]).sort_values(key=abs, ascending=False)
print(co.round(4).to_string())
# 分類: 本番のみBOX=1 vs P4のみBOX=0
sub = pd.concat([A.assign(y=1), B.assign(y=0)])
Xs = sub[list(F)].astype(float)
clf = make_pipeline(SimpleImputer(strategy="median"), StandardScaler(), LogisticRegression(C=0.5, max_iter=2000))
pr = np.zeros(len(sub))
for tr, te in GroupKFold(5).split(Xs, sub.y, groups=sub.rid):
    clf.fit(Xs.iloc[tr], sub.y.iloc[tr]); pr[te] = clf.predict_proba(Xs.iloc[te])[:, 1]
print("Logit CV AUC", round(roc_auc_score(sub.y, pr), 4))
clf.fit(Xs, sub.y)
lc = pd.Series(clf[-1].coef_[0], index=[F[c] for c in F]).sort_values(key=abs, ascending=False)
print(lc.round(4).to_string())
pd.DataFrame({"特徴": co.index, "Ridge係数(dpref)": co.values}).merge(pd.DataFrame({"特徴": lc.index, "Logit係数(本番のみBOX)": lc.values}), on="特徴").round(4).to_csv(OUT + "phase9_rankdiff_regression.csv", index=False)
# 順位差が大きい馬
h["absd"] = (h.bkrk - h.p4rk).abs()
big = h[h.absd >= 4]
print("順位差4以上", len(big), "うち本番が上", (big.dpref > 0).sum(), "P4が上", (big.dpref < 0).sum())
for nm, x in [("差4以上・本番が上", big[big.dpref > 0]), ("差4以上・P4が上", big[big.dpref < 0])]:
    print(nm, len(x), "3着内率", round(x.placed.mean(), 3), {F[c]: round(x[c].astype(float).mean(), 2) for c in ["career_starts", "prev_finish", "sled", "prev_bw", "at_time__rp", "ped_sire_a2_top3", "j_top3_sh", "h_top3_sh"]})
