"""Phase 4: 前向きシャドー評価（2026年12月28日〜30日）と 2027年1月2日の予測保存

現状の制約:
- 固定候補の入力特徴は、許可6ファイルの事前計算済み特徴（過去成績・騎手成績・相手関係など）に依存する。
- data_ro の出走表には年齢・性別・橇・減量印・騎手略称しかなく、過去成績系の特徴を同じ定義で再計算する処理は未実装。
- 12月28日以降の H_prev_all3 スコアはないため、本番との比較はできない。

このスクリプトは、前向き用の特徴量テーブル
  experiments/outputs/forward_features.csv.gz
（列: rid, date, umaban と固定候補の入力列）が用意された場合に、固定モデルで予測し、
結果ファイルがあれば評価する。特徴量テーブルがなければ、必要な入力を表示して終了する。
"""
from __future__ import annotations

import json
import pickle
import sys
from pathlib import Path

import numpy as np
import pandas as pd
from catboost import CatBoostClassifier, CatBoostRanker

ROOT = Path("/home/workdir/banma-v2-rebuild")
FR = ROOT / "experiments" / "frozen_candidate"
DATA = ROOT / "data_ro"
FEAT = ROOT / "experiments" / "outputs" / "forward_features.csv.gz"
OUT = ROOT / "experiments" / "outputs"
SEEDS = [42, 7, 123, 2024, 99]


def score_model(name, df):
    with open(FR / f"{name}_preprocessor.pkl", "rb") as f:
        obj = pickle.load(f)
    pp = obj["pp"]
    X = pp.transform(df).fillna(-999.0)
    X = X[[c for c in X.columns if not (c.startswith("p_") or c.startswith("pair"))]]
    acc = []
    for sd in SEEDS:
        if name == "NP_P2_base_bag":
            m = CatBoostClassifier()
            m.load_model(str(FR / f"{name}_seed{sd}.cbm"))
            s = m.predict_proba(X)[:, 1]
        else:
            m = CatBoostRanker()
            m.load_model(str(FR / f"{name}_seed{sd}.cbm"))
            s = m.predict(X)
        acc.append(pd.Series(s).groupby(df.rid.values).rank(pct=True).values)
    return np.mean(acc, axis=0)


def main():
    if not FEAT.exists():
        print("前向き用特徴量テーブルがありません:", FEAT)
        print("必要なもの: 2026年12月28日〜30日および2027年1月2日の各出走馬について、")
        print("固定候補の入力特徴（Phase 1 特徴から p_* と派生列を除いたもの、Phase 2 追加特徴）を、")
        print("2026年12月21日まで＋前向き期間内の当該レースより前の結果から point-in-time で再計算したテーブル。")
        print("出走表 racecards_20261228_20270102.csv だけでは過去成績系の特徴を再現できません。")
        sys.exit(2)
    df = pd.read_csv(FEAT)
    a = score_model("NP_P2_base_bag", df)
    b = score_model("NP_P2_rank_feat_bag", df)
    df["score"] = (a + b) / 2
    df = df.sort_values(["rid", "score", "umaban"], ascending=[True, False, True])
    df["rank"] = df.groupby("rid").cumcount() + 1
    box = df[df["rank"] <= 3].groupby("rid").umaban.apply(lambda s: "-".join(map(str, sorted(int(x) for x in s))))
    pred = df[["rid", "date", "umaban", "score", "rank"]].merge(box.rename("box"), on="rid")
    pred.to_csv(OUT / "forward_predictions.csv", index=False)

    res_path = DATA / "results_20261228_20261230.csv"
    res = pd.read_csv(res_path)
    rows = []
    for rid, g in pred[pred.date <= "2026-12-30"].groupby("rid"):
        bx = set(int(x) for x in g.box.iloc[0].split("-"))
        rr = res[res.rid == rid]
        combo = str(rr.trifecta_combo.iloc[0])
        top3 = set(int(x) for x in combo.split("-"))
        hit = int(bx == top3)
        pay = float(rr.trifecta_yen_per_100.iloc[0]) * hit
        rows.append(dict(rid=rid, date=g.date.iloc[0], box=g.box.iloc[0], hit=hit, pay=pay, zero=int(len(bx & top3) == 0)))
    ev = pd.DataFrame(rows)
    ev.to_csv(OUT / "forward_eval_races.csv", index=False)
    n = len(ev)
    summary = dict(races=n, hits=int(ev.hit.sum()), hit_rate=ev.hit.mean() * 100,
                   ref_return=ev.pay.sum() / (n * 600) * 100, zero=int(ev.zero.sum()),
                   note="12月28日以降の H_prev_all3 スコアがないため本番比較なし")
    (OUT / "forward_eval_summary.json").write_text(json.dumps(summary, ensure_ascii=False, indent=1))
    print(json.dumps(summary, ensure_ascii=False, indent=1))
    jan = pred[pred.date == "2027-01-02"]
    jan.to_csv(OUT / "forward_predictions_20270102.csv", index=False)
    print("1月2日予測行数", len(jan))


if __name__ == "__main__":
    main()
