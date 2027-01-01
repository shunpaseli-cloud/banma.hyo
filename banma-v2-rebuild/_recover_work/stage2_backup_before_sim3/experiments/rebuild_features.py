#!/usr/bin/env python3
"""Phase 5: 固定候補 P4_layer_rule の入力特徴量を生データから作り直す（前向き評価用）

定義は許可ファイルを作った元スクリプト（読み取りのみ参照）に合わせた:
- jockey_and_sled_affinity_20261228/part1_features.py : h_*, abs_*, rel_*, j_*, same_prev_jockey, 母集団事前平均
- comeback_horse_factors_20261228/build_features.py   : 前走系・通算系・帯系・opp_strength・派生
- zero_base_raw_features_20261228/build_features.py   : last5/career_fs_mean 等（2022年〜の統一履歴）、性別、相対列
- miss_deep_dive_20261228/build_dataset.py / build_dataset2.py : past_form、同日前レース水分・前開催日平均水分
- experiments/features.py / features_phase2.py        : レース内相対化・Phase 2 追加列

point-in-time: 馬・騎手・母集団の集計は「当該レース日より前の開催日」の出走のみ（同日の前レースは使わない）。
例外は元定義どおり: past_form と last5 系は馬単位の過去出走（馬は1日1走なので同日分は入らない）、
moist_prev_race_same_day は同日1つ前レースの水分（前向き期間は水分を使わないため欠損）。

前向き期間（12月28日〜1月2日）の扱い:
- 12月28日〜30日の着順・状態は data_ro/results_20261228_20261230.csv（後続レースの履歴としてのみ使用）。
- official_moisture_pct_postrace は使わない → 前向き期間のレースの水分・水分帯は欠損。
- 前走公式馬体重: 12月28日〜30日分は NAR 成績ページの公式馬体重（outputs/fwd_bw_20261228_30.csv）を
  「次走から見た前走馬体重」としてのみ使う。当該レースの特徴には使わない。
- 除外（status=excluded）の馬は発走前に公表されるため、そのレースの出走馬から外す。1月2日は取得時点の出走表のまま。
"""
from __future__ import annotations

import json
import re
import sys
from pathlib import Path

import warnings
import numpy as np
import pandas as pd
warnings.filterwarnings("ignore")

ROOT = Path("/home/workdir/banma-v2-rebuild")
EXP = ROOT / "experiments"
OUT = EXP / "outputs"
DATA = ROOT / "data_ro"
sys.path.insert(0, str(EXP))
V = Path("/home/workdir/banma-hyo/validations")
UNI = "/workspace/banma_card_horse_score_experiment/races_unified.json"
ALPHA = 5.0
K_POP = 20.0
FWD_START = "2026-12-28"
GRADED_NAMES = ["帯広記念", "天馬賞", "ヒロインズカップ", "翔雲賞", "黒ユリ賞", "チャンピオンカップ", "ポプラ賞", "イレネー記念",
                "ばんえい記念", "ばんえい十勝オッズパーク杯", "カーネーションカップ", "北斗賞", "柏林賞", "旭川記念", "ばんえい大賞典",
                "ばんえいグランプリ", "はまなす賞", "岩見沢記念", "銀河賞", "ナナカマド賞", "北見記念", "ばんえい菊花賞", "クインカップ",
                "ドリームエイジカップ", "ばんえいオークス", "ばんえいダービー", "ヤングチャンピオンシップ"]


def log(*a):
    print(*a, flush=True)


def is_graded(name: str) -> bool:
    name = str(name)
    if "まであと" in name:
        return False
    return bool(re.search(r"第[0-9０-９]+回", name)) and any(k in name for k in GRADED_NAMES)


def abbr_to_full(abbr, cands):
    pref = [c for c in cands if c.startswith(abbr)]
    if len(pref) == 1:
        return pref[0]

    def subseq(a, b):
        it = iter(b)
        return all(ch in it for ch in a)
    sub = [c for c in cands if c[0] == abbr[0] and subseq(abbr, c)]
    if len(sub) == 1:
        return sub[0]
    return None


def shr(s, c, prior, a):
    return (s + a * prior) / (c + a)


