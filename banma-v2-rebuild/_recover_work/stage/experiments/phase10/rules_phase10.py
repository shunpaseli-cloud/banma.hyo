"""Phase 10: 事前登録した3案のパラメータ選択（選別期間のみ）とスコア作成
出力（新規）: experiments/phase10/phase10_scores.csv.gz, phase10_choices.json
"""
import sys, json, warnings
warnings.filterwarnings("ignore")
sys.path.insert(0, "/home/workdir/banma-v2-rebuild/experiments")
import numpy as np, pandas as pd
import eval_harness as E
P10 = "/home/workdir/banma-v2-rebuild/experiments/phase10/"
races = E.load_races()
T = pd.read_pickle(P10 + "base_table.pkl")
thr = json.load(open(P10 + "q1_thresholds.json"))

# H9-3 の NJ
import glob
fs = sorted(glob.glob(P10 + "noj_scores_job*_noj.csv.gz"))
assert len(fs) == 8, fs
nj = pd.concat([pd.read_csv(f) for f in fs], ignore_index=True)
nj["rp"] = nj.groupby(["split", "model", "rid"]).score.rank(pct=True)
nw = nj.pivot_table(index=["split", "rid", "umaban"], columns="model", values="rp").reset_index()
nw["NJ"] = (nw["NP_P2_base_bag"] + nw["NP_P2_rank_feat_bag"]) / 2
T = T.merge(nw[["split", "rid", "umaban", "NJ"]], on=["split", "rid", "umaban"], how="left")
assert T.NJ.notna().all()

g = T.groupby(["rule_split", "split", "rid"])
T["p4_rp"] = g.score.rank(pct=True)
T["nj_rp"] = g.NJ.rank(pct=True)
T["at_rp"] = g.at_time.rank(pct=True, ascending=False)   # 速いほど大きい
T["bw_rp"] = g.prev_bw.rank(pct=True)                    # 重いほど大きい
T["mean_starts"] = g.career_starts.transform("mean")
T["is_age2"] = (T.layer == "≤3歳") & T.age2race
T["thr"] = T.rule_split.map(lambda k: thr[k]["threshold"])
T["q1"] = T.is_age2 & (T.mean_starts <= T.thr)

def cand_score(d, hyp, p):
    base = d.p4_rp.values
    if p == 0:
        return base
    if hyp == "H9-1":
        adj = d.at_rp.fillna(0.5).values - 0.5
        new = base + p * adj
    elif hyp == "H9-2":
        adj = d.bw_rp.fillna(0.5).values - 0.5
        new = base + p * adj
    else:
        new = p * d.nj_rp.values + (1 - p) * base
    return np.where(d.q1.values, new, base)

GRID = {"H9-1": [0.1, 0.2, 0.3], "H9-2": [0.1, 0.2, 0.3], "H9-3": [0.3, 0.5, 1.0]}
SEL = {"Split1": ("Split1_sel2025", ["Split1_test2026"]),
       "Split2": ("Split2_sel2026H1", ["Split2_test2026H2"]),
       "Split3_Fold2024": ("Split3_Fold2024_innerSel2023H2", ["Split3_Fold2024"]),
       "Split3_Fold2025": ("Split3_Fold2024", ["Split3_Fold2025"]),
       "Split3_Fold2026": ("Split3_Fold2025", ["Split3_Fold2026"])}

def judge_scores(d, s):
    x = d[["rid", "umaban"]].copy(); x["score"] = s
    return E.judge(races, E.top3_from_scores(x, "score"))

def met(j):
    return int(j.hit.sum()), float(j.pay.sum() / (len(j) * 600) * 100), len(j)

log, outs = {}, []
for rs, (sel, tests) in SEL.items():
    d = T[(T.rule_split == rs) & (T.split == sel)]
    q = d[d.q1]
    ref = met(judge_scores(q, q.p4_rp.values))
    log[rs] = {"sel_split": sel, "threshold": thr[rs]["threshold"], "sel_q1_P4": [ref[0], round(ref[1], 3), ref[2]]}
    chosen = {}
    for hyp, grid in GRID.items():
        rec = {}
        elig = []
        for p in grid:
            m = met(judge_scores(q, cand_score(q, hyp, p)))
            ok = m[1] > ref[1] and m[0] >= ref[0]
            rec[str(p)] = {"sel": [m[0], round(m[1], 3), m[2]], "eligible": bool(ok)}
            if ok:
                elig.append((m[1], -p, p))
        pick = max(elig)[2] if elig else 0
        rec["chosen"] = pick
        log[rs][hyp] = rec
        chosen[hyp] = pick
    print(rs, json.dumps(log[rs], ensure_ascii=False))
    for tl in [sel] + tests:
        d = T[(T.rule_split == rs) & (T.split == tl)].copy()
        o = d[["rule_split", "split", "rid", "date", "layer", "umaban", "is_age2", "q1", "mean_starts"]].copy()
        o["score"] = d.score.values; o["model"] = "P4_layer_rule"; outs.append(o)
        for hyp in GRID:
            o = d[["rule_split", "split", "rid", "date", "layer", "umaban", "is_age2", "q1", "mean_starts"]].copy()
            o["score"] = cand_score(d, hyp, chosen[hyp]); o["model"] = hyp; outs.append(o)
            for p in GRID[hyp]:
                o = d[["rule_split", "split", "rid", "date", "layer", "umaban", "is_age2", "q1", "mean_starts"]].copy()
                o["score"] = cand_score(d, hyp, p); o["model"] = f"{hyp}_fixed{p}"; outs.append(o)
S = pd.concat(outs, ignore_index=True)
S.to_csv(P10 + "phase10_scores.csv.gz", index=False, compression="gzip")
json.dump(log, open(P10 + "phase10_choices.json", "w"), ensure_ascii=False, indent=1)
print("done")
