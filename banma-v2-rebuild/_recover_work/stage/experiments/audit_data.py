"""Phase 1 Step 1: データ監査・リーク検査
参照は許可された6ファイルのみ（読み取り専用）。出力は /home/workdir/banma-v2-rebuild/ 配下のみ。
"""
import ast
import json
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path("/home/workdir/banma-v2-rebuild")
OUT = ROOT / "experiments" / "outputs"
REP = ROOT / "reports"
BASE = Path("/home/workdir/banma-hyo/validations")
FILES = {
    "baseline_race": BASE / "one_hit_vs_zero_hit_20261228/_baseline_race.csv",
    "baseline_horse_scores": BASE / "one_hit_vs_zero_hit_20261228/_baseline_horse_scores.csv",
    "race_features": BASE / "miss_deep_dive_20261228/_race_features.pkl",
    "horses": BASE / "miss_deep_dive_20261228/_horses.pkl",
    "starts_features": BASE / "jockey_and_sled_affinity_20261228/_starts_features.pkl",
    "zb_horses": BASE / "zero_base_raw_features_20261228/_zb_horses.pkl",
}


def load(p):
    return pd.read_csv(p) if str(p).endswith(".csv") else pd.read_pickle(p)


D = {k: load(p) for k, p in FILES.items()}
info = {}
for k, d in D.items():
    rec = {"path": str(FILES[k]), "rows": int(d.shape[0]), "cols": int(d.shape[1]),
           "columns": [str(c) for c in d.columns]}
    if "date" in d:
        rec["date_min"], rec["date_max"] = str(d.date.min()), str(d.date.max())
        rec["n_days"] = int(d.date.nunique())
    if "rid" in d:
        rec["n_races"] = int(d.rid.nunique())
    if {"rid", "umaban"} <= set(d.columns):
        rec["dup_rid_umaban"] = int(d.duplicated(["rid", "umaban"]).sum())
    rec["missing_rate"] = {str(c): round(float(d[c].isna().mean()), 4) for c in d.columns}
    info[k] = rec

# ---------- 結合整合性 ----------
joins = {}
br, bh = D["baseline_race"], D["baseline_horse_scores"]
joins["baseline_race rid == baseline_horse_scores rid"] = set(br.rid) == set(bh.rid)
H, Z, S, RF = D["horses"], D["zb_horses"], D["starts_features"], D["race_features"]
kH = set(zip(H.rid, H.umaban)); kZ = set(zip(Z.rid, Z.umaban)); kS = set(zip(S.rid, S.umaban)); kb = set(zip(bh.rid, bh.umaban))
joins["baseline_horse_scores keys == horses keys"] = kb == kH
joins["zb_horses ⊂ horses"] = kZ <= kH
joins["starts_features keys == zb_horses keys"] = kS == kZ
joins["horses にあって zb にない行"] = sorted([list(map(lambda x: x.item() if hasattr(x, "item") else x, t)) for t in (kH - kZ)])
joins["race_features rid == baseline_race rid"] = set(RF.rid) == set(br.rid)
mm = bh.merge(H[["rid", "umaban", "score", "finish"]], on=["rid", "umaban"], suffixes=("_b", "_h"))
joins["score一致率(baseline vs horses)"] = float(np.isclose(mm.score_b, mm.score_h).mean())
joins["finish一致率(baseline vs horses)"] = float(np.isclose(mm.finish_b.fillna(-1), mm.finish_h.fillna(-1)).mean())
mz = Z.merge(H, on=["rid", "umaban"], suffixes=("_z", "_h"))
diffs = []
for c in [c for c in Z.columns if c in H.columns and c not in ("rid", "umaban")]:
    a, b = mz[c + "_z"], mz[c + "_h"]
    if a.dtype.kind in "fiub" and b.dtype.kind in "fiub":
        eq = float(np.isclose(a.astype(float), b.astype(float), equal_nan=True).mean())
    else:
        eq = float(((a.astype(str) == b.astype(str)) | (a.isna() & b.isna())).mean())
    if eq < 1:
        diffs.append((c, round(eq, 5)))
joins["zb と horses の共通列で不一致がある列"] = diffs
lay = br.set_index("rid").layer
joins["layer一致(baseline_race vs zb)"] = float((Z.rid.map(lay) == Z.layer).mean())