# ---------------------------------------------------------------- データ
def load_inputs():
    S = pd.read_pickle(V / "jockey_and_sled_affinity_20261228/_starts_features.pkl")
    Z = pd.read_pickle(V / "zero_base_raw_features_20261228/_zb_horses.pkl")[["rid", "umaban", "bw_today"]]
    hist = S[["rid", "date", "race_no", "horse_key", "horse", "umaban", "age", "finish", "status", "field", "moisture", "band",
              "layer_ja", "win", "top3", "fin_score", "sled", "jockey"]].copy()
    hist = hist.merge(Z, on=["rid", "umaban"], how="left", validate="1:1")
    # 12月21日（許可ファイル最終日）は bw_today が全欠損のため、NAR 成績ページの公式馬体重で補う（次走の前走馬体重としてのみ使用）
    b21 = pd.read_csv(OUT / "fwd_bw_20261221.csv")
    hist = hist.merge(b21[["rid", "umaban", "bw_official", "horse"]].rename(columns={"horse": "horse_b21"}), on=["rid", "umaban"], how="left")
    ok21 = hist.bw_official.notna() & hist.bw_today.isna() & (hist.horse_b21 == hist.horse)
    hist.loc[ok21, "bw_today"] = hist.loc[ok21, "bw_official"]
    log("12月21日 馬体重補完", int(ok21.sum()), "名前不一致", int((hist.bw_official.notna() & (hist.horse_b21 != hist.horse)).sum()))
    hist = hist.drop(columns=["bw_official", "horse_b21"])
    hist["race_no"] = hist.race_no.astype(int)
    hist["is_fwd"] = 0
    hist["sex_card"] = np.nan

    rc = pd.read_csv(DATA / "racecards_20261228_20270102.csv")
    res = pd.read_csv(DATA / "results_20261228_20261230.csv")
    bw = pd.read_csv(OUT / "fwd_bw_20261228_30.csv")
    f = rc.merge(res[["rid", "umaban", "finish", "status", "horse"]].rename(columns={"horse": "horse_res"}), on=["rid", "umaban"], how="left")
    assert (f.horse_res.isna() | (f.horse_res == f.horse)).all()
    f = f.merge(bw[["rid", "umaban", "bw_official"]], on=["rid", "umaban"], how="left")
    excluded = f[f.status == "excluded"][["rid", "umaban", "horse"]]
    f = f[f.status != "excluded"].copy()
    f["status"] = f.status.fillna("unknown")
    f.loc[f.status != "finished", "finish"] = np.nan
    f["field"] = f.groupby("rid").umaban.transform("size").astype(float)
    # 層: 重賞（名称）→ 最年少2・3歳なら ≤3歳 → それ以外 ≥4歳平場（2023〜2026年の基準層と全件一致する規則）
    minage = f.groupby("rid").age.transform("min")
    gr = f.race_name.map(is_graded)
    f["layer_ja"] = np.where(gr, "重賞", np.where(minage <= 3, "≤3歳", "≥4歳平場"))
    # 馬キー（名前→直近キー）
    name2key = S.sort_values("date").groupby("horse").horse_key.last().to_dict()
    f["horse_key"] = f.horse.map(name2key)
    n_new_horse = int(f.horse_key.isna().sum())
    f["horse_key"] = f.horse_key.fillna(f.horse)
    # 騎手（略称→正式名）
    cands = sorted(S[S.date >= "2025-01-01"].jockey.unique())
    jmap = {a: abbr_to_full(a, cands) for a in f.jockey_abbr.unique()}
    unmapped = [a for a, v in jmap.items() if v is None]
    f["jockey"] = f.jockey_abbr.map(jmap).fillna(f.jockey_abbr)
    f["win"] = (f.finish == 1).astype(float)
    f["top3"] = (f.finish <= 3).astype(float)
    f["fin_score"] = np.where(f.finish.notna(), (f.field - f.finish) / (f.field - 1), 0.0)
    f["moisture"] = np.nan       # 発走後の公式水分は使わない
    f["band"] = np.nan
    f["sled"] = f.sled_weight.astype(float)
    f["bw_today"] = f.bw_official   # 次走以降の「前走馬体重」としてのみ使う
    f["is_fwd"] = 1
    f["sex_card"] = f.sex
    fwd = f[["rid", "date", "race_no", "horse_key", "horse", "umaban", "age", "finish", "status", "field", "moisture", "band",
             "layer_ja", "win", "top3", "fin_score", "sled", "jockey", "bw_today", "is_fwd", "sex_card"]]
    D = pd.concat([hist, fwd], ignore_index=True)
    D = D.sort_values(["date", "race_no", "umaban"]).reset_index(drop=True)
    info = dict(fwd_rows=int(len(fwd)), excluded=excluded.to_dict("records"), new_horses=n_new_horse,
                jockey_map=jmap, unmapped_jockeys=unmapped, S=S)
    return D, rc, res, info


