#!/usr/bin/env python3
"""Phase 6: 2019〜2022年の走歴を加えて、rebuild_features.py と同じ定義で特徴量を作る。
出力（すべて新規）: experiments/phase6/ 配下
- hist_starts_2019_2022.csv : 追加した出走（出走馬のみ）
- feat_base_noext.pkl       : 履歴を延ばさない作り直し（2023年〜、再現確認用）
- feat_ext_hist.pkl         : 履歴だけ延長（2019年〜の履歴、対象行は2019年〜2026年）
"""
import sys, json, glob, re, warnings
from pathlib import Path
import numpy as np, pandas as pd
warnings.filterwarnings("ignore")
ROOT = Path("/home/workdir/banma-v2-rebuild")
EXP = ROOT / "experiments"
P6 = EXP / "phase6"
sys.path.insert(0, str(EXP))
import rebuild_features as RF

def log(*a): print(*a, flush=True)

J_LIST = ['中原蓮','中山直樹','中村太陽','今井千尋','吉田理人','大友一馬','大橋優貴','小畑盛也','小野隆','尾ケ瀬雄士','島津新','村上章','松本秀克','林康文',
          '渡来心路','竹ケ原茉耶','臼杵龍美','船山蔵人','菅原響希','菊池一樹','藤本匠','藤野俊一','藤野俊','西将太','西謙一','赤塚健仁','金田利貴',
          '鈴木恵介','長澤幸太','阿部優哉','阿部武臣','松田道明','舘澤直央','工藤篤']

def band_of(x):
    return np.nan if pd.isna(x) else "dry" if x < 1.5 else "mid" if x < 1.8 else "wet" if x < 3.0 else "heavy"

def build_hist_2019_2021(birth):
    H = pd.read_csv(ROOT / "data_scraped/history_2019_2021.csv", low_memory=False)
    H = H[H.race_status == "held"].copy()
    # 性別: センが半角 ｾﾝ のため既存読み取りで欠損 → 補完表（全てセン）
    sx = pd.read_csv(P6 / "hist_sex_missing_fix_2019_2021_v3.csv")
    H = H.merge(sx[["rid", "umaban", "sex_fix"]], on=["rid", "umaban"], how="left")
    H["sex"] = H.sex.fillna("セン")   # 欠損1,152件は全てPDF上 ｾﾝ（目視・文字列確認済み）
    # 騎手
    J = pd.read_csv(P6 / "hist_pdf_extra_horses_2019_2021_v2.csv", dtype=str).fillna("")
    def find(s):
        hits = [j for j in J_LIST if j in s]
        hits = [j for j in hits if not any(j != k and j in k for k in hits)]
        return hits[0] if len(hits) == 1 else None
    J["jockey"] = J.jockey_raw.map(find)
    J["umaban"] = J.umaban.astype(int)
    H = H.merge(J[["rid", "umaban", "jockey"]], on=["rid", "umaban"], how="left", validate="1:1")
    # 事故欄: 取消・除外は出走していない
    O = pd.read_csv(P6 / "hist_incidents_matched_2019_2021.csv")
    kind = {(r.rid, int(r.umaban)): r.kind for r in O.itertuples()}
    extra_excl = {("20200525-R04", 1), ("20201003-R03", 2), ("20201003-R03", 4), ("20201109-R03", 3), ("20201220-R03", 6)}  # 除外（事故欄の文が途中で切れて抽出漏れ）
    dq_extra = {("20190805-R08", 7)}  # シンドラー: 規定により失格（2位入線）
    H["kind"] = [kind.get((a, int(b))) for a, b in zip(H.rid, H.umaban)]
    excl = H.kind.isin(["取消", "除外"]) | H.status.eq("no_finish_no_weight") | pd.Series([(a, int(b)) in extra_excl for a, b in zip(H.rid, H.umaban)], index=H.index)
    n_excl = int(excl.sum())
    H = H[~excl].copy()
    H["status2"] = np.where(H.status == "finished", "finished", np.where(H.kind == "失格", "disqualified", "did_not_finish"))
    H.loc[[(a, int(b)) in dq_extra for a, b in zip(H.rid, H.umaban)], "status2"] = "disqualified"
    H.loc[H.status2 != "finished", "finish"] = np.nan
    H["finish"] = pd.to_numeric(H.finish, errors="coerce")
    # レース名
    RN = pd.read_csv(P6 / "hist_race_names_fixed_2019_2021.csv").fillna("")
    H = H.merge(RN[["rid", "race_name"]], on="rid", how="left")
    H["birth"] = H.horse.map(birth)
    miss_b = H.birth.isna()
    H.loc[miss_b, "birth"] = (H.loc[miss_b, "date"].str[:4].astype(int) - H.loc[miss_b, "age"].astype(int)).astype(str)
    H["horse_key"] = H.horse + "|" + H.birth.astype(str)
    out = pd.DataFrame(dict(rid=H.rid, date=H.date, race_no=H.race_no.astype(int), horse_key=H.horse_key, horse=H.horse,
                            umaban=H.umaban.astype(int), age=H.age.astype(int), finish=H.finish, status=H.status2,
                            moisture=H.moisture_pct_postrace.astype(float), sled=H.sled_weight.astype(float), jockey=H.jockey,
                            bw_today=H.body_weight.astype(float), sex=H.sex, race_name=H.race_name.fillna("")))
    info = dict(excluded_nonstarters=n_excl, jockey_missing=int(out.jockey.isna().sum()), rows=len(out), races=out.rid.nunique())
    return out, info

