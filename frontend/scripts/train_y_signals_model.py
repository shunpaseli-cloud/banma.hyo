#!/usr/bin/env python3
"""Train and backtest the Y-layer 29+signals model (no popularity/odds).

Does not read or write learned_model.json.

Default data dir: BANMA_Y_SIGNALS_DATA or /workspace/banma_age_models/outputs
(the walk-forward feature arrays from the t357/t358 experiment).

Exit 0 only if backtest matches the locked targets:
  full 390/6751, confirm 2025-01-01..2026-11-07 216/3175, Y confirm 112/1766.
"""
from __future__ import annotations

import csv
import json
import os
import sys
from collections import defaultdict
from pathlib import Path

import numpy as np

DATA = Path(os.environ.get("BANMA_Y_SIGNALS_DATA", "/workspace/banma_age_models/outputs"))
OUT_JSON = Path(os.environ.get(
    "BANMA_Y_SIGNALS_OUT",
    str(Path(__file__).resolve().parents[1] / "src/data/learned_model_y_signals.json"),
))
PAY = Path(os.environ.get("BANMA_OFFICIAL_PAYOUTS", "/workspace/banma_wide_trio/outputs/official_payouts.json"))

LAM = 0.92
RAIN_TH = 1.8
K = 0.05
WARM = 10
Y_SUBS = ("pure_2", "pure_3", "mixed_3_4plus")
FEATURES29 = json.load(open(DATA / "build_meta.json"))["features29"]
EXTRAS = json.load(open(DATA / "build_meta.json"))["extra_names"]
FEATURES = FEATURES29 + EXTRAS
TARGETS = {
    "full_hits": 390, "full_races": 6751,
    "confirm_hits": 216, "confirm_races": 3175,
    "confirm_y_hits": 112, "confirm_y_races": 1766,
}
EFFECTIVE_FROM = "2026-12-04"
LAST_RESULT = "2026-11-07"
STAKE = 600


def wfit(Xa, ya, w, lam=1.0):
    ok = ~np.isnan(ya)
    Xa, ya, w = Xa[ok], ya[ok], w[ok]
    if len(ya) < 10:
        return None
    mu = np.array([np.nanmean(c) if np.isfinite(c).any() else 0.0 for c in Xa.T])
    Xf = np.where(np.isnan(Xa), mu, Xa)
    sd = np.sqrt(((Xf - mu) ** 2).mean(0)) + 1e-9
    Z = np.hstack([np.ones((len(Xf), 1)), (Xf - mu) / sd])
    A = (Z * w[:, None]).T @ Z
    A[np.arange(1, A.shape[0]), np.arange(1, A.shape[0])] += lam
    try:
        b = np.linalg.solve(A, (Z * w[:, None]).T @ ya)
    except np.linalg.LinAlgError:
        b = np.linalg.lstsq(A, (Z * w[:, None]).T @ ya, rcond=None)[0]
    return {"mu": mu.tolist(), "sd": sd.tolist(), "b": b.tolist()}


def apply_model(m, Xa):
    mu, sd, b = np.array(m["mu"]), np.array(m["sd"]), np.array(m["b"])
    Xf = np.where(np.isnan(Xa), mu, Xa)
    return b[0] + ((Xf - mu) / np.maximum(sd, 1e-9)) @ b[1:]


def pack_model(m):
    if m is None:
        return None
    return {
        "mu": [float(x) for x in m["mu"]],
        "sd": [float(x) for x in m["sd"]],
        "b": [float(x) for x in m["b"]],
    }


def trifecta_pay(combos, box):
    b = frozenset(int(x) for x in box)
    tot = 0
    for p in combos:
        if frozenset(int(x) for x in p["combo"]) == b:
            tot += int(p["yen"])
    return tot


def rank_umaban(u, raw, mem, hs):
    adj = np.maximum(raw, 0.001) - np.where(mem == 1, 0.0, K * np.minimum(hs, 3.0))
    order = np.lexsort((u, -adj))
    if np.any(mem == 1):
        mem_first = [i for i in order if mem[i] == 1]
        rest = [i for i in order if mem[i] != 1]
        order = np.array(mem_first + rest, dtype=int)
    return [int(x) for x in u[order]]