# ---------------------------------------------------------------- part1 相当
def part1(D, S):
    n = len(D)
    dates = D.date.values
    win = D.win.fillna(0).values.astype(float)
    top3 = D.top3.fillna(0).values.astype(float)
    fs = D.fin_score.fillna(0).values.astype(float)

    def abs_band(w):
        return 0 if w < 600 else 1 if w < 670 else 2 if w < 740 else 3
    D["abs_b"] = D.sled.map(abs_band)
    D["race_mean_sled"] = D.groupby("rid").sled.transform("mean")
    D["rel"] = D.sled - D.race_mean_sled
    s_tr = S[S.date <= "2025-12-31"]
    rel_tr = s_tr.sled - s_tr.groupby("rid").sled.transform("mean")
    Q = [float(rel_tr.quantile(q)) for q in (0.25, 0.5, 0.75)]
    D["rel_b"] = D.rel.map(lambda x: 0 if x < Q[0] else 1 if x < Q[1] else 2 if x < Q[2] else 3)
    absb = D.abs_b.values
    relb = D.rel_b.values
    sled = D.sled.values

    # 母集団の事前平均（当該日より前の全出走）
    pop = {}
    cum = dict(n=0, win=0.0, top3=0.0, fin=0.0)
    for d, g in D.groupby("date", sort=True).indices.items():
        for i in g:
            pop[i] = (cum["win"] / cum["n"], cum["top3"] / cum["n"], cum["fin"] / cum["n"]) if cum["n"] else (0.1, 0.3, 0.5)
        cum["n"] += len(g)
        cum["win"] += win[g].sum()
        cum["top3"] += top3[g].sum()
        cum["fin"] += fs[g].sum()
    POPW = np.array([pop[i][0] for i in range(n)])
    POPT = np.array([pop[i][1] for i in range(n)])
    POPF = np.array([pop[i][2] for i in range(n)])

    F = {}
    names = ["h_n", "h_win", "h_top3", "h_fin", "h_win_sh", "h_top3_sh", "h_fin_sh", "h_sled_mean_prior"]
    for pre in ["abs", "rel"]:
        names += [f"{pre}_n", f"{pre}_win", f"{pre}_top3", f"{pre}_fin", f"{pre}_top3_sh", f"{pre}_win_sh", f"{pre}_fin_sh",
                  f"{pre}_dtop3", f"{pre}_dwin", f"{pre}_dfin", f"{pre}_other_top3_sh"]
    for k in names + ["j_n", "j_win_sh", "j_top3_sh", "j_fin_sh", "same_prev_jockey"]:
        F[k] = np.full(n, np.nan)
    jk = D.jockey.values
    for h, idxs in D.groupby("horse_key").indices.items():
        idxs = sorted(idxs, key=lambda i: dates[i])
        hist = []
        for t, i in enumerate(idxs):
            prior = [x for x in hist if x[0] < dates[i]]
            hn = len(prior)
            F["h_n"][i] = hn
            if hn:
                hw = np.mean([x[3] for x in prior]); ht = np.mean([x[4] for x in prior]); hf = np.mean([x[5] for x in prior])
                F["h_win"][i] = hw; F["h_top3"][i] = ht; F["h_fin"][i] = hf
                F["h_sled_mean_prior"][i] = np.mean([x[6] for x in prior])
                F["same_prev_jockey"][i] = 1.0 if prior[-1][7] == jk[i] else 0.0
            else:
                hw = ht = hf = np.nan
            pw = shr(hw * hn if hn else 0, hn, POPW[i], K_POP)
            pt = shr(ht * hn if hn else 0, hn, POPT[i], K_POP)
            pf = shr(hf * hn if hn else 0, hn, POPF[i], K_POP)
            F["h_win_sh"][i] = pw; F["h_top3_sh"][i] = pt; F["h_fin_sh"][i] = pf
            for pre, bi, pos in (("abs", absb[i], 1), ("rel", relb[i], 2)):
                same = [x for x in prior if x[pos] == bi]
                oth = [x for x in prior if x[pos] != bi]
                c = len(same)
                F[f"{pre}_n"][i] = c
                sw = sum(x[3] for x in same); st = sum(x[4] for x in same); sf = sum(x[5] for x in same)
                if c:
                    F[f"{pre}_win"][i] = sw / c; F[f"{pre}_top3"][i] = st / c; F[f"{pre}_fin"][i] = sf / c
                t_sh = shr(st, c, pt, ALPHA); w_sh = shr(sw, c, pw, ALPHA); f_sh = shr(sf, c, pf, ALPHA)
                F[f"{pre}_top3_sh"][i] = t_sh; F[f"{pre}_win_sh"][i] = w_sh; F[f"{pre}_fin_sh"][i] = f_sh
                F[f"{pre}_dtop3"][i] = t_sh - pt; F[f"{pre}_dwin"][i] = w_sh - pw; F[f"{pre}_dfin"][i] = f_sh - pf
                co = len(oth)
                F[f"{pre}_other_top3_sh"][i] = shr(sum(x[4] for x in oth), co, pt, ALPHA) - pt
            hist.append((dates[i], absb[i], relb[i], win[i], top3[i], fs[i], sled[i], jk[i]))
    # 騎手: (騎手, 日付) 単位の累積で「前日まで」
    g = pd.DataFrame({"j": jk, "d": dates, "w": win, "t": top3, "f": fs, "c": 1.0}).groupby(["j", "d"], sort=True).sum()
    cs = g.groupby(level=0).cumsum() - g
    cs = cs.reindex(pd.MultiIndex.from_arrays([jk, dates]))
    c = cs.c.values
    F["j_n"] = c
    F["j_win_sh"] = shr(cs.w.values, c, POPW, K_POP)
    F["j_top3_sh"] = shr(cs.t.values, c, POPT, K_POP)
    F["j_fin_sh"] = shr(cs.f.values, c, POPF, K_POP)
    for k, v in F.items():
        D[k] = v
    return D, Q


