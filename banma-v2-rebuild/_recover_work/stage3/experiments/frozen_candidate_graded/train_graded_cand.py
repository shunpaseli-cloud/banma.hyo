"""重賞用候補 P4_basebag+P3rank の最終学習と、Phase 4 分割スコアの再現確認。

P4_basebag+P3rank = NP_P2_base_bag と NP_P3_rank_bag の、それぞれレース内順位百分位の等重み平均（phase4_rules.py）。
- NP_P2_base_bag: top3 分類、追加特徴なし、p_* 19列除去
- NP_P3_rank_bag: YetiRank、追加特徴 P2NEW + P3NEW、p_* 19列除去
設定は train_phase4_nop.py / freeze_phase4.py と同じ（CatBoost 2スレッド、シード 42/7/123/2024/99、CFG 同一）。

使い方: train_graded_cand.py repro   … 分割を学習し直して phase4 スコアと比較
        train_graded_cand.py final   … 2023年1月2日〜2026年12月21日で最終学習して保存
既存ファイルは上書きしない。
"""
import json
import pickle
import sys
import time
from pathlib import Path

import numpy as np
import pandas as pd

EXP = Path("/home/workdir/banma-v2-rebuild/experiments")
sys.path.insert(0, str(EXP))
import train_phase2 as T  # noqa: E402
import features_phase3 as F3  # noqa: E402

OUTD = EXP / "frozen_candidate_graded"
SEEDS = [42, 7, 123, 2024, 99]
DROP = ["p_n", "pair_n", "p_top3_sh", "p_win_sh", "p_fin_sh", "p_dtop3_h", "p_dtop3_j"] + \
       [c + s for c in ["p_top3_sh", "p_win_sh", "pair_n"] for s in ("__z", "__rp", "__dm", "__gap")]
P2NEW = list(T.NEW)
P3NEW = list(F3.P3_FEATURES)
SPECS = [("NP_P2_base_bag", "top3", []), ("NP_P3_rank_bag", "rank", P2NEW + P3NEW)]
t0 = time.time()


def log(*a):
    print(f"[{time.time()-t0:7.1f}s]", *a, flush=True)


class PPNoP(T.PP):
    def transform(self, d):
        X = super().transform(d)
        return X.drop(columns=[c for c in DROP if c in X.columns])


def fit_seed(kind, train, extra, seed):
    tr = train.sort_values(["rid", "umaban"]).reset_index(drop=True)
    pp = PPNoP(extra).fit_transform_setup(tr)
    Xtr = pp.transform(tr).fillna(-999.0)
    bad = [c for c in Xtr.columns if c.startswith("p_") or c.startswith("pair")]
    assert not bad, bad
    if kind == "top3":
        m = T.CatBoostClassifier(random_seed=seed, verbose=0, thread_count=2, allow_writing_files=False, **T.CFG)
        m.fit(Xtr, tr.y_top3)
    else:
        m = T.CatBoostRanker(loss_function="YetiRank", random_seed=seed, verbose=0, thread_count=2, allow_writing_files=False, **T.CFG)
        m.fit(Xtr, tr.y_rel, group_id=pd.factorize(tr.rid)[0])
    return pp, list(Xtr.columns), m


def predict(kind, pp, cols, m, pred):
    Xp = pp.transform(pred).fillna(-999.0)
    assert list(Xp.columns) == cols
    return m.predict_proba(Xp)[:, 1] if kind == "top3" else m.predict(Xp)


def rp(pred, s):
    return pd.Series(s).groupby(pred.rid.values).rank(pct=True).values


def bag_score(kind, train, pred, extra):
    acc = []
    for sd in SEEDS:
        pp, cols, m = fit_seed(kind, train, extra, sd)
        acc.append(rp(pred, predict(kind, pp, cols, m, pred)))
        log("  seed", sd, "done")
    return np.mean(acc, axis=0)


def top3(df, col):
    d = df.sort_values(["rid", col, "umaban"], ascending=[True, False, True]).copy()
    d["rk"] = d.groupby("rid").cumcount() + 1
    return d[d.rk <= 3]


