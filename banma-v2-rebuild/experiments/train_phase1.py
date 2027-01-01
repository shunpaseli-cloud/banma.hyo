"""Phase 1 Step 3: 3つの時系列分割でゼロベースモデルを学習し、H_prev_all3 と並走比較する。
選別（ハイパラ・ブレンド重み）は各Splitの選別期間のみ。Split 3 の各Foldは学習期間内の直近分割で選別し、テスト年は一切見ない。
"""
from __future__ import annotations

import itertools
import json
import time
import warnings

import numpy as np
import pandas as pd
import lightgbm as lgb
from catboost import CatBoostClassifier, CatBoostRanker
from sklearn.linear_model import LogisticRegression, Ridge

import features as F
import eval_harness as E

warnings.filterwarnings("ignore")
OUT = E.OUT
SEED = 42
t0 = time.time()


def log(*a):
    print(f"[{time.time() - t0:7.1f}s]", *a, flush=True)


DF = F.load_horse_table()
RACES = E.load_races()
BENCH = pd.read_csv(OUT / "benchmark_H_prev_all3_race_results.csv")


def mask_period(d, s, e):
    return (d.date >= s) & (d.date <= e)


# ---------------- モデル定義 ----------------
LGB_GRID = {
    "small": dict(num_leaves=15, learning_rate=0.05, n_estimators=300, min_child_samples=60, colsample_bytree=0.7, subsample=0.8, subsample_freq=1, reg_lambda=1.0),
    "mid": dict(num_leaves=31, learning_rate=0.03, n_estimators=600, min_child_samples=40, colsample_bytree=0.7, subsample=0.8, subsample_freq=1, reg_lambda=1.0),
    "shallow": dict(num_leaves=7, learning_rate=0.05, n_estimators=400, min_child_samples=100, colsample_bytree=0.8, subsample=0.8, subsample_freq=1, reg_lambda=5.0),
}
CAT_GRID = {
    "d6": dict(depth=6, learning_rate=0.05, iterations=600, l2_leaf_reg=3.0),
    "d4": dict(depth=4, learning_rate=0.05, iterations=800, l2_leaf_reg=5.0),
}
LIN_GRID = {"C0.03": dict(C=0.03), "C0.3": dict(C=0.3), "ridge": dict(alpha=10.0)}


def _sorted(d):
    return d.sort_values(["rid", "umaban"]).reset_index(drop=True)


def fit_predict(kind, cfg, train, pred_sets):
    """train で前処理を fit し学習、pred_sets(dict name->df) それぞれにスコアを返す。"""
    tr = _sorted(train)
    fp = F.FoldPreprocessor().fit_transform_setup(tr)
    Xtr = fp.transform(tr)
    out = {}
    if kind in ("lgb_top3", "lgb_top2", "lgb_win"):
        y = {"lgb_top3": "y_top3", "lgb_top2": "y_top2", "lgb_win": "y_win"}[kind]
        m = lgb.LGBMClassifier(random_state=SEED, verbose=-1, n_jobs=2, **cfg)
        m.fit(Xtr, tr[y])
        for k, d in pred_sets.items():
            out[k] = m.predict_proba(fp.transform(d))[:, 1]
    elif kind == "lgb_rank":
        grp = tr.groupby("rid", sort=False).size().values
        m = lgb.LGBMRanker(objective="lambdarank", random_state=SEED, verbose=-1, n_jobs=2,
                           label_gain=[0, 1, 2, 3], **cfg)
        m.fit(Xtr, tr.y_rel, group=grp)
        for k, d in pred_sets.items():
            out[k] = m.predict(fp.transform(d))
    elif kind == "cat_top3":
        m = CatBoostClassifier(random_seed=SEED, verbose=0, thread_count=2, allow_writing_files=False, **cfg)
        m.fit(Xtr.fillna(-999.0), tr.y_top3)
        for k, d in pred_sets.items():
            out[k] = m.predict_proba(fp.transform(d).fillna(-999.0))[:, 1]
    elif kind == "cat_rank":
        gid = pd.factorize(tr.rid)[0]
        m = CatBoostRanker(loss_function="YetiRank", random_seed=SEED, verbose=0, thread_count=2, allow_writing_files=False, **cfg)
        m.fit(Xtr.fillna(-999.0), tr.y_rel, group_id=gid)
        for k, d in pred_sets.items():
            out[k] = m.predict(fp.transform(d).fillna(-999.0))
    elif kind in ("lin_logit", "lin_ridge"):
        X = fp.transform_linear(tr)
        if kind == "lin_logit":
            m = LogisticRegression(max_iter=2000, **cfg)
            m.fit(X, tr.y_top3)
            for k, d in pred_sets.items():
                out[k] = m.predict_proba(fp.transform_linear(d))[:, 1]
        else:
            m = Ridge(**cfg)
            m.fit(X, tr.y_top3)
            for k, d in pred_sets.items():
                out[k] = m.predict(fp.transform_linear(d))
    else:
        raise ValueError(kind)
    return out, m, fp