def main():
    arr = np.load(DATA / "horse_arrays.npz")
    X = np.hstack([arr["X29"], arr["Xex"]])
    y, u, mem, hs, m = arr["y"], arr["u"], arr["mem"], arr["hs"], arr["m"]
    idx_rid, idx_date, idx_layer, idx_sub = [], [], [], []
    with open(DATA / "horse_index.csv") as f:
        for row in csv.DictReader(f):
            idx_rid.append(row["rid"])
            idx_date.append(row["date"])
            idx_layer.append(row["layer"])
            idx_sub.append(row["subtype"])
    idx_rid = np.array(idx_rid)
    idx_date = np.array(idx_date)
    idx_sub = np.array(idx_sub)
    is_y = np.isin(idx_sub, list(Y_SUBS))
    rain = m >= RAIN_TH
    days = sorted(set(idx_date.tolist()))
    di = {d: i for i, d in enumerate(days)}
    DN = np.array([di[d] for d in idx_date], dtype=int)

    day_has = np.zeros(len(days), dtype=bool)
    rain_has = np.zeros(len(days), dtype=bool)
    for i in np.where(is_y)[0]:
        day_has[DN[i]] = True
        if rain[i]:
            rain_has[DN[i]] = True
    days_before = np.cumsum(day_has) - day_has
    rain_before = np.cumsum(rain_has) - rain_has

    raw = np.full(len(y), np.nan)
    used = np.array([""] * len(y), dtype=object)
    last_normal = last_rain = None

    for i, d in enumerate(days):
        cur = DN == i
        past = DN < i
        if days_before[i] < WARM:
            continue
        p_past = past & is_y
        p_cur = cur & is_y
        if not np.any(p_past) or not np.any(p_cur):
            continue
        w = LAM ** (i - 1 - DN)
        model_n = wfit(X[p_past], y[p_past], w[p_past])
        if model_n is None:
            continue
        last_normal = model_n
        raw[p_cur] = apply_model(model_n, X[p_cur])
        used[p_cur] = "normal"
        if rain_before[i] >= WARM:
            pr = p_past & rain
            model_r = wfit(X[pr], y[pr], w[pr])
            rc = p_cur & rain
            if model_r is not None and np.any(rc):
                last_rain = model_r
                raw[rc] = apply_model(model_r, X[rc])
                used[rc] = "rain"

    # final = fit on all Y rows through LAST_RESULT (including that day)
    last_i = di[LAST_RESULT]
    past_final = (DN <= last_i) & is_y
    w_final = LAM ** (last_i + 1 - 1 - DN)  # as if predicting the next day after LAST_RESULT
    # Use date index of a synthetic next day = last_i+1
    w_next = LAM ** ((last_i + 1) - 1 - DN)
    final_n = wfit(X[past_final], y[past_final], w_next[past_final])
    final_r = wfit(X[past_final & rain], y[past_final & rain], w_next[past_final & rain])

    races = list(csv.DictReader(open(DATA / "race_index.csv")))
    targets = json.load(open(DATA / "race_targets.json"))
    by_rid = defaultdict(list)
    for i, rid in enumerate(idx_rid):
        by_rid[rid].append(i)

    def order_for(rid):
        rec = next(r for r in races if r["rid"] == rid)
        if rec["layer"] != "Y":
            return [int(x) for x in rec["current_order"].split("-")]
        ix = np.array(by_rid[rid], dtype=int)
        sc = raw[ix]
        if np.isnan(sc).any():
            return [int(x) for x in rec["current_order"].split("-")]
        return rank_umaban(u[ix], sc, mem[ix], hs[ix])

    def summarize(lo, hi, layer=None):
        hits = 0
        n = 0
        yhits = 0
        yn = 0
        for rec in races:
            if not (lo <= rec["date"] <= hi):
                continue
            n += 1
            box = order_for(rec["rid"])[:3]
            yen = trifecta_pay(targets[rec["rid"]]["trifecta"], box)
            hit = int(yen > 0)
            hits += hit
            if rec["layer"] == "Y":
                yn += 1
                yhits += hit
        return {"races": n, "hits": hits, "hit_rate": hits / n if n else None,
                "y_races": yn, "y_hits": yhits}

    full = summarize("2023-01-02", "2026-11-07")
    confirm = summarize("2025-01-01", "2026-11-07")
    print("BACKTEST full", full)
    print("BACKTEST confirm", confirm)

    ok = (
        full["hits"] == TARGETS["full_hits"] and full["races"] == TARGETS["full_races"]
        and confirm["hits"] == TARGETS["confirm_hits"] and confirm["races"] == TARGETS["confirm_races"]
        and confirm["y_hits"] == TARGETS["confirm_y_hits"] and confirm["y_races"] == TARGETS["confirm_y_races"]
    )
    print("MATCH" if ok else "MISMATCH", TARGETS)

    out = {
        "version": 1,
        "kind": "y_only_29_signals",
        "method": "Y-only exp-weighted ridge OLS lambda=0.92, ridge=1, 29 production features + 7 signal features; rain model at moisture>=1.8; streak k=0.05; Memuro exempt/axis",
        "lambda": LAM,
        "ridge": 1.0,
        "moisture_threshold": RAIN_TH,
        "streak_penalty_k": K,
        "warmup_days": WARM,
        "features": FEATURES,
        "features29": FEATURES29,
        "extra_features": EXTRAS,
        "trained_at_asia_tokyo": "2026-12-01T08:45:00+09:00",
        "last_result_date": LAST_RESULT,
        "effective_from_race_date": EFFECTIVE_FROM,
        "applies_to": {
            "race_type": "Y: 取消・除外を除く出走予定馬のうち1頭でも3歳以下",
            "effective_from_race_date": EFFECTIVE_FROM,
            "not_applied": [
                "全頭4歳以上の平場（card_score_age4 のまま）",
                "全頭4歳以上の重賞（graded5 のまま）",
                f"{EFFECTIVE_FROM} より前のレース（保存済み予想を再生成しない）",
                "単勝人気・オッズ",
            ],
        },
        "confidence_and_recommended": "unchanged: past_form is still the 29-feature horse_prev_fin_mean; recommended when past_form>=0.65; old 4-condition confidence table unchanged",
        "train_corpus": "Y races only, through 2026-11-07 (walk-forward backtest corpus). Official results 2026-11-08..11-30 are not in this coefficient file.",
        "popularity_odds": "unused",
        "learned_model_json": "not read, not written",
        "final": {"finish": pack_model(final_n)},
        "rain_final": {"finish": pack_model(final_r)},
        "backtest": {
            "period": ["2023-01-02", "2026-11-07"],
            "full": full,
            "confirm_2025_2026": confirm,
            "locked_targets": TARGETS,
            "matched_locked_targets": ok,
        },
    }
    OUT_JSON.parent.mkdir(parents=True, exist_ok=True)
    OUT_JSON.write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
    print("wrote", OUT_JSON, "bytes", OUT_JSON.stat().st_size)
    if not ok:
        sys.exit(2)


if __name__ == "__main__":
    main()