# ---------------------------------------------------------------- comeback 相当
def comeback(D):
    D["fin_eff"] = np.where(D.finish.isna(), D.field + 1, D.finish)
    D["is_top3"] = ((D.finish.notna()) & (D.finish <= 3)).astype(int)
    D["is_win"] = ((D.finish.notna()) & (D.finish == 1)).astype(int)
    g = D.groupby("rid").h_top3_sh
    D["opp_strength"] = (g.transform("sum") - D.h_top3_sh) / (g.transform("size") - 1)
    D["rel_sled"] = D.sled - D.race_mean_sled
    n = len(D)
    cols = ["has_prev", "prev_finish", "prev_fin_eff", "prev_field", "prev_dnf", "prev_moisture", "prev_sled", "prev_rel_sled",
            "prev_j_top3_sh", "prev_opp_strength", "prev_bw_calc", "bw_before_prev", "days_since", "career_starts", "career_top3",
            "career_win", "career_mean_fin", "p25_n", "p25_top3", "p25_win", "p25_mean_fin", "p25_best_fin", "before_prev_n",
            "before_prev_top3", "band_n_prev", "band_top3_prev", "prev_days_since"]
    F = {c: np.full(n, np.nan) for c in cols}
    for c in ["prev_band", "prev_jockey", "prev_layer", "prev_rid"]:
        F[c] = np.array([None] * n, dtype=object)
    dates = D.date.values; rid = D.rid.values
    fin = D.finish.values; fineff = D.fin_eff.values; top3 = D.is_top3.values; win = D.is_win.values; field = D.field.values
    moist = D.moisture.values; band = D.band.values; sled = D.sled.values; rel = D.rel_sled.values
    jock = D.jockey.values; jt = D.j_top3_sh.values; opp = D.opp_strength.values; lay = D.layer_ja.values; bw = D.bw_today.values
    dt_ = pd.to_datetime(D.date).values
    for h, idxs in D.groupby("horse_key").indices.items():
        idxs = sorted(idxs, key=lambda i: (dates[i], rid[i]))
        for t, i in enumerate(idxs):
            prior = [q for q in idxs[:t] if dates[q] < dates[i]]
            F["career_starts"][i] = len(prior)
            if not prior:
                F["has_prev"][i] = 0
                continue
            F["has_prev"][i] = 1
            p = prior[-1]
            F["prev_rid"][i] = rid[p]
            F["prev_finish"][i] = fin[p]; F["prev_fin_eff"][i] = fineff[p]; F["prev_field"][i] = field[p]
            F["prev_dnf"][i] = 1.0 if np.isnan(fin[p]) else 0.0
            F["prev_moisture"][i] = moist[p]; F["prev_band"][i] = band[p]
            F["prev_sled"][i] = sled[p]; F["prev_rel_sled"][i] = rel[p]
            F["prev_jockey"][i] = jock[p]; F["prev_j_top3_sh"][i] = jt[p]
            F["prev_opp_strength"][i] = opp[p]; F["prev_layer"][i] = lay[p]
            F["prev_bw_calc"][i] = bw[p]
            if len(prior) >= 2:
                F["bw_before_prev"][i] = bw[prior[-2]]
                F["prev_days_since"][i] = (dt_[p] - dt_[prior[-2]]) / np.timedelta64(1, "D")
            F["days_since"][i] = (dt_[i] - dt_[p]) / np.timedelta64(1, "D")
            F["career_top3"][i] = np.mean(top3[prior]); F["career_win"][i] = np.mean(win[prior])
            F["career_mean_fin"][i] = np.mean(fineff[prior])
            bp = prior[:-1]
            F["before_prev_n"][i] = len(bp)
            if bp:
                F["before_prev_top3"][i] = np.mean(top3[bp])
            p25 = prior[-5:-1]
            F["p25_n"][i] = len(p25)
            if p25:
                F["p25_top3"][i] = np.mean(top3[p25]); F["p25_win"][i] = np.max(win[p25]); F["p25_mean_fin"][i] = np.mean(fineff[p25])
                F["p25_best_fin"][i] = np.min(fineff[p25])
            if isinstance(band[p], str):
                sp = [q for q in prior if band[q] == band[p]]
                F["band_n_prev"][i] = len(sp)
                if sp:
                    F["band_top3_prev"][i] = np.mean(top3[sp])
    for c, v in F.items():
        D[c] = v
    D["prev_bad"] = np.where(D.has_prev == 1, ((D.prev_dnf == 1) | (D.prev_finish >= 6)).astype(float), np.nan)
    D["prev_extreme_dry"] = (D.prev_band == "dry").astype(float)
    D["prev_extreme_heavy"] = (D.prev_band == "heavy").astype(float)
    D["prev_extreme"] = D.prev_band.isin(["dry", "heavy"]).astype(float)
    D["sled_diff"] = D.sled - D.prev_sled
    D["rel_sled_diff"] = D.rel_sled - D.prev_rel_sled
    D["opp_diff"] = D.opp_strength - D.prev_opp_strength
    D["jockey_change"] = np.where(D.has_prev == 1, (D.jockey != D.prev_jockey).astype(float), np.nan)
    D["jockey_upgrade"] = D.j_top3_sh - D.prev_j_top3_sh
    D["prev_bw"] = D.prev_bw_calc
    D["prev_bw_change"] = D.prev_bw_calc - D.bw_before_prev
    D["prev_finish_ratio"] = D.prev_fin_eff / D.prev_field
    D["layer_change"] = np.where(D.has_prev == 1, (D.layer_ja != D.prev_layer).astype(float), np.nan)
    return D


