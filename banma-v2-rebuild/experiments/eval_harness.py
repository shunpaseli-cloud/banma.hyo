"""ばん馬表 並行ベース再建 — 共通評価基盤 (eval_harness)

- 賭け式: 各レース予測上位3頭の三連単3頭BOX（6点×100円＝600円/R）
- 指標: 対象R数・的中数・的中率・参考回収率・0頭絡み件数/率・3層別(≤3歳/≥4歳平場/重賞)＋合計
- 95%CI: 開催日ブロックブートストラップ（B=2000, seed=42）
- ベンチマーク H_prev_all3 は _baseline_race.csv の保存BOX（score降順上位3頭＋mem馬の強制組入れ）を使用。
  スコアからの再構成関数 benchmark_box_from_scores() も提供し、保存BOXとの一致を検証する。

読み取り専用データのみ参照し、書き込みは /home/workdir/banma-v2-rebuild/ 配下のみ。
"""
from __future__ import annotations

import ast
import json
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path("/home/workdir/banma-v2-rebuild")
OUT = ROOT / "experiments" / "outputs"
BASE = Path("/home/workdir/banma-hyo/validations")
F_RACE = BASE / "one_hit_vs_zero_hit_20261228/_baseline_race.csv"
F_HSCORE = BASE / "one_hit_vs_zero_hit_20261228/_baseline_horse_scores.csv"
F_RFEAT = BASE / "miss_deep_dive_20261228/_race_features.pkl"
F_HORSES = BASE / "miss_deep_dive_20261228/_horses.pkl"
F_STARTS = BASE / "jockey_and_sled_affinity_20261228/_starts_features.pkl"
F_ZB = BASE / "zero_base_raw_features_20261228/_zb_horses.pkl"

LAYERS = ["≤3歳", "≥4歳平場", "重賞"]
STAKE = 600
B_BOOT = 2000
SEED = 42

PERIODS = {
    "2023年": ("2023-01-01", "2023-12-31"),
    "2024年": ("2024-01-01", "2024-12-31"),
    "2025年内部検証": ("2025-01-01", "2025-12-31"),
    "2026年テスト": ("2026-01-01", "2026-12-21"),
    "2026年前半": ("2026-01-01", "2026-06-30"),
    "2026年後半": ("2026-07-01", "2026-12-21"),
    "確認期間(2025年1月1日〜2026年11月7日)": ("2025-01-01", "2026-11-07"),
    "OOS連結(2024〜2026年)": ("2024-01-01", "2026-12-21"),
    "通算(2023年1月2日〜2026年12月21日)": ("2023-01-02", "2026-12-21"),
}


def load_races() -> pd.DataFrame:
    r = pd.read_csv(F_RACE)
    r["pays_parsed"] = r["pays"].apply(ast.literal_eval)
    r["top3_parsed"] = r["top3set"].apply(lambda s: set(ast.literal_eval(s)))
    r["bench_box"] = r["box"]
    r["bench_hit"] = r["hit"].astype(int)
    r["bench_pay"] = r["pay"].astype(float)
    r["bench_zero"] = r["zero"].astype(int)
    return r[["rid", "date", "layer", "deadheat", "pays_parsed", "top3_parsed",
              "bench_box", "bench_hit", "bench_pay", "bench_zero"]].copy()


def load_benchmark_horses() -> pd.DataFrame:
    return pd.read_csv(F_HSCORE)


def benchmark_box_from_scores(h: pd.DataFrame) -> pd.Series:
    """score降順（同点は馬番昇順）上位3頭。mem馬が上位3頭外なら3番手と入れ替え（強制組入れ）。"""
    hs = h.sort_values(["rid", "score", "umaban"], ascending=[True, False, True]).copy()
    hs["rk"] = hs.groupby("rid").cumcount() + 1
    out = {}
    for rid, g in hs.groupby("rid", sort=False):
        top = list(g.loc[g.rk <= 3, "umaban"])
        mem = list(g.loc[g.mem.astype(bool), "umaban"])
        if mem and mem[0] not in top:
            top = top[:2] + [mem[0]]
        out[rid] = "-".join(map(str, sorted(int(x) for x in top)))
    return pd.Series(out, name="box")