def attach(d, scores):
    r = d[["rid", "umaban"]].copy()
    r["score"] = scores
    return r


def evaluate_scores(d, scores):
    boxes = E.top3_from_scores(attach(d, scores), "score")
    return E.judge(RACES, boxes)


def sel_metric(j):
    return (float(j.hit.mean() * 100), float(j.pay.sum() / (len(j) * E.STAKE) * 100))


def race_rank_norm(d, s):
    """レース内でスコアを順位百分位に変換（ブレンド用）。"""
    t = d[["rid"]].copy()
    t["s"] = s
    return t.groupby("rid").s.rank(pct=True, ascending=True).values


# ---------------- 1つの選別プロセス ----------------
def select_and_fit(inner_train, sel, final_train, targets, tag):
    """inner_train で学習→sel で選別。決定後 final_train で再学習し targets を予測。
    final_train が inner_train と同一なら再学習を省略。"""
    chosen = {}
    sel_log = []
    preds_sel = {}
    preds_tgt = {k: {} for k in targets}

    def run_family(model_name, kind, grid):
        best = None
        cache = {}
        for gname, cfg in grid.items():
            ps, _, _ = fit_predict(kind, cfg, inner_train, {"sel": sel})
            j = evaluate_scores(sel, ps["sel"])
            hr, rr = sel_metric(j)
            sel_log.append({"tag": tag, "model": model_name, "config": gname, "選別R": len(j), "選別的中率%": hr, "選別回収率%": rr})
            cache[gname] = ps["sel"]
            key = (hr, rr)
            if best is None or key > best[0]:
                best = (key, gname)
        gname = best[1]
        chosen[model_name] = gname
        preds_sel[model_name] = cache[gname]
        # final fit
        if final_train is inner_train:
            # sel 予測のみ必要なら再計算不要だが targets 予測が必要
            pass
        ps, _, _ = fit_predict(kind, grid[gname], final_train, targets)
        for k in targets:
            preds_tgt[k][model_name] = ps[k]
        log(tag, model_name, "chosen", gname, "sel", best[0])

    run_family("M1_LGBM_top3", "lgb_top3", LGB_GRID)
    run_family("M2_LGBM_rank", "lgb_rank", LGB_GRID)
    run_family("M3a_LGBM_win", "lgb_win", LGB_GRID)
    run_family("M3b_LGBM_top2", "lgb_top2", LGB_GRID)
    # 線形
    best = None
    cache = {}
    for gname, cfg in LIN_GRID.items():
        kind = "lin_ridge" if gname == "ridge" else "lin_logit"
        ps, _, _ = fit_predict(kind, cfg, inner_train, {"sel": sel})
        j = evaluate_scores(sel, ps["sel"])
        hr, rr = sel_metric(j)
        sel_log.append({"tag": tag, "model": "M4_Linear", "config": gname, "選別R": len(j), "選別的中率%": hr, "選別回収率%": rr})
        cache[gname] = ps["sel"]
        if best is None or (hr, rr) > best[0]:
            best = ((hr, rr), gname)
    gname = best[1]
    chosen["M4_Linear"] = gname
    preds_sel["M4_Linear"] = cache[gname]
    ps, _, _ = fit_predict("lin_ridge" if gname == "ridge" else "lin_logit", LIN_GRID[gname], final_train, targets)
    for k in targets:
        preds_tgt[k]["M4_Linear"] = ps[k]
    log(tag, "M4_Linear", "chosen", gname, "sel", best[0])
    run_family("M5a_CatBoost_top3", "cat_top3", CAT_GRID)
    run_family("M5b_CatBoost_rank", "cat_rank", CAT_GRID)

    # ---- ブレンド（選別期間のみで重み決定）----
    W3 = [w for w in itertools.product([0, 0.25, 0.5, 0.75, 1.0], repeat=3) if abs(sum(w) - 1) < 1e-9]
    comps = ["M3a_LGBM_win", "M3b_LGBM_top2", "M1_LGBM_top3"]
    best = None
    for w in W3:
        s = sum(wi * race_rank_norm(sel, preds_sel[c]) for wi, c in zip(w, comps))
        j = evaluate_scores(sel, s)
        hr, rr = sel_metric(j)
        if best is None or (hr, rr) > best[0]:
            best = ((hr, rr), w)
    chosen["M3_LGBM_multitarget"] = dict(zip(comps, best[1]))
    sel_log.append({"tag": tag, "model": "M3_LGBM_multitarget", "config": str(dict(zip(comps, best[1]))), "選別R": len(sel.rid.unique()), "選別的中率%": best[0][0], "選別回収率%": best[0][1]})
    preds_sel["M3_LGBM_multitarget"] = sum(wi * race_rank_norm(sel, preds_sel[c]) for wi, c in zip(best[1], comps))
    for k, d in targets.items():
        preds_tgt[k]["M3_LGBM_multitarget"] = sum(wi * race_rank_norm(d, preds_tgt[k][c]) for wi, c in zip(best[1], comps))
    log(tag, "M3 weights", best[1], best[0])

    # 異種ブレンド: 系統ごとの選別最良を候補に
    fam = {"lgb": ["M1_LGBM_top3", "M2_LGBM_rank", "M3_LGBM_multitarget"], "lin": ["M4_Linear"], "cat": ["M5a_CatBoost_top3", "M5b_CatBoost_rank"]}
    reps = []
    for f, ms in fam.items():
        sc = [(sel_metric(evaluate_scores(sel, preds_sel[m])), m) for m in ms]
        reps.append(max(sc)[1])
    chosen["M6_blend_members"] = reps
    best = None
    for w in W3:
        s = sum(wi * race_rank_norm(sel, preds_sel[c]) for wi, c in zip(w, reps))
        j = evaluate_scores(sel, s)
        hr, rr = sel_metric(j)
        if best is None or (hr, rr) > best[0]:
            best = ((hr, rr), w)
    chosen["M6_HeteroBlend"] = dict(zip(reps, best[1]))
    sel_log.append({"tag": tag, "model": "M6_HeteroBlend", "config": str(dict(zip(reps, best[1]))), "選別R": len(sel.rid.unique()), "選別的中率%": best[0][0], "選別回収率%": best[0][1]})
    for k, d in targets.items():
        preds_tgt[k]["M6_HeteroBlend"] = sum(wi * race_rank_norm(d, preds_tgt[k][c]) for wi, c in zip(best[1], reps))
    log(tag, "M6 members", reps, "weights", best[1], best[0])
    return chosen, sel_log, preds_tgt