def build_2022(birth):
    U = json.load(open(RF.UNI))
    rows = []
    for rc in U:
        if rc["date"][:4] != "2022":
            continue
        for h in rc["horses"]:
            if not h.get("starter", True):
                continue
            rows.append(dict(rid=rc["rid"], date=rc["date"], race_no=int(rc["rid"][-2:]), horse_key=h["key"], horse=h["key"].split("|")[0],
                             umaban=int(h["no"]), age=int(h["age"]), finish=h.get("finish"), status=h.get("status"),
                             sled=float(h["w"]), jockey_abbr=h.get("jockey"), sex=h.get("sex"), race_name=rc["name"]))
    D = pd.DataFrame(rows)
    D["finish"] = pd.to_numeric(D.finish, errors="coerce")
    D.loc[D.status != "finished", "finish"] = np.nan
    D["sex"] = D.sex.replace({"セ": "セン"})
    S = pd.read_pickle(RF.V / "jockey_and_sled_affinity_20261228/_starts_features.pkl")
    full = sorted(set(S.jockey) | {"松田道明", "舘澤直央", "工藤篤"})
    def mp(a):
        if a == "竹ケ茉":
            return "竹ケ原茉耶"
        c = [f for f in full if f.startswith(a)]
        return c[0] if len(c) == 1 else None
    D["jockey"] = D.jockey_abbr.map(mp)
    hl, rl = [], []
    for f in sorted(glob.glob("/workspace/banma_confidence_backtest_2023_2026/obihiro_2022_*.json")):
        d = json.load(open(f)); hl += d["tables"]["horselist"]; rl += d["tables"]["racelist"]
    N = pd.DataFrame(hl); N["rid"] = N["競走年月日"] + "-R" + N["レース番号"].astype(int).map(lambda x: f"{x:02d}"); N["umaban"] = N.馬番.astype(int)
    N["bw"] = pd.to_numeric(N.馬体重, errors="coerce")
    R = pd.DataFrame(rl); R["rid"] = R["競走年月日"] + "-R" + R["レース番号"].astype(int).map(lambda x: f"{x:02d}")
    R["moisture"] = pd.to_numeric(R.馬場, errors="coerce")
    D = D.merge(N[["rid", "umaban", "bw"]], on=["rid", "umaban"], how="left", validate="1:1")
    D = D.merge(R[["rid", "moisture"]].drop_duplicates("rid"), on="rid", how="left", validate="m:1")
    out = D.rename(columns={"bw": "bw_today"})[["rid", "date", "race_no", "horse_key", "horse", "umaban", "age", "finish", "status",
                                                 "moisture", "sled", "jockey", "bw_today", "sex", "race_name"]]
    info = dict(rows=len(out), races=out.rid.nunique(), jockey_missing=int(out.jockey.isna().sum()), bw_missing=int(out.bw_today.isna().sum()),
                moisture_missing=int(out.moisture.isna().sum()))
    return out, info