def top3_from_scores(df: pd.DataFrame, score_col: str, ascending: bool = False) -> pd.DataFrame:
    """馬単位スコアから各レース上位3頭BOXを作る。同点は馬番昇順。欠損スコアは最下位扱い。"""
    d = df[["rid", "umaban", score_col]].copy()
    d["_s"] = d[score_col].astype(float)
    d["_s"] = d["_s"].fillna(-np.inf if not ascending else np.inf)
    d = d.sort_values(["rid", "_s", "umaban"], ascending=[True, ascending, True])
    top = d.groupby("rid").head(3)
    box = top.groupby("rid")["umaban"].apply(lambda s: "-".join(map(str, sorted(int(x) for x in s))))
    cnt = top.groupby("rid").size()
    if (cnt < 3).any():
        raise ValueError("3頭未満のレースがあります: %s" % list(cnt[cnt < 3].index[:5]))
    return box.rename("box").reset_index()


def judge(races: pd.DataFrame, boxes: pd.DataFrame) -> pd.DataFrame:
    """boxes: columns rid, box('a-b-c')。races と結合して hit/pay/zero を判定。"""
    m = races.merge(boxes[["rid", "box"]], on="rid", how="inner")
    hits, pays, zeros, ks = [], [], [], []
    for box, plist, t3, dh in zip(m.box, m.pays_parsed, m.top3_parsed, m.deadheat):
        b = set(int(x) for x in str(box).split("-"))
        if len(b) != 3:
            raise ValueError(f"BOXが3頭ではありません: {box}")
        h = 0
        p = 0.0
        for combo, yen in plist:
            if set(combo) == b:
                h = 1
                p += float(yen)
        k = len(b & t3)
        z = int(k == 0 and not bool(dh))  # 同着レースは「同着例外」で0頭絡みに数えない（基準定義）
        hits.append(h)
        pays.append(p)
        zeros.append(z)
        ks.append(k)
    m["hit"] = hits
    m["pay"] = pays
    m["zero"] = zeros
    m["k_placed"] = ks
    return m


def _block_boot(dates: np.ndarray, hit: np.ndarray, pay: np.ndarray, B: int = B_BOOT, seed: int = SEED):
    ud, inv = np.unique(dates, return_inverse=True)
    nd = len(ud)
    n_d = np.bincount(inv, minlength=nd).astype(float)
    h_d = np.bincount(inv, weights=hit, minlength=nd)
    p_d = np.bincount(inv, weights=pay, minlength=nd)
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, nd, size=(B, nd))
    N = n_d[idx].sum(1)
    hr = h_d[idx].sum(1) / N * 100
    rr = p_d[idx].sum(1) / (N * STAKE) * 100
    return (float(np.percentile(hr, 2.5)), float(np.percentile(hr, 97.5)),
            float(np.percentile(rr, 2.5)), float(np.percentile(rr, 97.5)))


def summarize(j: pd.DataFrame, by_layer: bool = True, boot: bool = True) -> pd.DataFrame:
    rows = []
    groups = [("合計", j)]
    if by_layer:
        groups = [(L, j[j.layer == L]) for L in LAYERS] + groups
    for name, g in groups:
        n = len(g)
        if n == 0:
            rows.append({"層": name, "対象R": 0})
            continue
        rec = {
            "層": name,
            "対象R": n,
            "的中数": int(g.hit.sum()),
            "的中率%": g.hit.mean() * 100,
            "参考回収率%": g.pay.sum() / (n * STAKE) * 100,
            "0頭絡み": int(g.zero.sum()),
            "0頭絡み率%": g.zero.mean() * 100,
        }
        if boot:
            a, b, c, d = _block_boot(g.date.values, g.hit.values.astype(float), g.pay.values.astype(float))
            rec["的中率95%CI"] = f"[{a:.2f}, {b:.2f}]"
            rec["回収率95%CI"] = f"[{c:.2f}, {d:.2f}]"
            rec.update({"hr_lo": a, "hr_hi": b, "rr_lo": c, "rr_hi": d})
        rows.append(rec)
    return pd.DataFrame(rows)