MODELS = ["M1_LGBM_top3", "M2_LGBM_rank", "M3_LGBM_multitarget", "M4_Linear", "M5a_CatBoost_top3", "M5b_CatBoost_rank", "M6_HeteroBlend"]


def P(s, e):
    return DF[mask_period(DF, s, e)]


def main():
    all_preds = []  # horse-level scores
    chosen_all = {}
    sel_logs = []

    def store(split, model, d, scores):
        t = d[["rid", "date", "layer", "umaban"]].copy()
        t["split"] = split
        t["model"] = model
        t["score"] = scores
        all_preds.append(t)

    # ---- Split 1 ----
    tr = P("2023-01-01", "2024-12-31")
    sel = P("2025-01-01", "2025-12-31")
    te = P("2026-01-01", "2026-12-21")
    ch, sl, pt = select_and_fit(tr, sel, pd.concat([tr, sel]), {"sel": sel, "test": te}, "Split1")
    chosen_all["Split1"] = ch
    sel_logs += sl
    for m in MODELS + ["M3a_LGBM_win", "M3b_LGBM_top2"]:
        store("Split1_sel2025", m, sel, pt["sel"][m])
        store("Split1_test2026", m, te, pt["test"][m])

    # ---- Split 2 ----
    tr = P("2023-01-01", "2025-12-31")
    sel = P("2026-01-01", "2026-06-30")
    te = P("2026-07-01", "2026-12-21")
    ch, sl, pt = select_and_fit(tr, sel, pd.concat([tr, sel]), {"sel": sel, "test": te}, "Split2")
    chosen_all["Split2"] = ch
    sel_logs += sl
    for m in MODELS + ["M3a_LGBM_win", "M3b_LGBM_top2"]:
        store("Split2_sel2026H1", m, sel, pt["sel"][m])
        store("Split2_test2026H2", m, te, pt["test"][m])

    # ---- Split 3 ----
    folds = [
        ("Fold2024", ("2023-01-01", "2023-06-30"), ("2023-07-01", "2023-12-31"), ("2023-01-01", "2023-12-31"), ("2024-01-01", "2024-12-31")),
        ("Fold2025", ("2023-01-01", "2023-12-31"), ("2024-01-01", "2024-12-31"), ("2023-01-01", "2024-12-31"), ("2025-01-01", "2025-12-31")),
        ("Fold2026", ("2023-01-01", "2024-12-31"), ("2025-01-01", "2025-12-31"), ("2023-01-01", "2025-12-31"), ("2026-01-01", "2026-12-21")),
    ]
    for fname, itr, ise, ftr, fte in folds:
        inner_train, inner_sel, final_train, test = P(*itr), P(*ise), P(*ftr), P(*fte)
        ch, sl, pt = select_and_fit(inner_train, inner_sel, final_train, {"test": test}, "Split3_" + fname)
        ch["inner_train"] = itr
        ch["inner_sel"] = ise
        ch["final_train"] = ftr
        chosen_all["Split3_" + fname] = ch
        sel_logs += sl
        for m in MODELS + ["M3a_LGBM_win", "M3b_LGBM_top2"]:
            store("Split3_" + fname, m, test, pt["test"][m])

    preds = pd.concat(all_preds, ignore_index=True)
    preds.to_csv(OUT / "phase1_horse_scores.csv.gz", index=False, compression="gzip")
    (OUT / "phase1_chosen_configs.json").write_text(json.dumps(chosen_all, ensure_ascii=False, indent=2, default=str))
    pd.DataFrame(sel_logs).to_csv(OUT / "phase1_selection_log.csv", index=False)
    log("done")


if __name__ == "__main__":
    main()