# ---------- point-in-time サンプル検証 ----------
pit = {}
Zs = Z.sort_values(["horse_key", "date", "race_no"]).reset_index(drop=True).copy()
Zs["t3"] = (Zs.finish <= 3).astype(float).where(Zs.finish.notna(), 0.0)
Zs["prior_cnt"] = Zs.groupby("horse_key").cumcount()
pit["h_n == データ内の当該馬の過去出走数"] = float((Zs.h_n == Zs.prior_cnt).mean())
pit["career_starts == データ内の当該馬の過去出走数"] = float((Zs.career_starts == Zs.prior_cnt).mean())
prior_t3 = Zs.groupby("horse_key").t3.transform(lambda s: s.shift(1).expanding().mean())
incl_t3 = Zs.groupby("horse_key").t3.transform(lambda s: s.expanding().mean())
pit["h_top3 と『前走まで』の複勝率の平均絶対差"] = float((Zs.h_top3 - prior_t3).abs().mean())
pit["h_top3 と『当該レース含む』の複勝率の平均絶対差"] = float((Zs.h_top3 - incl_t3).abs().mean())
Zs["bw_prev_shift"] = Zs.groupby("horse_key").bw_today.shift(1)
Zs["bw_prev2_shift"] = Zs.groupby("horse_key").bw_today.shift(2)
Zs["rid_prev_shift"] = Zs.groupby("horse_key").rid.shift(1)
ok = Zs[Zs.has_prev == 1]
pit["prev_rid == 同一馬の直前出走rid"] = float((ok.prev_rid == ok.rid_prev_shift).mean())
pit["prev_date < date（前走が必ず過去）"] = float((pd.to_datetime(ok.prev_date) < pd.to_datetime(ok.date)).mean())
pit["prev_bw == 前走時の計量馬体重(bw_today)"] = float(np.isclose(ok.prev_bw.fillna(-1), ok.bw_prev_shift.fillna(-1)).mean())
pit["prev_bw == 当日計量馬体重(bw_today)（偶然一致含む）"] = float(np.isclose(ok.prev_bw.fillna(-1), ok.bw_today.fillna(-1)).mean())
pit["bw_before_prev == 前々走時の計量馬体重"] = float(np.isclose(Zs.bw_before_prev.fillna(-1), Zs.bw_prev2_shift.fillna(-1)).mean())
pit["prev_bw_change == prev_bw − bw_before_prev"] = float(np.isclose((Zs.prev_bw - Zs.bw_before_prev).fillna(-9), Zs.prev_bw_change.fillna(-9)).mean())
# フォーム系
Sm = S[["rid", "umaban", "fin_score"]]
Zs = Zs.merge(Sm, on=["rid", "umaban"], how="left").sort_values(["horse_key", "date", "race_no"])
g = Zs.groupby("horse_key").fin_score
pl5 = g.transform(lambda s: s.shift(1).rolling(5, min_periods=1).mean())
il5 = g.transform(lambda s: s.rolling(5, min_periods=1).mean())
pit["last5_fs_mean と前走まで直近5走fin_score平均の相関"] = float(Zs.last5_fs_mean.corr(pl5))
pit["last5_fs_mean と当該レース含む直近5走平均の相関"] = float(Zs.last5_fs_mean.corr(il5))
Zs["fs_shift"] = g.shift(1)
pit["prev_fs と前走fin_scoreの相関"] = float(Zs.prev_fs.corr(Zs.fs_shift))
# 騎手累積：同日より前のみ
Zj = Z.sort_values(["jockey", "date", "race_no"]).copy()
tmp = Zj.groupby(["jockey", "date"]).size().rename("n").reset_index()
tmp["cum_before"] = tmp.groupby("jockey").n.cumsum() - tmp.n
Zj = Zj.merge(tmp[["jockey", "date", "cum_before"]], on=["jockey", "date"], how="left")
pit["j_n == 騎手の『当日より前』の騎乗数（同日先行レースも除外）"] = float((Zj.j_n == Zj.cum_before).mean())
# 相手関係
Zo = Z.copy()
Zo["s"] = Zo.groupby("rid").h_top3_sh.transform("sum")
Zo["n"] = Zo.groupby("rid").h_top3_sh.transform("count")
Zo["others"] = (Zo.s - Zo.h_top3_sh) / (Zo.n - 1)
pit["opp_strength == 同レース他馬の h_top3_sh 平均"] = float(np.isclose(Zo.opp_strength, Zo.others).mean())
Zos = Zo.sort_values(["horse_key", "date", "race_no"])
pit["prev_opp_strength == 前走の opp_strength"] = float(np.isclose(Zos.prev_opp_strength.fillna(-9), Zos.groupby("horse_key").opp_strength.shift(1).fillna(-9)).mean())
# 馬場帯
pit["moist_diff == 当該レース水分 − 前走水分"] = float(np.isclose((Z.moisture - Z.prev_moisture).fillna(-9), Z.moist_diff.fillna(-9)).mean())
RFs = RF.sort_values(["date", "race_no"]).copy()
RFs["prev_same"] = RFs.groupby("date").moisture.shift(1)
m = RFs.moist_prev_race_same_day.notna()
pit["moist_prev_race_same_day == 同日1つ前のレースの水分"] = float((RFs.loc[m, "moist_prev_race_same_day"] == RFs.loc[m, "prev_same"]).mean())
dm = RFs.groupby("date").moisture.mean()
RFs["pdm"] = RFs.date.map(dm.shift(1))
m2 = RFs.moist_prevday_mean.notna()
pit["moist_prevday_mean == 前開催日の平均水分"] = float(np.isclose(RFs.loc[m2, "moist_prevday_mean"], RFs.loc[m2, "pdm"]).mean())
pit["当該レース水分と前レース(同日)水分の相関"] = float(RFs.moisture.corr(RFs.moist_prev_race_same_day))
moist_missing = RF.groupby("year").moisture.apply(lambda s: int(s.isna().sum())).to_dict()
moist_src = S.drop_duplicates("rid").moist_src.str.replace(r"HTML .*", "HTML", regex=True).value_counts().to_dict()