def add_layer_field(D):
    D = D.copy()
    D["field"] = D.groupby("rid").umaban.transform("size").astype(float)
    minage = D.groupby("rid").age.transform("min")
    gr = D.race_name.map(RF.is_graded)
    D["layer_ja"] = np.where(gr, "重賞", np.where(minage <= 3, "≤3歳", "≥4歳平場"))
    D["band"] = D.moisture.map(band_of)
    D["win"] = (D.finish == 1).astype(float)
    D["top3"] = (D.finish <= 3).astype(float)
    D["fin_score"] = np.where(D.finish.notna(), (D.field - D.finish) / (D.field - 1), 0.0)
    D["is_fwd"] = 0
    D["sex_card"] = np.nan
    return D

def base_hist():
    """rebuild_features.load_inputs と同じ 2023年〜2026年12月21日の出走（前向き期間なし）"""
    D, rc, res, info = RF.load_inputs()
    D = D[D.is_fwd == 0].copy()
    return D, info["S"]

def zero_base_ext(D, old):
    """rebuild_features.zero_base と同じ定義。old（2019〜2021年の出走）を統一履歴の前に足す。"""
    U = json.load(open(RF.UNI))
    rows = []
    for rc in U:
        hs = [h for h in rc["horses"] if h.get("starter", True)]
        nn = len(hs)
        for h in hs:
            rows.append(dict(rid=rc["rid"], umaban=int(h["no"]), hkey=h.get("key"), fin=h.get("finish"), status=h.get("status"), n=nn,
                             sled=h.get("w"), sex=h.get("sex")))
    A = pd.DataFrame(rows)
    A["sex"] = A.sex.replace({"セ": "セン"})
    if old is not None and len(old):
        O = old[["rid", "umaban", "horse_key", "finish", "status", "field", "sled", "sex"]].rename(
            columns={"horse_key": "hkey", "finish": "fin", "field": "n"})
        A = pd.concat([O, A], ignore_index=True)
    late = D[~D.rid.isin(set(A.rid))][["rid", "umaban", "horse_key", "finish", "status", "field", "sled"]].rename(
        columns={"horse_key": "hkey", "finish": "fin", "field": "n"})
    late["sex"] = np.nan
    A = pd.concat([A, late], ignore_index=True).drop_duplicates(["rid", "umaban"])
    A["fin"] = pd.to_numeric(A.fin, errors="coerce")
    A["fin_raw"] = A.fin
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
    D["sex"] = D.sex.replace({"セ": "セン"})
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
    return D