# ---------------------------------------------------------------- zero_base 相当（2022年〜の統一履歴）
def zero_base(D):
    U = json.load(open(UNI))
    rows = []
    for rc in U:
        hs = [h for h in rc["horses"] if h.get("starter", True)]
        nn = len(hs)
        for h in hs:
            rows.append(dict(rid=rc["rid"], umaban=int(h["no"]), hkey=h.get("key"), fin=h.get("finish"), status=h.get("status"), n=nn,
                             sled=h.get("w"), sex=h.get("sex")))
    A = pd.DataFrame(rows)
    late = D[~D.rid.isin(set(A.rid))][["rid", "umaban", "horse_key", "finish", "status", "field", "sled"]].rename(
        columns={"horse_key": "hkey", "finish": "fin", "field": "n"})
    late["sex"] = np.nan
    A = pd.concat([A, late], ignore_index=True).drop_duplicates(["rid", "umaban"])
    A["fin"] = pd.to_numeric(A.fin, errors="coerce")
    A["fin_raw"] = A.fin   # past_form は状態で絞らない（miss_deep_dive build_dataset2.py の定義）
    A.loc[~A.status.isin(["finished"]) | (A.fin < 1), "fin"] = np.nan
    A["fs"] = 1 - (A.fin - 1) / np.maximum(A.n - 1, 1)
    A = A.sort_values(["hkey", "rid"]).reset_index(drop=True)
    want = set(zip(D.rid, D.umaban))
    feat = {}
    for k, g in A.groupby("hkey", sort=False):
        rids = g.rid.values; fs = g.fs.values; fin = g.fin.values; sled = g.sled.values.astype(float); um = g.umaban.values
        fr = g.fin_raw.values.astype(float); nn_ = g.n.values.astype(float)
        okr = np.isfinite(fr) & (fr >= 1) & np.isfinite(nn_) & (nn_ >= 1)
        fsr = np.where(okr, 1 - (fr - 1) / np.maximum(nn_ - 1, 1), np.nan)
        for i in range(len(g)):
            if (rids[i], int(um[i])) not in want:
                continue
            pf = fs[:i]; pf = pf[np.isfinite(pf)]
            last5 = pf[-5:]; prev25 = pf[-5:-1]
            d = {}
            pr = fsr[:i]; pr = pr[np.isfinite(pr)]
            d["past_form"] = float(np.mean(pr)) if len(pr) else np.nan
            d["last5_n"] = len(last5)
            d["last5_fs_mean"] = np.mean(last5) if len(last5) else np.nan
            d["last5_fs_std"] = np.std(last5) if len(last5) >= 2 else np.nan
            d["prev25_fs_mean"] = np.mean(prev25) if len(prev25) else np.nan
            d["career_fs_mean"] = np.mean(pf) if len(pf) else np.nan
            d["career_n_hist"] = len(pf)
            st = 0
            for x in fin[:i][::-1]:
                if x == 1: st += 1
                else: break
            d["win_streak"] = st
            t3 = 0
            for x in fin[:i][::-1]:
                if np.isfinite(x) and x <= 3: t3 += 1
                else: break
            d["top3_streak"] = t3
            l10 = pf[-10:]
            d["win_rate_10"] = np.mean([1 if abs(x - 1) < 1e-9 else 0 for x in l10]) if len(l10) else np.nan
            s3 = sled[max(0, i - 3):i]; s3 = s3[np.isfinite(s3)]
            d["sled_last3_mean"] = np.mean(s3) if len(s3) else np.nan
            l3 = pf[-3:]
            d["form_slope"] = np.polyfit(np.arange(len(l3)), l3, 1)[0] if len(l3) >= 2 else np.nan
            feat[(rids[i], int(um[i]))] = d
    Fz = pd.DataFrame([dict(rid=r, umaban=u, **v) for (r, u), v in feat.items()])
    D = D.merge(Fz, on=["rid", "umaban"], how="left", validate="1:1")
    D = D.merge(A[["rid", "umaban", "sex"]], on=["rid", "umaban"], how="left")
    D["sex"] = np.where(D.is_fwd == 1, D.sex_card, D.sex)
    D = D.sort_values(["date", "race_no", "umaban"]).reset_index(drop=True)
    D["prev_fs"] = 1 - (D.prev_fin_eff - 1) / np.maximum(D.prev_field - 1, 1)
    D["no_prev"] = (D.has_prev != 1).astype(int)
    D["sled_change_vs_last3"] = D.sled - D.sled_last3_mean
    D["umaban_rel"] = D.umaban / D.field
    D["sex_male"] = (D.sex == "牡").astype(float); D.loc[D.sex.isna(), "sex_male"] = np.nan
    D["sex_gelding"] = (D.sex == "セン").astype(float); D.loc[D.sex.isna(), "sex_gelding"] = np.nan
    D["is_le3"] = (D.layer_ja == "≤3歳").astype(int)
    D["is_graded"] = (D.layer_ja == "重賞").astype(int)
    D["prev_bw_rel"] = D.prev_bw - D.groupby("rid").prev_bw.transform("mean")
    D["rel_sled_calc"] = D.sled - D.groupby("rid").sled.transform("mean")
    D["n_runners"] = D.groupby("rid").umaban.transform("size")
    D["rel_n"] = D["rel_n"]
    return D