# 初出走（データ内）馬のサンプル
deb = Zs[Zs.career_starts == 0]
pit["データ内初出走の行数"] = int(len(deb))
pit["データ内初出走で h_n==0 の割合"] = float((deb.h_n == 0).mean())
pit["データ内初出走で prev_bw 欠損の割合"] = float(deb.prev_bw.isna().mean())
pit["2023年初出走のうち2022年以前の履歴(last5_n>0)を持つ行数"] = int(((deb.date.str[:4] == "2023") & (deb.last5_n > 0)).sum())

sample_cols = ["date", "rid", "umaban", "finish", "h_n", "career_starts", "prev_rid", "prev_finish", "prev_bw", "bw_today", "bw_before_prev", "j_n", "last5_fs_mean"]
hk = Zs.horse_key.value_counts().index[3]
sample_hist = Zs[Zs.horse_key == hk][sample_cols].head(12)
sample_deb = deb[sample_cols].head(6)

# 欠損・特殊行
special = {}
special["finish欠損(baseline_horse_scores)"] = int(bh.finish.isna().sum())
st = bh.merge(H[["rid", "umaban", "status"]], on=["rid", "umaban"], how="left")
special["finish欠損の内訳(status)"] = {str(k): int(v) for k, v in st[st.finish.isna()].status.fillna("情報なし(馬名等も欠損)").value_counts().items()}
special["zbに存在しない5行がbaseline BOXに入った件数"] = int(sum(
    str(int(u)) in br.set_index("rid").loc[r, "box"].split("-") for r, u in (kH - kZ) for _ in [0]
    for uu in [u]))
special["prev_margin_sec 非欠損数"] = int(Z.prev_margin_sec.notna().sum())
special["sex 欠損"] = int(Z.sex.isna().sum())
special["prev_bw 欠損率"] = round(float(Z.prev_bw.isna().mean()), 4)
special["moisture 欠損(レース数) 年別"] = {str(k): v for k, v in moist_missing.items()}

# ---------- カラム分類 ----------
FORBID_EXACT = {
    "score": "現行本番 H_prev_all3 スコア", "model_rank": "現行本番順位", "rank": "現行本番順位", "sd_race": "現行本番スコアのレース内標準偏差",
    "mem": "現行本番オーバーレイ(mem)", "mem_s": "現行本番オーバーレイ(mem)", "in_box": "現行本番BOX所属", "lowj": "現行本番オーバーレイ関連フラグ",
    "finish": "発走後情報(着順)", "status": "発走後情報(競走中止・失格等)", "top3": "発走後情報", "win": "発走後情報", "is_top3": "発走後情報",
    "is_win": "発走後情報", "fin_eff": "発走後情報(着順)", "placed": "発走後情報(本番BOXとの関係)", "cat": "発走後情報(本番結果分類)",
    "trifecta_pay": "発走後情報(払戻)", "tri_yen": "発走後情報(払戻)", "finished": "発走後情報", "fin_score": "発走後情報(当該レース着順スコア)",
    "bucket3": "当該レース由来の区分(結果系の可能性)",
    "bw_today": "当日計量馬体重", "bw_today_ref": "当日計量馬体重",
    "archetype": "発走後の外れ分析類型(本番順位＋結果)", "archetype_code": "発走後の外れ分析類型(本番順位＋結果)",
    "hit": "発走後情報(本番的中)", "pay": "発走後情報(払戻)", "zero": "発走後情報", "pays": "発走後情報(払戻)", "top3set": "発走後情報(上位3頭)",
    "box": "現行本番BOX", "deadheat": "発走後情報(同着)", "k_placed": "発走後情報", "n_placed": "発走後情報", "k": "発走後情報",
    "modeled": "本番モデル適用フラグ", "prod_reco": "本番推奨フラグ",
}
CAUTION_EXACT = {
    "moisture": "当該レースの馬場水分。出典は『NAR公式 status=final』等で、発走前公表値か確定後の値か本データだけでは確認できないため保守的に除外",
    "band": "当該レース水分から決まる馬場帯のため除外",
    "moist_diff": "当該レース水分 − 前走水分（当該レース水分に依存）", "moist_absdiff": "当該レース水分に依存",
    "band_changed": "当該レースの馬場帯に依存", "band_fit_diff": "当該レースの馬場帯での過去成績差に依存",
    "band_n_cur": "当該レースの馬場帯での過去出走数（履歴自体は過去だが帯の選択が当該水分依存）", "band_top3_cur": "同上",
    "moist_absdiff_race": "当該レース水分に依存", "moist_jump_intraday": "当該レース水分 − 同日前レース水分", "moist_jump_prevday": "当該レース水分 − 前開催日平均",
    "abs_b": "当該レース水分帯に依存", "abs_side": "当該レース水分帯に依存",
}
SAFE_RACE_MOIST = {"moist_prev_race_same_day": "同日1つ前のレースの水分（発走前既知）", "moist_prevday_mean": "前開催日の平均水分（発走前既知）"}


