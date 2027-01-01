#!/usr/bin/env python3
"""Phase 5: 作り直し特徴量・欠損補完の影響確認（2026年1月1日〜12月21日の既存期間）
- 基準: 許可ファイル由来の特徴量（features_phase2.load_phase2_table）で固定候補 NP_blend を採点
- 比較: (1) 作り直した特徴量すべて、(2) 一致しなかった列を学習期間平均で補完、(3) 前向き期間で構造的に欠ける列を欠損にした場合
- 指標: 上位3頭BOXの完全一致率、平均重なり頭数、的中数・的中率・参考回収率・0頭絡み
注意: 固定候補は 2023年1月2日〜2026年12月21日で学習しているので、2026年は学習期間内。絶対値ではなく差だけを見る。
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path("/home/workdir/banma-v2-rebuild")
sys.path.insert(0, str(ROOT / "experiments"))
import frozen_scoring as FS  # noqa: E402
import eval_harness as E  # noqa: E402
import features as F  # noqa: E402
import features_phase2 as F2  # noqa: E402

OUT = ROOT / "experiments" / "outputs"


def rel_recompute(d, c):
    g = d.groupby("rid")[c]
    x = d[c].astype(float)
    mu = g.transform("mean"); sd = g.transform("std")
    if c + "__z" in d: d[c + "__z"] = (x - mu) / sd.replace(0, np.nan)
    if c + "__rp" in d: d[c + "__rp"] = g.rank(pct=True, ascending=True)
    if c + "__dm" in d: d[c + "__dm"] = x - mu
    if c + "__gap" in d: d[c + "__gap"] = g.transform("max") - x
    return d


def main():
    full = F2.load_phase2_table()
    trmean = full[(full.date <= "2025-12-31")].mean(numeric_only=True)
    ref = full[(full.date >= "2026-01-01") & (full.date <= "2026-12-21")].copy()
    new = pd.read_pickle(OUT / "rebuild_2026.pkl")
    keys = set(zip(new.rid, new.umaban))
    ref = ref[[k in keys for k in zip(ref.rid, ref.umaban)]].sort_values(["rid", "umaban"]).reset_index(drop=True)
    new = new.set_index(["rid", "umaban"]).loc[list(zip(ref.rid, ref.umaban))].reset_index()
    races = E.load_races()

    def run(d, name):
        d = d.copy()
        d["score"] = FS.blend_score(d)
        _, bx = FS.boxes(d)
        j = E.judge(races, bx)
        return name, bx.set_index("rid").box, j

    scen = {}
    scen["A_許可ファイル特徴"] = ref
    nb = ref.copy()
    cols = [c for c in new.columns if c in nb.columns and c not in ("rid", "umaban", "date", "layer", "y_top3", "y_rel", "finish", "status")]
    for c in cols:
        nb[c] = new[c].values
    scen["B_作り直し特徴（全列）"] = nb
    pf = ref.copy(); pf["past_form"] = trmean["past_form"]; pf = rel_recompute(pf, "past_form")
    scen["C1_past_form を学習平均で補完"] = pf
    mo = ref.copy()
    for c in ["moist_prev_race_same_day", "moist_prevday_mean", "prev_moist_vs_prevrace", "prev_moist_vs_prevday"]:
        mo[c] = trmean[c]
    mo = rel_recompute(mo, "prev_moist_vs_prevrace")
    scen["C2_水分系4列を学習平均で補完"] = mo
    bw = ref.copy(); bw["prev_bw"] = trmean["prev_bw"]
    for c in ["prev_bw_rel", "prev_bw_change"]:
        bw[c] = trmean[c]
    for c in ["prev_bw", "prev_bw_rel", "prev_bw_change"]:
        bw = rel_recompute(bw, c)
    scen["C3_前走馬体重系を学習平均で補完（全馬）"] = bw
    st = ref.copy()
    for c in ["prev_moisture", "band_n_prev", "band_top3_prev", "moist_prev_race_same_day", "moist_prevday_mean",
              "prev_moist_vs_prevrace", "prev_moist_vs_prevday"]:
        st[c] = np.nan
    for c in ["prev_extreme_dry", "prev_extreme_heavy", "prev_extreme"]:
        st[c] = 0.0
    st = rel_recompute(st, "prev_moist_vs_prevrace")
    scen["D_前走・当日の水分を全部欠損（1月2日の最悪ケース相当）"] = st

    res = {}
    rows = []
    base_box = None
    base_j = None
    for name, d in scen.items():
        n, bx, j = run(d, name)
        if base_box is None:
            base_box, base_j = bx, j
        same = (bx == base_box.reindex(bx.index)).mean()
        ov = np.mean([len(set(a.split("-")) & set(b.split("-"))) for a, b in zip(bx, base_box.reindex(bx.index))])
        jj = j.merge(base_j[["rid", "hit"]].rename(columns={"hit": "hit0"}), on="rid")
        for L, g in [("合計", jj)] + [(L, jj[jj.layer == L]) for L in E.LAYERS]:
            rows.append({"シナリオ": name, "層": L, "対象R": len(g), "BOX完全一致率%": float((bx.reindex(g.rid).values == base_box.reindex(g.rid).values).mean() * 100),
                         "平均重なり頭数": float(np.mean([len(set(a.split("-")) & set(b.split("-"))) for a, b in zip(bx.reindex(g.rid), base_box.reindex(g.rid))])),
                         "的中数": int(g.hit.sum()), "的中率%": g.hit.mean() * 100, "参考回収率%": g.pay.sum() / (len(g) * 600) * 100,
                         "0頭絡み": int(g.zero.sum()), "的中差(対A)": int(g.hit.sum() - g.hit0.sum()),
                         "片方だけ的中R": int((g.hit != g.hit0).sum())})
        print(name, round(same * 100, 2), round(ov, 3), int(j.hit.sum()), flush=True)
    out = pd.DataFrame(rows)
    out.to_csv(OUT / "rebuild_impact_2026.csv", index=False, encoding="utf-8-sig", float_format="%.3f")
    print(out[out["層"] == "合計"].to_string())


if __name__ == "__main__":
    main()