def period_slice(j: pd.DataFrame, start: str, end: str) -> pd.DataFrame:
    return j[(j.date >= start) & (j.date <= end)]


def paired_diff_boot(ja: pd.DataFrame, jb: pd.DataFrame, B: int = B_BOOT, seed: int = SEED):
    """同一レース集合での a−b の差（的中率pt・回収率pt）の開催日ブロック95%CI。"""
    m = ja[["rid", "date", "hit", "pay"]].merge(jb[["rid", "hit", "pay"]], on="rid", suffixes=("_a", "_b"))
    ud, inv = np.unique(m.date.values, return_inverse=True)
    nd = len(ud)
    n_d = np.bincount(inv, minlength=nd).astype(float)
    dh = np.bincount(inv, weights=(m.hit_a - m.hit_b).astype(float), minlength=nd)
    dp = np.bincount(inv, weights=(m.pay_a - m.pay_b).astype(float), minlength=nd)
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, nd, size=(B, nd))
    N = n_d[idx].sum(1)
    hr = dh[idx].sum(1) / N * 100
    rr = dp[idx].sum(1) / (N * STAKE) * 100
    return {
        "d_hit_pt": float((m.hit_a - m.hit_b).mean() * 100),
        "d_hit_lo": float(np.percentile(hr, 2.5)), "d_hit_hi": float(np.percentile(hr, 97.5)),
        "d_ret_pt": float((m.pay_a - m.pay_b).sum() / (len(m) * STAKE) * 100),
        "d_ret_lo": float(np.percentile(rr, 2.5)), "d_ret_hi": float(np.percentile(rr, 97.5)),
    }


def fmt_table(df: pd.DataFrame) -> str:
    cols = [c for c in ["モデル", "期間", "層", "対象R", "的中数", "的中率%", "的中率95%CI", "参考回収率%", "回収率95%CI", "0頭絡み", "0頭絡み率%"] if c in df.columns]
    d = df[cols].copy()
    for c in ["的中率%", "参考回収率%", "0頭絡み率%"]:
        if c in d:
            d[c] = d[c].map(lambda v: "" if pd.isna(v) else f"{v:.2f}")
    head = "| " + " | ".join(cols) + " |"
    sep = "|" + "|".join(["---"] * len(cols)) + "|"
    lines = [head, sep]
    for _, r in d.iterrows():
        lines.append("| " + " | ".join(str(r[c]) for c in cols) + " |")
    return "\n".join(lines)


# ---------------- ベンチマーク再現検証 ----------------
EXPECTED = {
    "2025年内部検証": {"n": 1656, "hits": 133, "hr": 8.03, "rr": 87.10, "zero": 169},
    "2026年テスト": {"n": 1747, "hits": 138, "hr": 7.90, "rr": 123.57, "zero": 173,
                 "layers": {"≤3歳": (63, 155.66), "≥4歳平場": (74, 84.85), "重賞": (1, 9.07)}},
    "確認期間(2025年1月1日〜2026年11月7日)": {"n": 3175, "hits": 257, "hr": 8.09, "rr": 106.62, "zero": 314},
    "通算(2023年1月2日〜2026年12月21日)": {"n": 6979, "hits": 456, "hr": 6.53, "rr": 89.21, "zero": 691},
}