def classify(col, fname):
    c = str(col)
    base = c[:-4] if c.endswith("__rp") else (c[:-3] if c.endswith("__z") else c)
    suffix = "（レース内相対化）" if base != c else ""
    if base in FORBID_EXACT:
        return "禁止", FORBID_EXACT[base] + suffix
    if base in CAUTION_EXACT:
        return "要注意", CAUTION_EXACT[base] + suffix
    if base.startswith("box_") or base.startswith("axis_") or base in ("sd", "entropy", "top3_mass", "race_mem", "box_placed_n", "box_failed_n", "out_prevbad_n") or base.startswith("gap") or base == "top3_vs_rest_sd":
        if base in ("box_placed_n", "box_failed_n"):
            return "禁止", "本番BOXと結果の関係（発走後）"
        return "禁止", "現行本番スコア/BOXに依存するレース特徴"
    if base.startswith("p_") and base in ("p_train2325", "p_learn2324", "p_val2025", "p_test2026", "p_check"):
        return "禁止", "期間フラグ（評価用。特徴量には不要）"
    if base in SAFE_RACE_MOIST:
        return "安全", SAFE_RACE_MOIST[base]
    if base in ("rid", "date", "race_id", "horse_key", "horse", "horse_oh", "hkey", "hkey2", "horse_r", "prev_rid", "prev_date", "keys", "layer_ja"):
        return "安全", "キー・識別子（結合/並び順用。特徴量には直接使わない）"
    if base in ("period", "split", "src", "moist_src", "year", "month"):
        return "安全", "メタ情報（特徴量には使わない）"
    if base == "prev_margin_sec":
        return "要注意", "全欠損のため使用不可"
    return "安全", "発走前既知（出走表情報・前走までの履歴・騎手/ペア過去成績）" + suffix


cls_rows = []
for fname, d in D.items():
    for c in d.columns:
        k, why = classify(c, fname)
        cls_rows.append({"file": fname, "column": str(c), "分類": k, "理由": why, "欠損率": round(float(d[c].isna().mean()), 4), "dtype": str(d[c].dtype)})
cls = pd.DataFrame(cls_rows)
OUT.mkdir(parents=True, exist_ok=True)
cls.to_csv(OUT / "audit_column_classification.csv", index=False)

adopted = json.loads((OUT / "adopted_features.json").read_text()) if (OUT / "adopted_features.json").exists() else None

res = {"files": info, "joins": joins, "pit": pit, "special": special, "moist_src": {str(k): int(v) for k, v in moist_src.items()},
       "classification_counts": {f: cls[cls.file == f]["分類"].value_counts().to_dict() for f in D}}
(OUT / "audit_results.json").write_text(json.dumps(res, ensure_ascii=False, indent=2, default=str))
sample_hist.to_csv(OUT / "audit_sample_history.csv", index=False)
sample_deb.to_csv(OUT / "audit_sample_debut.csv", index=False)
print(json.dumps({"joins": joins, "pit": pit, "special": special, "counts": res["classification_counts"], "moist_src": res["moist_src"]}, ensure_ascii=False, indent=1, default=str))
for k, v in info.items():
    print(k, v["rows"], v["cols"], v.get("date_min"), v.get("date_max"), v.get("n_races"))
