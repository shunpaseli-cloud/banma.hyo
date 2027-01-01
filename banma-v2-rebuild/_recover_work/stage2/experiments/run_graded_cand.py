#!/usr/bin/env python3
"""重賞用候補 P4_basebag+P3rank の開催日別予測。

使い方（experiments ディレクトリで）:
  ../.venv/bin/python run_graded_cand.py 20270102
  ../.venv/bin/python run_graded_cand.py 2027-01-02 --features path/to/forward_features.csv.gz

出力:
  share_for_lambda/daily_<YYYYMMDD>/box_p4_graded.csv
    列: rid, race_no, umaban1, umaban2, umaban3, layer, model, train_end
    その日の重賞ごとに 2 行（model = P4_basebag+P3rank と NP_blend）。umaban1〜3 は予測順位の順。
    重賞が 0R なら見出しだけのファイル。
  experiments/outputs/forward_pred_graded_cand_<YYYYMMDD>.csv
    その日の全馬について、P4_basebag+P3rank のスコアと順位、構成モデルのスコア。

NP_blend の行は experiments/outputs/forward_pred_<YYYYMMDD>.csv（無ければ forward_predictions_all.csv のその日の行）の
重賞の上位3頭（rank 1〜3）から取る。
既存ファイルは上書きしない（同じ内容なら何もしない。違う内容なら別名 *_new_<時刻>.csv に書き、終了コード 3）。
特徴量は発走前情報のみ。対象日当日の結果は P3 特徴量の計算に使わない。
"""
from __future__ import annotations

import argparse
import pickle
import sys
import time
import warnings
from pathlib import Path

import numpy as np
import pandas as pd

warnings.filterwarnings("ignore")
ROOT = Path("/home/workdir/banma-v2-rebuild")
EXP = ROOT / "experiments"
sys.path.insert(0, str(EXP))
sys.path.insert(0, str(EXP / "frozen_candidate_graded"))
import __main__  # noqa: E402
import frozen_scoring as FS  # noqa: E402  （NP_P2_base_bag の固定モデル読み込みと __main__.PPNoP 登録を含む）
import graded_features as GF  # noqa: E402
from train_graded_cand import PPNoP  # noqa: E402,F401
from catboost import CatBoostClassifier, CatBoostRanker  # noqa: E402

__main__.PPNoP = PPNoP
GD = EXP / "frozen_candidate_graded"
OUT = EXP / "outputs"
SEEDS = [42, 7, 123, 2024, 99]
TRAIN_END = "2026-12-21"
COLS = ["rid", "race_no", "umaban1", "umaban2", "umaban3", "layer", "model", "train_end"]


def score_graded_model(name, df):
    with open(GD / f"{name}_preprocessor.pkl", "rb") as f:
        obj = pickle.load(f)
    d = df.copy()
    for c in FS.DROP + ["p_dfin_j"]:
        if c not in d.columns:
            d[c] = np.nan
    X = obj["pp"].transform(d).fillna(-999.0)
    assert list(X.columns) == obj["columns"], f"{name}: 列の並びが学習時と違います"
    acc = []
    for sd in SEEDS:
        m = CatBoostClassifier() if name == "NP_P2_base_bag" else CatBoostRanker()
        m.load_model(str(GD / f"{name}_seed{sd}.cbm"))
        s = m.predict_proba(X, thread_count=2)[:, 1] if name == "NP_P2_base_bag" else m.predict(X, thread_count=2)
        acc.append(pd.Series(s).groupby(d.rid.values).rank(pct=True).values)
    return np.mean(acc, axis=0)


def ranked(df, col):
    d = df.sort_values(["rid", col, "umaban"], ascending=[True, False, True]).copy()
    d["rank"] = d.groupby("rid").cumcount() + 1
    return d


def write_no_overwrite(path: Path, text: str):
    if path.exists():
        if path.read_text(encoding="utf-8-sig") == text.lstrip("\ufeff"):
            print("既存ファイルと同じ内容のため変更なし:", path)
            return path
        alt = path.with_name(f"{path.stem}_new_{time.strftime('%Y%m%d%H%M%S')}{path.suffix}")
        alt.write_text(text, encoding="utf-8-sig")
        print("既存ファイルと内容が違うため上書きせず別名に保存:", alt)
        return alt
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8-sig")
    print("保存:", path)
    return path