def add_p3(D, old):
    """features_phase3.load_phase3_table と同じ定義。直接対決・初出走橇は zb（2023年〜）の代わりに、
    old=None なら 2023年〜、old 指定なら 2019年〜の出走を使う。2022年は zb に無いので元定義どおり 2023年〜のみ。"""
    from collections import defaultdict
    Z = pd.read_pickle(RF.V / "zero_base_raw_features_20261228/_zb_horses.pkl")[["rid", "umaban", "horse_key", "date", "race_no", "finish", "sled"]].copy()
    if old is not None and len(old):
        Z = pd.concat([old[["rid", "umaban", "horse_key", "date", "race_no", "finish", "sled"]],
                       D[(D.date >= "2022-01-01") & (D.date < "2023-01-01")][["rid", "umaban", "horse_key", "date", "race_no", "finish", "sled"]],
                       Z], ignore_index=True)
    Z["race_no"] = Z.race_no.astype(int)
    d = Z[["rid", "date", "race_no", "horse_key", "umaban", "finish"]].copy()
    d["date"] = pd.to_datetime(d["date"])
    order = d[["rid", "date", "race_no"]].drop_duplicates().sort_values(["date", "race_no", "rid"])
    groups = {rid: g for rid, g in d.groupby("rid")}
    meet = defaultdict(int); beat = defaultdict(int); rows = []
    want = set(D.rid)
    for rid in order.rid:
        g = groups[rid]
        hs = g.horse_key.tolist(); fin = dict(zip(g.horse_key, g.finish)); uma = dict(zip(g.horse_key, g.umaban))
        if rid in want:
            for a in hs:
                n = 0; b_ = 0; opp_with = 0; nopps = 0
                for o in hs:
                    if o == a or pd.isna(a) or pd.isna(o):
                        continue
                    nopps += 1
                    m = meet[(a, o)]
                    if m > 0:
                        n += m; b_ += beat[(a, o)]; opp_with += 1
                rows.append(dict(rid=rid, umaban=uma[a], h2h_n=n, h2h_beat=(b_ / n) if n > 0 else np.nan,
                                 h2h_cover=(opp_with / nopps) if nopps > 0 else np.nan))
        for i, a in enumerate(hs):
            for o in hs[i + 1:]:
                if pd.isna(a) or pd.isna(o):
                    continue
                fa, fo = fin[a], fin[o]
                if pd.isna(fa) or pd.isna(fo) or fa == fo:
                    continue
                meet[(a, o)] += 1; meet[(o, a)] += 1
                if fa < fo: beat[(a, o)] += 1
                else: beat[(o, a)] += 1
    D = D.merge(pd.DataFrame(rows), on=["rid", "umaban"], how="left")
    D["sled_per_bw"] = D.sled / D.prev_bw
    Zs = Z.sort_values(["horse_key", "date", "race_no"]).copy()
    Zs["first_sled"] = Zs.groupby("horse_key").sled.transform("first")
    Zs["prior_max_sled"] = Zs.groupby("horse_key").sled.transform(lambda s: s.shift(1).cummax())
    Zs["sled_vs_first"] = Zs.sled - Zs.first_sled
    Zs["sled_vs_prior_max"] = Zs.sled - Zs.prior_max_sled
    D = D.merge(Zs[["rid", "umaban", "sled_vs_first", "sled_vs_prior_max"]], on=["rid", "umaban"], how="left")
    D["sled_per_age"] = D.sled / D.age
    g = D.groupby("rid")
    for c in ["h2h_beat", "sled_per_bw", "sled_vs_first", "sled_vs_prior_max"]:
        x = D[c].astype(float)
        mu = g[c].transform("mean"); sd = g[c].transform("std")
        D[c + "__z"] = (x - mu) / sd.replace(0, np.nan)
        D[c + "__rp"] = g[c].rank(pct=True, ascending=True)
    return D

def run(extend):
    B, S = base_hist()
    old = None
    if extend:
        U = json.load(open(RF.UNI))
        birth = {}
        for u in U:
            for h in u["horses"]:
                n, b = h["key"].split("|", 1); birth[n] = b
        h1, i1 = build_hist_2019_2021(birth)
        h2, i2 = build_2022(birth)
        log("2019-2021", i1); log("2022", i2)
        old = add_layer_field(pd.concat([h1, h2], ignore_index=True))
        cols = ["rid", "date", "race_no", "horse_key", "horse", "umaban", "age", "finish", "status", "field", "moisture", "band",
                "layer_ja", "win", "top3", "fin_score", "sled", "jockey", "bw_today", "is_fwd", "sex_card", "sex", "race_name"]
        old[cols].to_csv(P6 / "hist_starts_2019_2022.csv", index=False, encoding="utf-8-sig")
        B = pd.concat([old.drop(columns=["sex", "race_name"]), B], ignore_index=True)
    B = B.sort_values(["date", "race_no", "umaban"]).reset_index(drop=True)
    B, Q = RF.part1(B, S); log("part1", Q)
    B = RF.comeback(B); log("comeback")
    B = zero_base_ext(B, old if extend else None); log("zero_base")
    B = RF.finalize(B); log("finalize")
    B = add_p3(B, old if extend else None); log("p3")
    return B

if __name__ == "__main__":
    mode = sys.argv[1]
    D = run(extend=(mode == "ext"))
    D.to_pickle(P6 / ("feat_ext_hist.pkl" if mode == "ext" else "feat_base_noext.pkl"))
    log("saved", mode, D.shape)
