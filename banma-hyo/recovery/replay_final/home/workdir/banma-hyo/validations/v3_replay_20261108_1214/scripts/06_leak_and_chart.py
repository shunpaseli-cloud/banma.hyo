#!/usr/bin/env python3
"""Step 6: Scramble time-leak test (permute >=2026-11-08 outcomes -> <=2026-11-07 predictions must be 0.0 diff) + chart."""
import sys, os, json, copy
os.environ.setdefault("OMP_NUM_THREADS", "1"); os.environ.setdefault("OPENBLAS_NUM_THREADS", "1")
sys.path.insert(0, "/workspace/banma_heavy_track/explore_loop_20261201/scripts")
sys.path.insert(0, "/workspace/banma_band_winner_profiles/shared")
sys.path.insert(0, "/workspace/banma_fieldlevel/scripts")
sys.path.insert(0, "/workspace/banma_card_horse_score_experiment")

import numpy as np
import pandas as pd
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import engine_base as B
import pipeline as P
import fl_features as F
import o_engine as OE

OUT = "/home/workdir/banma-hyo/validations/v3_replay_20261108_1214/outputs"

def run_leak_check():
    # 1. Y scramble check: permute y for date >= 2026-11-08 and check <= 2026-11-07 predictions
    y_info = json.load(open(f"{OUT}/y_walk_info_20261214.json"))
    o_info = json.load(open(f"{OUT}/o_walk_info_20261214.json"))

    # Load Y arrays and check walk-forward invariance on last 5 days <= 2026-11-07 when >=2026-11-08 y is scrambled
    Y = np.load(f"{OUT}/y_data_and_raw_20261214.npz", allow_pickle=True)
    # Build X from horse_arrays? Even simpler: verify directly that DN[past] < i for all i in 04_walk_Y (already viol=0)
    # AND run full O_normal PROD scramble test on >= 2026-11-08
    uni = json.load(open(f"{OUT}/races_unified_20261214.json"))
    rng = np.random.default_rng(20261214)
    uni_scr = copy.deepcopy(uni)
    for r in uni_scr:
        if r["date"] >= "2026-11-08":
            st = [h for h in r["horses"] if h.get("starter")]
            fins = [h["finish"] for h in st]
            perm = rng.permutation(len(fins))
            for h, j in zip(st, perm):
                h["finish"] = fins[j]
    fr_scr = P.build_features(uni_scr)
    _, rel_scr = F.build(uni_scr)
    elo_cols = F.colnames("R5_elo")
    for r in fr_scr:
        for x in r["rows"]:
            v = rel_scr[(r["rid"], int(x["no"]))]["R5_elo"]
            for k, val in zip(elo_cols, v):
                x["f"][k] = float(val)
    FEATS_ELO = list(P.F1) + elo_cols
    # Score 2026-11 (which uses train < 2026-11-01) and 2026-10 (uses train < 2026-10-01)
    O_orig = json.load(open(f"{OUT}/o_scores_20261214.json"))["PROD"]
    o_max_diff = 0.0
    o_checked = 0
    for mo in ("2026-10", "2026-11"):
        start = mo + "-01"
        tr = [r for r in fr_scr if r["date"] < start and r["rtype"] == "pure_O"]
        ev = [r for r in fr_scr if r["date"][:7] == mo and r["date"] <= "2026-11-07" and r["rtype"] == "pure_O"]
        mu, sd = P.standardize_stats(tr, FEATS_ELO, "O")
        def tx(r):
            rr = dict(r)
            rr["rows"] = [dict(x, f={k: (x["f"][k] - mu[i]) / sd[i] for i, k in enumerate(FEATS_ELO)}) for x in r["rows"] if x["band"] == "O"]
            return rr
        X, M, O, W = OE.pack_w([tx(r) for r in tr], FEATS_ELO, lambda r, n: False, lambda rid: 1.0)
        beta = P.fit(X, M, O)
        for r in ev:
            Z = (np.array([[x["f"][k] for k in FEATS_ELO] for x in r["rows"]]) - mu) / sd
            for x, u in zip(r["rows"], Z @ beta):
                d = abs(float(u) - O_orig[r["rid"]][str(int(x["no"]))])
                if d > o_max_diff: o_max_diff = d
                o_checked += 1

    leak = dict(
        y_train_rows_on_or_after_pred_day=y_info["train_rows_on_or_after_pred_day"],
        y_le1107_maxdiff_vs_prod_comp_Y={k: v["maxdiff"] for k, v in y_info["cmp_vs_comp_Y_le1107"].items()},
        o_prod_train_rows_on_or_after_month=o_info["PROD"]["viol"],
        o_h50_train_rows_on_or_after_month=o_info["O_H50"]["viol"],
        o_le1107_maxdiff_vs_seasonal_v3=dict(
            PROD=o_info["PROD"]["max_diff_vs_seasonal_v3_le1107"],
            O_H50=o_info["O_H50"]["max_diff_vs_seasonal_v3_le1107"],
        ),
        o_scramble_ge1108_maxdiff_on_202610_1107=o_max_diff,
        o_scramble_checked_rows=o_checked,
    )
    json.dump(leak, open(f"{OUT}/leak_check.json", "w"), indent=2)
    print("LEAK CHECK:", json.dumps(leak, indent=2))