def np_blend_rows(ymd, iso, graded_rids):
    p = OUT / f"forward_pred_{ymd}.csv"
    if p.exists():
        n = pd.read_csv(p)
        src = p
    else:
        p = OUT / "forward_predictions_all.csv"
        n = pd.read_csv(p)
        n = n[n.date == iso]
        src = p
    n = n[n.rid.isin(graded_rids) & (n["rank"] <= 3)].sort_values(["rid", "rank"])
    rows = []
    for rid, g in n.groupby("rid", sort=True):
        u = [int(x) for x in g.umaban]
        if len(u) != 3:
            raise RuntimeError(f"{rid}: NP_blend の上位3頭が取れません（{src}）")
        rows.append(dict(rid=rid, umaban1=u[0], umaban2=u[1], umaban3=u[2]))
    missing = set(graded_rids) - set(n.rid)
    if missing:
        raise RuntimeError(f"NP_blend の予測が無い重賞: {sorted(missing)}（{src}）")
    return rows, src


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("date", help="開催日 YYYYMMDD または YYYY-MM-DD")
    ap.add_argument("--features", default=str(GF.FWD), help="前向き特徴量（既定: outputs/forward_features.csv.gz）")
    a = ap.parse_args()
    ymd = a.date.replace("-", "")
    iso = f"{ymd[:4]}-{ymd[4:6]}-{ymd[6:]}"
    target = pd.to_datetime(iso)

    fwd = pd.read_csv(a.features, dtype={"jockey": str, "prev_layer": str})
    fwd["jockey"] = fwd.jockey.fillna("__NA__")
    fwd["prev_layer"] = fwd.prev_layer.fillna("__NA__")
    fwd["date"] = pd.to_datetime(fwd["date"])
    if not (fwd.date == target).any():
        print(f"{iso} の前向き特徴量が {a.features} にありません。")
        sys.exit(2)
    df = GF.add_p3_forward(fwd, target)

    df["NP_P2_base_bag"] = score_graded_model("NP_P2_base_bag", df)
    df["NP_P3_rank_bag"] = score_graded_model("NP_P3_rank_bag", df)
    df["score"] = (pd.Series(df.NP_P2_base_bag).groupby(df.rid.values).rank(pct=True).values
                  + pd.Series(df.NP_P3_rank_bag).groupby(df.rid.values).rank(pct=True).values) / 2
    df["NP_blend"] = FS.blend_score(df)
    rk = ranked(df, "score")
    df = df.merge(rk[["rid", "umaban", "rank"]], on=["rid", "umaban"])

    allp = df.sort_values(["rid", "rank"])[["rid", "date", "race_no", "layer", "umaban", "horse", "jockey",
                                          "NP_P2_base_bag", "NP_P3_rank_bag", "score", "rank", "NP_blend"]].copy()
    allp["date"] = allp.date.dt.strftime("%Y-%m-%d")
    allp["model"] = "P4_basebag+P3rank"
    allp["train_end"] = TRAIN_END
    write_no_overwrite(OUT / f"forward_pred_graded_cand_{ymd}.csv", allp.to_csv(index=False))

    graded = df[df.layer == "重賞"]
    gr = sorted(graded.rid.unique())
    rows = []
    if gr:
        nb, src = np_blend_rows(ymd, iso, gr)
        nb = {r["rid"]: r for r in nb}
        print("NP_blend の参照元:", src)
        for rid in gr:
            g = ranked(graded[graded.rid == rid], "score")
            u = [int(x) for x in g.umaban[:3]]
            rno = int(g.race_no.iloc[0])
            rows.append(dict(rid=rid, race_no=rno, umaban1=u[0], umaban2=u[1], umaban3=u[2], layer="重賞",
                             model="P4_basebag+P3rank", train_end=TRAIN_END))
            b = nb[rid]
            rows.append(dict(rid=rid, race_no=rno, umaban1=b["umaban1"], umaban2=b["umaban2"], umaban3=b["umaban3"],
                             layer="重賞", model="NP_blend", train_end=TRAIN_END))
    out = pd.DataFrame(rows, columns=COLS)
    write_no_overwrite(ROOT / "share_for_lambda" / f"daily_{ymd}" / "box_p4_graded.csv", out.to_csv(index=False))
    print(f"{iso} 重賞 {len(gr)}R")
    if len(out):
        print(out.to_string(index=False))
    if gr:
        print(ranked(graded, "score")[["rid", "umaban", "horse", "NP_P2_base_bag", "NP_P3_rank_bag", "score", "rank", "NP_blend"]].to_string(index=False))


if __name__ == "__main__":
    main()
