"""Phase 3: 追加特徴量（発走前情報のみ）と point-in-time 監査
データ有無:
- 持ち時計・走破タイム・勝ち馬とのタイム差: 許可6ファイルに該当列なし（prev_margin_sec は全欠損）。
- 減量騎手の減量幅: 該当列なし。lowj は Phase 1 監査で「現行本番オーバーレイ関連フラグ」として禁止扱いのため使わない。
作成する特徴量:
- 直接対決: h2h_n（今回の相手との過去対戦数）, h2h_beat（過去対戦で相手に先着した割合）, h2h_cover（過去対戦経験のある相手の割合）,
  h2h_beat_top3（過去対戦で先着した相手のうち今回も出走する相手の割合ではなく、相手ごとの先着率の平均＝h2h_beat）
  ※当該レースより前（日付・レース番号が前）の同走結果のみ使用。finish 欠損（DNF等）を含む対戦は除外。
- 体重あたり橇負担: sled_per_bw = sled / prev_bw（prev_bw は前走公式馬体重）
- 出世ペース: sled_gain_per_start = (sled − 過去平均橇) を過去出走数で割らず、sled − 初出走時の橇（データ内最初の出走）sled_vs_first、
  年齢あたり sled_per_age = sled / age、過去最大橇との差 sled_vs_prior_max
- レース内相対: 上記の z と順位百分位
"""
from __future__ import annotations

import json
from collections import defaultdict
from pathlib import Path

import numpy as np
import pandas as pd

import features_phase2 as F2
import features as F

E_ROOT = Path("/home/workdir/banma-v2-rebuild")


def head_to_head(df: pd.DataFrame) -> pd.DataFrame:
    d = df[["rid", "date", "race_no", "horse_key", "umaban", "finish"]].copy()
    d["date"] = pd.to_datetime(d["date"])
    order = d[["rid", "date", "race_no"]].drop_duplicates().sort_values(["date", "race_no", "rid"])
    groups = {rid: g for rid, g in d.groupby("rid")}
    meet = defaultdict(int)   # (a,b) -> 対戦数
    beat = defaultdict(int)   # (a,b) -> a が b に先着した回数
    rows = []
    for rid in order.rid:
        g = groups[rid]
        hs = g.horse_key.tolist()
        fin = dict(zip(g.horse_key, g.finish))
        uma = dict(zip(g.horse_key, g.umaban))
        for a in hs:
            n = 0
            b_ = 0
            opp_with = 0
            nopps = 0
            for o in hs:
                if o == a or pd.isna(a) or pd.isna(o):
                    continue
                nopps += 1
                m = meet[(a, o)]
                if m > 0:
                    n += m
                    b_ += beat[(a, o)]
                    opp_with += 1
            rows.append(dict(rid=rid, umaban=uma[a], h2h_n=n,
                             h2h_beat=(b_ / n) if n > 0 else np.nan,
                             h2h_cover=(opp_with / nopps) if nopps > 0 else np.nan))
        # 更新（当該レース結果は以降のレースでのみ使う）
        for i, a in enumerate(hs):
            for o in hs[i + 1:]:
                if pd.isna(a) or pd.isna(o):
                    continue
                fa, fo = fin[a], fin[o]
                if pd.isna(fa) or pd.isna(fo) or fa == fo:
                    continue
                meet[(a, o)] += 1
                meet[(o, a)] += 1
                if fa < fo:
                    beat[(a, o)] += 1
                else:
                    beat[(o, a)] += 1
    return pd.DataFrame(rows)


