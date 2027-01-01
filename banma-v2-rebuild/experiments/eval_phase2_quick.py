"""Phase 2 候補の全カット評価（暫定）"""
import pandas as pd
import eval_harness as E

OUT = E.OUT
CUTS = [
    ("Split1 選別2025年", "Split1_sel2025", "2025-01-01", "2025-12-31"),
    ("Split1 テスト2026年", "Split1_test2026", "2026-01-01", "2026-12-21"),
    ("Split2 選別2026年前半", "Split2_sel2026H1", "2026-01-01", "2026-06-30"),
    ("Split2 テスト2026年後半", "Split2_test2026H2", "2026-07-01", "2026-12-21"),
    ("Split3 Fold2024", "Split3_Fold2024", "2024-01-01", "2024-12-31"),
    ("Split3 Fold2025", "Split3_Fold2025", "2025-01-01", "2025-12-31"),
    ("Split3 Fold2026", "Split3_Fold2026", "2026-01-01", "2026-12-21"),
    ("Split3 OOS連結", "Split3_OOS", "2024-01-01", "2026-12-21"),
    ("Split3 確認期間", "Split3_OOS", "2025-01-01", "2026-11-07"),
]

def load_judged(path):
    preds = pd.read_csv(path)
    races = E.load_races()
    judged = {}
    for (sp, m), gm in preds.groupby(["split", "model"]):
        judged[(sp, m)] = E.judge(races, E.top3_from_scores(gm, "score"))
    return judged

def get(judged, sp, m):
    if sp == "Split3_OOS":
        return pd.concat([judged[(f"Split3_{f}", m)] for f in ["Fold2024", "Fold2025", "Fold2026"]], ignore_index=True)
    return judged[(sp, m)]

if __name__ == "__main__":
    j2 = load_judged(OUT / "phase2_horse_scores.csv.gz")
    j1 = load_judged(OUT / "phase1_horse_scores.csv.gz")
    bench = pd.read_csv(OUT / "benchmark_H_prev_all3_race_results.csv")
    models = sorted({m for _, m in j2})
    for cname, sp, s, e in CUTS:
        b = E.period_slice(bench, s, e)
        line = [cname]
        def fmt(j):
            return f"{int(j.hit.sum())}/{j.hit.mean()*100:.2f}/{j.pay.sum()/(len(j)*600)*100:.1f}/{int(j.zero.sum())}"
        line.append("H " + fmt(b))
        line.append("M5a " + fmt(E.period_slice(get(j1, sp, "M5a_CatBoost_top3"), s, e)))
        for m in models:
            line.append(m.replace("P2_", "") + " " + fmt(E.period_slice(get(j2, sp, m), s, e)))
        print(" | ".join(line))
    # layer view for selection periods and tests
    for cname, sp, s, e in CUTS:
        for L in E.LAYERS:
            b = E.period_slice(bench, s, e)
            b = b[b.layer == L]
            def fmt(j):
                j = j[j.layer == L]
                return f"{int(j.hit.sum())}/{j.hit.mean()*100:.2f}/{j.pay.sum()/(len(j)*600)*100:.1f}/{int(j.zero.sum())}"
            line = [cname, L, str(len(b)), "H " + fmt(b)]
            for m in models:
                line.append(m.replace("P2_", "") + " " + fmt(E.period_slice(get(j2, sp, m), s, e)))
            print(" | ".join(line))
