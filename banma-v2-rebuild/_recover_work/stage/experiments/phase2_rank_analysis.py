"""Phase 2-1: 順位別取りこぼし分析
本番 H_prev_all3 と Phase1 最有望 M5a_CatBoost_top3 について、実際の3着以内馬（finish<=3、同着含む）が
各モデルの何位に評価されていたかを 1位〜10位まで順位ごとに、層別（≤3歳/≥4歳平場/重賞）＋合計で集計する。
順位はスコア降順・同点は馬番昇順。本番の mem 強制組入れは順位ではなく BOX 側の処理なので、順位はスコア順位で数える。
分析対象: Split3 の OOS（2024〜2026年, 各Foldのテスト予測を連結）と確認期間（2025年1月1日〜2026年11月7日）。
※ 結果（着順）は分析・評価にのみ使用し、特徴量には使わない。
"""
import numpy as np
import pandas as pd
import eval_harness as E

OUT = E.OUT
pd.set_option("display.width", 250)

bh = E.load_benchmark_horses()[["rid", "date", "layer", "umaban", "score", "finish", "mem"]]
p1 = pd.read_csv(OUT / "phase1_horse_scores.csv.gz")
m5 = p1[(p1.model == "M5a_CatBoost_top3") & (p1.split.str.startswith("Split3_"))][["rid", "umaban", "score", "split"]]
races = E.load_races()

def add_rank(df, col="score"):
    d = df.copy()
    d["_s"] = d[col].astype(float).fillna(-np.inf)
    d = d.sort_values(["rid", "_s", "umaban"], ascending=[True, False, True])
    d["mrank"] = d.groupby("rid").cumcount() + 1
    return d

bench = add_rank(bh)
m5 = m5.merge(bh[["rid", "umaban", "finish", "date", "layer"]], on=["rid", "umaban"], how="left")
m5 = add_rank(m5)

PERIODS = {
    "Split3 OOS連結(2024〜2026年)": ("2024-01-01", "2026-12-21"),
    "確認期間(2025年1月1日〜2026年11月7日)": ("2025-01-01", "2026-11-07"),
}
LAYERS = E.LAYERS

rows = []
for pname, (s, e) in PERIODS.items():
    for mname, d in [("H_prev_all3", bench), ("M5a_CatBoost_top3", m5)]:
        dd = d[(d.date >= s) & (d.date <= e)]
        placed = dd[dd.finish <= 3]
        for L in LAYERS + ["合計"]:
            g = placed if L == "合計" else placed[placed.layer == L]
            allg = dd if L == "合計" else dd[dd.layer == L]
            n_placed = len(g)
            for rk in range(1, 11):
                cnt = int((g.mrank == rk).sum())
                n_at_rank = int((allg.mrank == rk).sum())
                rows.append({"期間": pname, "モデル": mname, "層": L, "順位": rk,
                             "3着以内馬数": cnt, "3着以内馬に占める割合%": cnt / n_placed * 100 if n_placed else np.nan,
                             "その順位の出走数": n_at_rank,
                             "その順位の馬が3着以内だった率%": cnt / n_at_rank * 100 if n_at_rank else np.nan})
rank_tab = pd.DataFrame(rows)
rank_tab.to_csv(OUT / "phase2_rank_placed_distribution.csv", index=False)

# 取りこぼし（3着以内だがモデル4位以下）馬の特徴: 層別、前走情報など（発走前特徴の分布比較）
import features as F
feat = F.load_horse_table()
prof_cols = ["age", "career_starts", "prev_finish", "prev_bad", "prev_dnf", "days_since", "no_prev", "opp_diff",
             "jockey_change", "jockey_upgrade", "prev_bw_change", "sled_diff", "past_form", "j_top3_sh"]
prof_rows = []
for pname, (s, e) in PERIODS.items():
    for mname, d in [("H_prev_all3", bench), ("M5a_CatBoost_top3", m5)]:
        dd = d[(d.date >= s) & (d.date <= e)][["rid", "umaban", "mrank", "finish", "layer"]]
        dd = dd.merge(feat[["rid", "umaban"] + prof_cols], on=["rid", "umaban"], how="left")
        placed = dd[dd.finish <= 3]
        for L in LAYERS + ["合計"]:
            g = placed if L == "合計" else placed[placed.layer == L]
            for grp, gg in [("モデル1〜3位", g[g.mrank <= 3]), ("モデル4〜6位", g[(g.mrank >= 4) & (g.mrank <= 6)]), ("モデル7〜10位", g[g.mrank >= 7])]:
                rec = {"期間": pname, "モデル": mname, "層": L, "評価順位帯": grp, "頭数": len(gg)}
                for c in prof_cols:
                    rec[c] = gg[c].astype(float).mean()
                prof_rows.append(rec)
prof = pd.DataFrame(prof_rows)
prof.to_csv(OUT / "phase2_missed_placed_profile.csv", index=False)

# レース単位: 本番だけ的中 / M5aだけ的中 のレースの配当と層
rr = pd.read_csv(OUT / "phase1_race_results_all_models.csv.gz")
m5r = rr[(rr.model == "M5a_CatBoost_top3") & (rr.split.str.startswith("Split3_"))][["rid", "hit", "pay", "zero", "box"]]
b = pd.read_csv(OUT / "benchmark_H_prev_all3_race_results.csv")[["rid", "date", "layer", "hit", "pay", "zero", "box"]]
j = b.merge(m5r, on="rid", suffixes=("_H", "_M"))
race_rows = []
for pname, (s, e) in PERIODS.items():
    jj = j[(j.date >= s) & (j.date <= e)]
    for L in LAYERS + ["合計"]:
        g = jj if L == "合計" else jj[jj.layer == L]
        cats = {
            "両方的中": (g.hit_H == 1) & (g.hit_M == 1),
            "本番のみ的中": (g.hit_H == 1) & (g.hit_M == 0),
            "M5aのみ的中": (g.hit_H == 0) & (g.hit_M == 1),
            "両方外れ": (g.hit_H == 0) & (g.hit_M == 0),
        }
        for c, msk in cats.items():
            gg = g[msk]
            race_rows.append({"期間": pname, "層": L, "区分": c, "R数": len(gg),
                              "払戻合計": gg.pay_H.sum() if c in ("両方的中", "本番のみ的中") else gg.pay_M.sum(),
                              "的中時平均払戻": (gg.pay_H.mean() if c in ("両方的中", "本番のみ的中") else gg.pay_M.mean()) if len(gg) and c != "両方外れ" else np.nan,
                              "BOX一致率%": (gg.box_H == gg.box_M).mean() * 100 if len(gg) else np.nan})
race_cmp = pd.DataFrame(race_rows)
race_cmp.to_csv(OUT / "phase2_hit_overlap.csv", index=False)

# 出力
for pname in PERIODS:
    print("=====", pname)
    t = rank_tab[rank_tab["期間"] == pname]
    piv = t.pivot_table(index=["層", "順位"], columns="モデル", values="3着以内馬数").astype(int)
    piv2 = t.pivot_table(index=["層", "順位"], columns="モデル", values="その順位の馬が3着以内だった率%").round(1)
    piv.columns = [c + "_3着内数" for c in piv.columns]
    piv2.columns = [c + "_順位別3着内率%" for c in piv2.columns]
    print(pd.concat([piv, piv2], axis=1).to_string())
print(race_cmp.round(1).to_string())
print(prof[prof["期間"] == "Split3 OOS連結(2024〜2026年)"].round(3).to_string())