# ---------------------------------------------------------------- 水分・Phase 2 追加・相対化
def finalize(D):
    import features as F
    import features_phase2 as F2
    R = D.groupby("rid").agg(date=("date", "first"), race_no=("race_no", "first"), moisture=("moisture", "first")).reset_index()
    R = R.sort_values(["date", "race_no"]).reset_index(drop=True)
    R["moist_prev_race_same_day"] = R.groupby("date").moisture.shift(1)
    dm = R.groupby("date").moisture.mean()
    ds = list(dm.index)
    prev = {ds[i]: dm.iloc[i - 1] for i in range(1, len(ds))}
    R["moist_prevday_mean"] = R.date.map(prev)
    D = D.merge(R[["rid", "moist_prev_race_same_day", "moist_prevday_mean"]], on="rid", how="left")
    # Phase 2 追加
    D["sled_vs_prior"] = D.sled - D.h_sled_mean_prior
    D["rentou"] = (D.days_since <= 7).astype(float).where(D.days_since.notna())
    D["layoff60"] = (D.days_since >= 60).astype(float).where(D.days_since.notna())
    D["second_after_layoff"] = (D.prev_days_since >= 60).astype(float).where(D.prev_days_since.notna())
    known = D.moist_prev_race_same_day.fillna(D.moist_prevday_mean)
    D["prev_moist_vs_prevrace"] = known - D.prev_moisture
    D["prev_moist_vs_prevday"] = D.moist_prevday_mean - D.prev_moisture
    D["opp_diff_le3"] = D.opp_diff * D.is_le3
    D["opp_diff_ge4"] = D.opp_diff * (1 - D.is_le3) * (1 - D.is_graded)
    # 棄却済みペア列（モデル入力からは除去される。前処理の列合わせ用に欠損で置く）
    for c in ["p_n", "pair_n", "p_top3_sh", "p_win_sh", "p_fin_sh", "p_dtop3_h", "p_dtop3_j", "p_dfin_j"]:
        D[c] = np.nan
    D = D.copy()
    D["layer"] = D.layer_ja
    D["year"] = D.date.str[:4].astype(int)
    D["month"] = D.date.str[5:7].astype(int)
    D["y_top3"] = (D.finish <= 3).astype(int)
    D["y_rel"] = D.finish.map({1.0: 3, 2.0: 2, 3.0: 1}).fillna(0).astype(int)
    D["sex_missing"] = D.sex_male.isna().astype(int)
    D["prev_bw_missing"] = D.prev_bw.isna().astype(int)
    g = D.groupby("rid")
    for c in F.REL_BASE:
        x = D[c].astype(float)
        mu = g[c].transform("mean"); sd = g[c].transform("std")
        D[c + "__z"] = (x - mu) / sd.replace(0, np.nan)
        D[c + "__rp"] = g[c].rank(pct=True, ascending=True)
        D[c + "__dm"] = x - mu
        D[c + "__gap"] = g[c].transform("max") - x
    for c in F2.NEW_REL_BASE:
        x = D[c].astype(float)
        mu = g[c].transform("mean"); sd = g[c].transform("std")
        D[c + "__z"] = (x - mu) / sd.replace(0, np.nan)
        D[c + "__rp"] = g[c].rank(pct=True, ascending=True)
    D["jockey"] = D.jockey.fillna("__NA__").astype(str)
    D["prev_layer"] = D.prev_layer.fillna("__NA__").astype(str)
    return D