def load_phase3_table():
    df = F2.load_phase2_table()
    Z = pd.read_pickle(F.F_ZB)[["rid", "umaban", "horse_key", "date", "race_no", "finish", "sled"]].copy()
    hh = head_to_head(Z)
    df = df.merge(hh, on=["rid", "umaban"], how="left")
    df["sled_per_bw"] = df.sled / df.prev_bw
    Zs = Z.sort_values(["horse_key", "date", "race_no"]).copy()
    Zs["first_sled"] = Zs.groupby("horse_key").sled.transform("first")
    Zs["prior_max_sled"] = Zs.groupby("horse_key").sled.transform(lambda s: s.shift(1).cummax())
    Zs["prior_starts_in_data"] = Zs.groupby("horse_key").cumcount()
    # 初出走が当該レース自身なら sled_vs_first = 0
    Zs["sled_vs_first"] = Zs.sled - Zs.first_sled
    Zs["sled_vs_prior_max"] = Zs.sled - Zs.prior_max_sled
    df = df.merge(Zs[["rid", "umaban", "sled_vs_first", "sled_vs_prior_max", "prior_starts_in_data"]], on=["rid", "umaban"], how="left")
    df["sled_per_age"] = df.sled / df.age
    g = df.groupby("rid")
    for c in REL:
        x = df[c].astype(float)
        mu = g[c].transform("mean")
        sd = g[c].transform("std")
        df[c + "__z"] = (x - mu) / sd.replace(0, np.nan)
        df[c + "__rp"] = g[c].rank(pct=True, ascending=True)
    return df


P3_BASE = ["h2h_n", "h2h_beat", "h2h_cover", "sled_per_bw", "sled_vs_first", "sled_vs_prior_max", "sled_per_age"]
REL = ["h2h_beat", "sled_per_bw", "sled_vs_first", "sled_vs_prior_max"]
P3_FEATURES = P3_BASE + [c + s for c in REL for s in ("__z", "__rp")]


def audit(df):
    res = {}
    Z = pd.read_pickle(F.F_ZB)
    res["prev_margin_sec 非欠損数(zb)"] = int(Z.prev_margin_sec.notna().sum())
    # 直接対決の独立再計算（サンプル）: ランダムなレースの馬について、当該レースより前の同走を直接数える
    d = Z[["rid", "date", "race_no", "horse_key", "umaban", "finish"]].copy()
    d["date"] = pd.to_datetime(d["date"])
    rng = np.random.default_rng(0)
    rids = rng.choice(d.rid.unique(), 150, replace=False)
    ok_n, ok_b, tot = 0, 0, 0
    idx = d.set_index("horse_key")
    for rid in rids:
        g = d[d.rid == rid]
        dt, rno = g.date.iloc[0], g.race_no.iloc[0]
        for a in g.horse_key:
            if pd.isna(a):
                continue
            n, b = 0, 0
            mine = idx.loc[[a]]
            mine = mine[(mine.date < dt) | ((mine.date == dt) & (mine.race_no < rno))]
            past_rids = set(mine.rid)
            for o in g.horse_key:
                if o == a or pd.isna(o):
                    continue
                theirs = idx.loc[[o]]
                common = past_rids & set(theirs.rid)
                for cr in common:
                    fa = mine[mine.rid == cr].finish.iloc[0]
                    fo = theirs[theirs.rid == cr].finish.iloc[0]
                    if pd.isna(fa) or pd.isna(fo) or fa == fo:
                        continue
                    n += 1
                    b += int(fa < fo)
            row = df[(df.rid == rid) & (df.horse_key == a)] if "horse_key" in df else None
            uma = g[g.horse_key == a].umaban.iloc[0]
            r = df[(df.rid == rid) & (df.umaban == uma)].iloc[0]
            tot += 1
            ok_n += int(r.h2h_n == n)
            ok_b += int((n == 0 and pd.isna(r.h2h_beat)) or (n > 0 and abs(r.h2h_beat - b / n) < 1e-9))
    res["直接対決 監査サンプル馬数"] = tot
    res["h2h_n 一致率"] = ok_n / tot
    res["h2h_beat 一致率"] = ok_b / tot
    # 出世ペース: sled_vs_first が当該レース以前のみに依存するか（初出走橇は過去）
    res["追加特徴の欠損率"] = {c: round(float(df[c].isna().mean()), 4) for c in P3_FEATURES}
    res["追加特徴数"] = len(P3_FEATURES)
    return res


if __name__ == "__main__":
    df = load_phase3_table()
    res = audit(df)
    print(json.dumps(res, ensure_ascii=False, indent=1))
    (E_ROOT / "experiments" / "outputs" / "phase3_feature_audit.json").write_text(json.dumps(res, ensure_ascii=False, indent=1))