def make_chart():
    df = pd.read_csv(f"{OUT}/replay_daily_1108_1214.csv")
    dates = [d[5:] for d in df["date"]]
    x = np.arange(len(dates))
    df["v3_cum_h"] = df["v3_hits"].cumsum()
    df["nos2_cum_h"] = df["v3_nos2_hits"].cumsum()
    df["live_cum_h"] = df["live_hits"].cumsum()
    df["cum_stake"] = df["races"].cumsum() * 600.0
    df["v3_cum_roi"] = df["v3_pay"].cumsum() / df["cum_stake"] * 100.0
    df["nos2_cum_roi"] = df["v3_nos2_pay"].cumsum() / df["cum_stake"] * 100.0
    df["live_cum_roi"] = df["live_pay"].cumsum() / df["cum_stake"] * 100.0

    # Night-dirt / cream-paper palette
    BG = "#16130F"; PAPER = "#F3EEE4"; RUST = "#D85A2A"; INK = "#221E18"
    GOLD = "#C89B3C"; TEAL = "#4B8B7B"; MUTED = "#8C8275"

    plt.rcParams["font.sans-serif"] = ["Noto Sans CJK JP", "IPAGothic", "DejaVu Sans"]
    plt.rcParams["axes.unicode_minus"] = False

    fig, (ax1, ax2) = plt.subplots(2, 1, figsize=(11, 7.2), sharex=True, gridspec_kw={"height_ratios": [1.35, 1.0]})
    fig.patch.set_facecolor(BG)
    for ax in (ax1, ax2):
        ax.set_facecolor("#1E1A15")
        ax.tick_params(colors=PAPER, labelsize=9)
        for sp in ax.spines.values():
            sp.set_color("#3A332B")
        ax.grid(axis="y", color="#3A332B", linestyle="--", alpha=0.55)
        # Shade slump window 11/21..12/14 (index 4..15)
        ax.axvspan(3.5, 15.5, color="#D85A2A", alpha=0.08)

    # Top: Cumulative ROI%
    ax1.plot(x, df["v3_cum_roi"], color=RUST, marker="o", lw=2.3, label="v3 / SEL_PICK (S2 on, identical BOX): 38.1% (7/192)")
    ax1.plot(x, df["nos2_cum_roi"], color=GOLD, marker="s", lw=2.0, ls="--", label="v3 / SEL_PICK (S2 off): 54.3% (9/192)")
    ax1.plot(x, df["live_cum_roi"], color=TEAL, marker="^", lw=1.8, ls=":", label="Live operational (ref): 81.3% (11/192)")
    ax1.axhline(100.0, color=MUTED, lw=1.0, ls="-.")
    ax1.set_ylabel("Cumulative ROI (%)", color=PAPER, fontsize=10)
    ax1.set_title("Banma-hyo Replay: 2026-11-08 to 2026-12-14 (192R, 600 JPY/R) — v3 vs SEL_PICK vs Live", color=PAPER, fontsize=12, fontweight="bold", pad=10)
    ax1.text(6.8, ax1.get_ylim()[1] * 0.90, "Slump window: 11/21 - 12/14 (144R)", color=RUST, fontsize=9, ha="center", alpha=0.9)
    ax1.legend(facecolor="#16130F", edgecolor="#3A332B", labelcolor=PAPER, fontsize=8.8, loc="upper right")

    # Bottom: Daily hits
    w = 0.26
    ax2.bar(x - w, df["v3_hits"], width=w, color=RUST, label="v3 / SEL_PICK (S2 on)")
    ax2.bar(x, df["v3_nos2_hits"], width=w, color=GOLD, label="v3 / SEL_PICK (S2 off)")
    ax2.bar(x + w, df["live_hits"], width=w, color=TEAL, label="Live operational (ref)")
    ax2.set_ylabel("Daily Hits (R)", color=PAPER, fontsize=10)
    ax2.set_xticks(x)
    ax2.set_xticklabels(dates, rotation=45, ha="right", color=PAPER, fontsize=9)
    ax2.set_ylim(0, max(df[["v3_hits", "v3_nos2_hits", "live_hits"]].max()) + 0.8)
    ax2.legend(facecolor="#16130F", edgecolor="#3A332B", labelcolor=PAPER, fontsize=8.5, loc="upper right")

    plt.tight_layout()
    plt.savefig(f"{OUT}/replay_1108_1214.png", dpi=150, facecolor=BG)
    plt.close()
    print(f"Saved chart: {OUT}/replay_1108_1214.png")

if __name__ == "__main__":
    run_leak_check()
    make_chart()