def model_input_columns():
    import features as F
    meta = json.loads((EXP / "frozen_candidate/model_meta.json").read_text())
    drop = set(meta["dropped"])
    base = [c for c in F.BASE_FEATURES + F.REL_FEATURES if c not in drop]
    extra = meta["models"]["NP_P2_rank_feat_bag"]["extra"]
    return base, extra


def build_all():
    D, rc, res, info = load_inputs()
    log("rows", len(D), "fwd", info["fwd_rows"], "unmapped jockeys", info["unmapped_jockeys"], "excluded", info["excluded"])
    D, Q = part1(D, info["S"]); log("part1 done", Q)
    D = comeback(D); log("comeback done")
    D = zero_base(D); log("zero_base done")
    D = finalize(D); log("finalize done")
    return D, info


def compare_2026(D):
    import features_phase2 as F2
    ref = F2.load_phase2_table()
    ref = ref[(ref.date >= "2026-01-01") & (ref.date <= "2026-12-21") & ref.horse_key.notna()]
    base, extra = model_input_columns()
    cols = [c for c in dict.fromkeys(base + extra) if c not in ("rid", "umaban")]
    m = ref[["rid", "umaban", "jockey", "prev_layer"] + cols].merge(
        D[["rid", "umaban", "jockey", "prev_layer"] + cols], on=["rid", "umaban"], suffixes=("_ref", "_new"), validate="1:1")
    rows = []
    for c in cols + ["jockey", "prev_layer"]:
        a = m[c + "_ref"]; b = m[c + "_new"]
        both_na = a.isna() & b.isna()
        if c in ("jockey", "prev_layer"):
            eq = (a.astype(str) == b.astype(str))
            rows.append(dict(column=c, n=len(m), exact_match=float(eq.mean()), corr=np.nan, mae=np.nan,
                             na_ref=int(a.isna().sum()), na_new=int(b.isna().sum())))
            continue
        a = a.astype(float); b = b.astype(float)
        eq = both_na | np.isclose(a.fillna(-1e9), b.fillna(-1e9), atol=1e-6, rtol=0)
        ok = a.notna() & b.notna()
        corr = float(np.corrcoef(a[ok], b[ok])[0, 1]) if ok.sum() > 2 and a[ok].std() > 0 and b[ok].std() > 0 else (1.0 if eq.all() else np.nan)
        rows.append(dict(column=c, n=len(m), exact_match=float(eq.mean()), corr=corr, mae=float((a[ok] - b[ok]).abs().mean()) if ok.any() else np.nan,
                         na_ref=int(a.isna().sum()), na_new=int(b.isna().sum()),
                         model=("両方" if c in base else "着順モデルのみ")))
    out = pd.DataFrame(rows)
    out.to_csv(OUT / "rebuild_match.csv", index=False, encoding="utf-8-sig", float_format="%.6f")
    return out


