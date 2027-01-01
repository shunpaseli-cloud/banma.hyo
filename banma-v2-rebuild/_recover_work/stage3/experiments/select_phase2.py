"""Phase 2: 層別選択・ブレンドの選別期間決定と全カット評価"""
import json
import itertools
import numpy as np
import pandas as pd
import eval_harness as E

OUT = E.OUT
CANDS = ["P2_base", "P2_feat", "P2_rank_feat", "P2_layer_base", "P2_layer_feat"]
ORDER = {c: i for i, c in enumerate(CANDS)}  # 完全同点時は base 寄りを優先

# 各分割: 選別予測の取得元, テスト予測の取得元リスト
SPLITS = {
    "Split1": dict(sel=("Split1_sel2025", "2025-01-01", "2025-12-31"), tests=["Split1_test2026"]),
    "Split2": dict(sel=("Split2_sel2026H1", "2026-01-01", "2026-06-30"), tests=["Split2_test2026H2"]),
    "Split3_Fold2024": dict(sel=("Split3_Fold2024_innerSel2023H2", "2023-07-01", "2023-12-31"), tests=["Split3_Fold2024"]),
    "Split3_Fold2025": dict(sel=("Split3_Fold2024", "2024-01-01", "2024-12-31"), tests=["Split3_Fold2025"]),
    "Split3_Fold2026": dict(sel=("Split3_Fold2025", "2025-01-01", "2025-12-31"), tests=["Split3_Fold2026"]),
}

preds = pd.read_csv(OUT / "phase2_horse_scores.csv.gz")
races = E.load_races()

# レース内パーセンタイル順位（高いほど良い）
preds["rp"] = preds.groupby(["split", "model", "rid"])["score"].rank(pct=True, ascending=True)
wide = preds.pivot_table(index=["split", "rid", "date", "layer", "umaban"], columns="model", values="rp").reset_index()


def judge_score(df, col):
    return E.judge(races, E.top3_from_scores(df, col))


def metrics(j, layer=None):
    if layer is not None:
        j = j[j.layer == layer]
    n = len(j)
    return dict(n=n, hits=int(j.hit.sum()), hr=j.hit.mean() * 100 if n else 0,
                rr=j.pay.sum() / (n * 600) * 100 if n else 0, zero=int(j.zero.sum()))


def best_by(cands_metrics):
    # 的中率最大 → 回収率最大 → 候補順
    return sorted(cands_metrics, key=lambda c: (-cands_metrics[c]["hr"], -cands_metrics[c]["rr"], ORDER[c]))[0]


judged_c = {}
for (sp, m), g in preds.groupby(["split", "model"]):
    judged_c[(sp, m)] = judge_score(g, "score")

choices = {}
for sname, cfg in SPLITS.items():
    sp, s, e = cfg["sel"]
    selj = {c: E.period_slice(judged_c[(sp, c)], s, e) for c in CANDS}
    glob = best_by({c: metrics(selj[c]) for c in CANDS})
    lay = {}
    for L in E.LAYERS:
        lay[L] = best_by({c: metrics(selj[c], L) for c in CANDS})
    choices[sname] = dict(sel_source=sp, global_choice=glob, layer_choice=lay,
                          sel_metrics={c: {L: metrics(selj[c], None if L == "合計" else L) for L in E.LAYERS + ["合計"]} for c in CANDS})

# ブレンド: 候補のレース内順位の重み付き平均。重み格子 0.25 刻み、合計1
grid = [w for w in itertools.product([0, 0.25, 0.5, 0.75, 1.0], repeat=len(CANDS)) if abs(sum(w) - 1) < 1e-9]
blend_choice = {}
blend_judged = {}
for sname, cfg in SPLITS.items():
    sp, s, e = cfg["sel"]
    d = wide[wide.split == sp]
    best = None
    for w in grid:
        col = sum(wi * d[c] for wi, c in zip(w, CANDS))
        j = E.period_slice(judge_score(d.assign(bs=col), "bs"), s, e)
        mt = metrics(j)
        key = (mt["hr"], mt["rr"], -sum(abs(wi - (1 if c == "P2_base" else 0)) for wi, c in zip(w, CANDS)))
        if best is None or key > best[0]:
            best = (key, w, mt)
    blend_choice[sname] = dict(weights=dict(zip(CANDS, best[1])), sel=best[2])

# テスト予測を組み立て
def build(split_label, sname, kind):
    d = wide[wide.split == split_label].copy()
    if kind == "layerchoice":
        lc = choices[sname]["layer_choice"]
        col = np.zeros(len(d))
        for L, c in lc.items():
            msk = (d.layer == L).values
            col[msk] = d.loc[msk, c].values
        d["sc"] = col
    elif kind == "globalchoice":
        d["sc"] = d[choices[sname]["global_choice"]]
    elif kind == "blend":
        w = blend_choice[sname]["weights"]
        d["sc"] = sum(w[c] * d[c] for c in CANDS)
    return d


out_rows = []
for sname, cfg in SPLITS.items():
    for tl in cfg["tests"]:
        for kind in ["layerchoice", "globalchoice", "blend"]:
            d = build(tl, sname, kind)
            t = d[["rid", "date", "layer", "umaban", "sc"]].rename(columns={"sc": "score"})
            t["split"] = tl
            t["model"] = {"layerchoice": "P2_layerchoice", "globalchoice": "P2_globalchoice", "blend": "P2_blend"}[kind]
            t["design_split"] = sname
            out_rows.append(t)
res = pd.concat(out_rows, ignore_index=True)
res.to_csv(OUT / "phase2_selected_scores.csv.gz", index=False, compression="gzip")
(OUT / "phase2_choices.json").write_text(json.dumps(dict(choices=choices, blend=blend_choice), ensure_ascii=False, indent=1, default=float))
for s, c in choices.items():
    print(s, "global", c["global_choice"], "layer", c["layer_choice"], "blend", blend_choice[s]["weights"], blend_choice[s]["sel"])
