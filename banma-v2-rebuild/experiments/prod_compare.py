"""本番 H_prev_all3 の前向きスコア（data_ro/prod_scores_*/）を読み、同じ判定で採点する補助。
フォルダが無い・読めない場合は None を返す（本番比較なし）。
対応する形式:
- レース単位: rid と box（'a-b-c'）の列
- 馬単位: rid, umaban, score（任意で mem）。score 降順上位3頭、mem 馬が外なら3番手と入れ替え（eval_harness.benchmark_box_from_scores と同じ）
"""
from __future__ import annotations
from pathlib import Path
import pandas as pd
import eval_harness as E

DATA = Path("/home/workdir/banma-v2-rebuild/data_ro")


def find_dirs():
    return sorted(p for p in DATA.glob("prod_scores_*") if p.is_dir())


def load_prod_boxes():
    dirs = find_dirs()
    if not dirs:
        return None, []
    boxes, notes = [], []
    for d in dirs:
        for f in sorted(d.iterdir()):
            if f.suffix in (".md", ".txt", ".json") and f.stat().st_size < 200000:
                notes.append((str(f), f.read_text(errors="ignore")))
            if not (f.name.endswith(".csv") or f.name.endswith(".csv.gz")):
                continue
            t = pd.read_csv(f)
            if "race_id" in t.columns and "rid" not in t.columns:
                t = t.rename(columns={"race_id": "rid"})
            cols = set(t.columns)
            if {"rid", "box"} <= cols and ("umaban" not in cols or t.groupby("rid").size().max() == 1):
                boxes.append(t.groupby("rid").box.first().astype(str).reset_index())
            elif {"rid", "umaban", "score"} <= cols:
                if "mem" not in cols:
                    t["mem"] = False
                t["mem"] = t["mem"].fillna(False).astype(bool)
                boxes.append(E.benchmark_box_from_scores(t).reset_index().rename(columns={"index": "rid"}))
    if not boxes:
        return None, notes
    b = pd.concat(boxes, ignore_index=True).drop_duplicates("rid", keep="last")
    return b, notes