def repro():
    DF = F3.load_phase3_table()
    ref = pd.read_csv(EXP / "frozen_candidate" / "phase4_scores.csv.gz")
    splits = ["Split2_test2026H2", "Split1_test2026"]
    jobs = {n: (tr, pr) for n, tr, pr in T.JOBS}
    rows, res = [], {}
    for sp in splits:
        (a, b), (c, d) = jobs[sp]
        train = DF[(DF.date >= a) & (DF.date <= b)]
        pred = DF[(DF.date >= c) & (DF.date <= d)].sort_values(["rid", "umaban"]).reset_index(drop=True)
        base = pred[["rid", "date", "layer", "umaban"]].copy()
        base["split"] = sp
        sc = {}
        for name, kind, extra in SPECS:
            log(sp, name, "train rows", len(train), "pred rows", len(pred))
            sc[name] = bag_score(kind, train, pred, extra)
            t = base.copy(); t["model"] = name; t["score"] = sc[name]; rows.append(t)
        w = base.copy()
        for name in sc:
            w[name] = rp(pred, sc[name])
        w["P4_basebag+P3rank"] = (w["NP_P2_base_bag"] + w["NP_P3_rank_bag"]) / 2
        t = base.copy(); t["model"] = "P4_basebag+P3rank"; t["score"] = w["P4_basebag+P3rank"]; rows.append(t)
        res[sp] = {}
        for name in ["NP_P2_base_bag", "NP_P3_rank_bag", "P4_basebag+P3rank"]:
            rr = ref[(ref.split == sp) & (ref.model == name)][["rid", "umaban", "score"]]
            mine = w[["rid", "umaban", "layer"]].copy(); mine["score"] = w[name]
            j = mine.merge(rr, on=["rid", "umaban"], suffixes=("_new", "_ref"))
            diff = (j.score_new - j.score_ref).abs()
            tn = top3(j, "score_new"); tr_ = top3(j, "score_ref")
            sn = tn.groupby("rid").umaban.apply(lambda s: tuple(sorted(s)))
            sr = tr_.groupby("rid").umaban.apply(lambda s: tuple(sorted(s)))
            on = tn.groupby("rid").umaban.apply(tuple); orf = tr_.groupby("rid").umaban.apply(tuple)
            g = j[j.layer == "重賞"]
            tng = top3(g, "score_new").groupby("rid").umaban.apply(lambda s: tuple(sorted(s)))
            trg = top3(g, "score_ref").groupby("rid").umaban.apply(lambda s: tuple(sorted(s)))
            res[sp][name] = dict(rows=len(j), ref_rows=len(rr), max_abs_diff=float(diff.max()),
                                 score_equal_rows=int((diff < 1e-9).sum()),
                                 races=int(len(sn)), top3_set_match=int((sn == sr.reindex(sn.index)).sum()),
                                 top3_order_match=int((on == orf.reindex(on.index)).sum()),
                                 graded_races=int(len(tng)), graded_top3_set_match=int((tng == trg.reindex(tng.index)).sum()))
            log(sp, name, res[sp][name])
    p = OUTD / "repro_split_scores.csv.gz"
    if not p.exists():
        pd.concat(rows, ignore_index=True).to_csv(p, index=False, compression="gzip")
    q = OUTD / "repro_check.json"
    if not q.exists():
        q.write_text(json.dumps(res, ensure_ascii=False, indent=1))
    log("repro done")


def final():
    DF = F3.load_phase3_table()
    train = DF[(DF.date >= "2023-01-01") & (DF.date <= "2026-12-21")].sort_values(["rid", "umaban"]).reset_index(drop=True)
    meta = {"candidate": "P4_basebag+P3rank",
            "definition": "NP_P2_base_bag と NP_P3_rank_bag の、それぞれレース内順位百分位の等重み平均（phase4_rules.py）",
            "train_start": str(train.date.min().date()) if hasattr(train.date.min(), "date") else str(train.date.min()),
            "train_end": "2026-12-21", "train_rows": int(len(train)), "train_races": int(train.rid.nunique()),
            "seeds": SEEDS, "threads": 2, "cfg": T.CFG, "dropped": DROP, "models": {}}
    for name, kind, extra in SPECS:
        for sd in SEEDS:
            path = OUTD / f"{name}_seed{sd}.cbm"
            if path.exists():
                raise RuntimeError(f"既存ファイルがあるため中止: {path}")
        pp = None
        for sd in SEEDS:
            pp, cols, m = fit_seed(kind, train, extra, sd)
            m.save_model(str(OUTD / f"{name}_seed{sd}.cbm"))
            log(name, "seed", sd, "saved")
        with open(OUTD / f"{name}_preprocessor.pkl", "wb") as f:
            pickle.dump({"pp": pp, "extra": extra, "columns": cols}, f)
        meta["models"][name] = {"kind": kind, "extra": extra, "n_features": len(cols)}
    (OUTD / "model_meta.json").write_text(json.dumps(meta, ensure_ascii=False, indent=1))
    log("final saved", json.dumps({k: v["n_features"] for k, v in meta["models"].items()}))


if __name__ == "__main__":
    {"repro": repro, "final": final}[sys.argv[1]]()
