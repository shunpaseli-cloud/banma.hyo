#!/usr/bin/env python3
"""Phase 5: 前向き評価（12月28日〜30日）と 1月2日の予測保存

入力: experiments/outputs/forward_features.csv.gz（rebuild_features.py が生データから point-in-time で作成）
モデル: 固定候補 P4_layer_rule（Split 2 相当 → 全層 NP_blend = NP_P2_base_bag と NP_P2_rank_feat_bag の順位平均）
払戻: data_ro/results_20261228_20261230.csv の三連単（100円あたり）。600円/R・三連単3頭BOX。
注意: 12月28日以降の本番 H_prev_all3 スコアは無いので、本番との比較はしない。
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

DATA = ROOT / "data_ro"
OUT = ROOT / "experiments" / "outputs"
FEAT = OUT / "forward_features.csv.gz"


def main():
    if not FEAT.exists():
        print("forward_features.csv.gz がありません。先に rebuild_features.py を実行してください。")
        sys.exit(2)
    df = pd.read_csv(FEAT, dtype={"jockey": str, "prev_layer": str})
    df["jockey"] = df.jockey.fillna("__NA__")
    df["prev_layer"] = df.prev_layer.fillna("__NA__")
    df = df.sort_values(["rid", "umaban"]).reset_index(drop=True)
    df["score"] = FS.blend_score(df)
    ranked, bx = FS.boxes(df)
    ranked = ranked.merge(bx, on="rid")
    ranked[["rid", "date", "layer", "umaban", "horse", "jockey", "score", "rank", "box"]].to_csv(
        OUT / "forward_predictions_all.csv", index=False, encoding="utf-8-sig")

    # ---- 12月28日〜30日の答え合わせ
    res = pd.read_csv(DATA / "results_20261228_20261230.csv")
    rr = res.groupby("rid").agg(date=("date", "first"), combo=("trifecta_combo", "first"), yen=("trifecta_yen_per_100", "first"),
                                npay=("trifecta_n_payouts", "first")).reset_index()
    t3 = res[res.finish <= 3].groupby("rid").umaban.apply(lambda s: set(int(x) for x in s))
    lay = df.groupby("rid").layer.first()
    races = pd.DataFrame({
        "rid": rr.rid, "date": rr.date, "layer": rr.rid.map(lay),
        "deadheat": rr.npay > 1,
        "pays_parsed": [[([int(x) for x in str(c).split("-")], float(y))] for c, y in zip(rr.combo, rr.yen)],
        "top3_parsed": rr.rid.map(t3),
    })
    j = E.judge(races, bx[bx.rid.isin(races.rid)])
    j[["rid", "date", "layer", "box", "hit", "pay", "zero", "k_placed"]].to_csv(OUT / "forward_eval_races.csv", index=False, encoding="utf-8-sig")
    summ = E.summarize(j, by_layer=True, boot=True)
    by_day = E.summarize(j.assign(layer=j.date), by_layer=False, boot=False)
    days = []
    for d, g in j.groupby("date"):
        days.append(dict(date=d, races=len(g), hits=int(g.hit.sum()), ret=g.pay.sum() / (len(g) * 600) * 100, zero=int(g.zero.sum())))
    summ.to_csv(OUT / "forward_eval_summary.csv", index=False, encoding="utf-8-sig", float_format="%.2f")
    kdist = j.k_placed.value_counts().sort_index().to_dict()
    meta = dict(note="12月28日以降の本番 H_prev_all3 スコアが無いため本番比較なし。CIは開催日3日分のブロックブートストラップで参考値。",
                by_day=days, k_placed_dist={int(k): int(v) for k, v in kdist.items()})
    (OUT / "forward_eval_summary.json").write_text(json.dumps(dict(summary=summ.to_dict("records"), **meta), ensure_ascii=False, indent=1, default=float))
    print(summ.to_string())
    print(json.dumps(meta, ensure_ascii=False, default=float))
    print(j[["rid", "layer", "box", "hit", "pay", "zero", "k_placed"]].to_string())

    # ---- 1月2日の予測上位3頭
    jan = ranked[(ranked.date == "2027-01-02") & (ranked["rank"] <= 3)]
    jan = jan[["rid", "date", "layer", "rank", "umaban", "horse", "jockey", "score", "box"]].sort_values(["rid", "rank"])
    jan.to_csv(OUT / "forward_pred_20270102.csv", index=False, encoding="utf-8-sig")
    print("1月2日 保存:", OUT / "forward_pred_20270102.csv", "レース数", jan.rid.nunique(), "行数", len(jan))
    print(jan.groupby("rid").agg(layer=("layer", "first"), box=("box", "first")).to_string())


if __name__ == "__main__":
    main()
