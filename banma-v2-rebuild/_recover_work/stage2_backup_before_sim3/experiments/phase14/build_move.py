"""Phase14: クラス値と昇降級 cls_move を作る。出力 class_move.csv（rid, umaban, cls, cls_val, prev_cls, prev_cls_val, cls_move）"""
import re, unicodedata
import numpy as np, pandas as pd
C = pd.read_csv("race_class_raw.csv")
C.loc[C.rid == "20261123-R11", "cls"] = "オープン"  # 事前登録: レース名から「オープン」
BASE = {"オープン": 90, "選抜": 90, "A1": 80, "A2": 70, "B1": 60, "B2": 50, "B3": 40, "B4": 30, "C1": 20, "C2": 10,
        "3歳A": 80, "3歳B": 60, "3歳C": 40, "3歳D": 20, "2歳A": 80, "2歳B": 60, "2歳C": 40, "2歳D": 20,
        "2歳新馬": 20, "2歳選抜": 20, "2歳産地限定": 20}
def parse(s):
    if not isinstance(s, str) or not s.strip():
        return np.nan
    s = unicodedata.normalize("NFKC", s).strip().replace("混合", "")
    if "オープン" in s or "選抜" in s and not s.startswith("2歳"):
        m = re.search(r"-(\d+)$", s)
        return 90 - (0.1 * int(m.group(1)) if m else 0)
    m = re.match(r"^(2歳新馬|2歳選抜|2歳産地限定|[23]歳[ABCD]|[ABC][1-4]|C[12])(?:-(\d+))?$", s)
    if not m:
        return np.nan
    return BASE[m.group(1)] - (0.1 * int(m.group(2)) if m.group(2) else 0)
C["cls_val"] = C.cls.map(parse)
bad = C[C.cls.notna() & C.cls_val.isna()]
print("unparsed", bad.cls.unique().tolist(), len(bad))
T = pd.read_pickle("../phase6/feat_base_noext.pkl")
H = T[["rid", "umaban", "horse_key", "layer", "prev_rid", "date"]].copy()
cv = C.set_index("rid").cls_val
cn = C.set_index("rid").cls
H["cls"] = H.rid.map(cn); H["cls_val"] = H.rid.map(cv)
H["prev_cls"] = H.prev_rid.map(cn); H["prev_cls_val"] = H.prev_rid.map(cv)
H["cls_move"] = H.cls_val - H.prev_cls_val
for lay in ["≤3歳", "≥4歳平場", "重賞"]:
    x = H[H.layer == lay]
    print(lay, "rows", len(x), "cls missing", int(x.cls_val.isna().sum()), "move missing", int(x.cls_move.isna().sum()),
          "move<0", int((x.cls_move < 0).sum()), "move>0", int((x.cls_move > 0).sum()), "move==0", int((x.cls_move == 0).sum()))
H.to_csv("class_move.csv", index=False)