def verify_benchmark(save: bool = True) -> dict:
    races = load_races()
    h = load_benchmark_horses()
    # 1) 保存BOXでの判定
    jb = judge(races, races[["rid", "bench_box"]].rename(columns={"bench_box": "box"}))
    agree = {
        "hit一致率": float((jb.hit == jb.bench_hit).mean()),
        "pay一致率": float(np.isclose(jb.pay, jb.bench_pay).mean()),
        "zero一致率": float((jb.zero == jb.bench_zero).mean()),
    }
    # 2) スコアからのBOX再構成
    rec = benchmark_box_from_scores(h)
    box_agree = float((rec.reindex(races.rid).values == races.bench_box.values).mean())
    pure = h.sort_values(["rid", "score", "umaban"], ascending=[True, False, True]).groupby("rid").head(3)
    pure = pure.groupby("rid").umaban.apply(lambda s: "-".join(map(str, sorted(s))))
    pure_agree = float((pure.reindex(races.rid).values == races.bench_box.values).mean())
    jr = judge(races, rec.rename("box").reset_index().rename(columns={"index": "rid"}))
    results = {}
    all_ok = True
    for pname, exp in EXPECTED.items():
        s, e = PERIODS[pname]
        g = period_slice(jb, s, e)
        got = {"n": int(len(g)), "hits": int(g.hit.sum()), "hr": round(g.hit.mean() * 100, 2),
               "rr": round(g.pay.sum() / (len(g) * STAKE) * 100, 2), "zero": int(g.zero.sum())}
        ok = all(got[k] == exp[k] for k in ["n", "hits", "hr", "rr", "zero"])
        lay = {}
        if "layers" in exp:
            for L, (eh, er) in exp["layers"].items():
                gg = g[g.layer == L]
                lv = {"n": int(len(gg)), "hits": int(gg.hit.sum()), "hr": round(gg.hit.mean() * 100, 2),
                      "rr": round(gg.pay.sum() / (len(gg) * STAKE) * 100, 2), "zero": int(gg.zero.sum())}
                lv["一致"] = (lv["hits"] == eh and lv["rr"] == er)
                ok = ok and lv["一致"]
                lay[L] = {"期待": {"hits": eh, "rr": er}, "実測": lv}
        gr = period_slice(jr, s, e)
        rec_same = bool((gr.hit.values == g.hit.values).all() and np.isclose(gr.pay.values, g.pay.values).all() and (gr.zero.values == g.zero.values).all())
        results[pname] = {"期待": {k: v for k, v in exp.items() if k != "layers"}, "実測": got, "一致": bool(ok),
                          "層別": lay, "スコア再構成でも同一": rec_same}
        all_ok = all_ok and ok and rec_same
    summ = []
    for pname in PERIODS:
        s, e = PERIODS[pname]
        t = summarize(period_slice(jb, s, e))
        t.insert(0, "期間", pname)
        summ.append(t)
    summ = pd.concat(summ, ignore_index=True)
    out = {"判定一致": agree, "保存BOXとスコア再構成BOXの一致率": box_agree,
           "mem強制組入れなしのscore上位3頭との一致率": pure_agree,
           "期間別": results, "全一致": bool(all_ok and min(agree.values()) == 1.0 and box_agree == 1.0)}
    if save:
        OUT.mkdir(parents=True, exist_ok=True)
        (OUT / "benchmark_verification.json").write_text(json.dumps(out, ensure_ascii=False, indent=2, default=lambda o: o.item() if hasattr(o, "item") else str(o)))
        summ.insert(0, "モデル", "H_prev_all3")
        summ.to_csv(OUT / "benchmark_H_prev_all3_summary.csv", index=False)
        jb[["rid", "date", "layer", "box", "hit", "pay", "zero", "k_placed"]].to_csv(OUT / "benchmark_H_prev_all3_race_results.csv", index=False)
    return out


if __name__ == "__main__":
    res = verify_benchmark()
    print(json.dumps(res, ensure_ascii=False, indent=2))