def main():
    D, info = build_all()
    base, extra = model_input_columns()
    keep = ["rid", "date", "race_no", "umaban", "horse", "horse_key", "layer", "jockey", "prev_layer", "finish", "status",
            "y_top3", "y_rel", "is_fwd"] + base + extra + ["p_n", "pair_n", "p_top3_sh", "p_win_sh", "p_fin_sh", "p_dtop3_h", "p_dtop3_j"]
    keep = list(dict.fromkeys(keep))
    D[(D.date >= "2026-01-01") & (D.is_fwd == 0)][keep].to_pickle(OUT / "rebuild_2026.pkl")
    fwd = D[D.is_fwd == 1][keep].copy()
    # 前走公式馬体重の欠損（前走があるのに馬体重が無い）
    miss_bw = fwd[(fwd.has_prev == 1) & fwd.prev_bw.isna()]
    fwd.to_csv(OUT / "forward_features.csv.gz", index=False, compression="gzip")
    mt = compare_2026(D)
    stats = dict(
        fwd_rows=int(len(fwd)), fwd_races=int(fwd.rid.nunique()),
        fwd_by_date={k: int(v) for k, v in fwd.groupby("date").size().items()},
        prev_bw_missing_with_prev=int(len(miss_bw)), prev_bw_missing_rows=miss_bw[["rid", "umaban", "horse"]].to_dict("records"),
        no_prev=int((fwd.has_prev != 1).sum()),
        moisture_missing={c: int(fwd[c].isna().sum()) for c in ["prev_moisture", "moist_prev_race_same_day", "moist_prevday_mean",
                                                                 "prev_moist_vs_prevrace", "band_n_prev"]},
        excluded=info["excluded"], unmapped_jockeys=info["unmapped_jockeys"],
        jockey_map={k: v for k, v in info["jockey_map"].items() if k != v},
        match_summary=dict(n_cols=int(len(mt)), exact_ge_0999=int((mt.exact_match >= 0.999).sum()),
                           corr_ge_099=int(((mt["corr"] >= 0.99) | (mt.exact_match >= 0.999)).sum())),
    )
    (OUT / "forward_features_meta.json").write_text(json.dumps(stats, ensure_ascii=False, indent=1, default=str))
    log(json.dumps({k: v for k, v in stats.items() if k not in ("prev_bw_missing_rows", "jockey_map")}, ensure_ascii=False, default=str))
    bad = mt[(mt.exact_match < 0.999)].sort_values("exact_match")
    log(bad.to_string())


if __name__ == "__main__":
    main()
