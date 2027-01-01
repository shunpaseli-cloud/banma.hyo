#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""2023年1月2日〜2026年12月21日 全外しレース深掘り分析（読み取り専用）。
入力はすべて読み取りのみ。出力は OUT 配下のみ。オッズ・人気は事後の参考値としてのみ使用（改善案の特徴量には使わない）。
"""
import json, glob, os, hashlib, itertools, datetime as dt
import numpy as np, pandas as pd
from scipy import stats

OUT = "/home/workdir/banma-hyo/validations/miss_deep_dive_2023_2026"
RIDES = "/home/workdir/banma-hyo/validations/jockey_weekly_2023_2026/horse_rides_dataset.csv"
KIT = "/workspace/banma_band_winner_profiles/prevday_v2/kit/"
REPRO = "/workspace/banma_moisture_4band/outputs/prod_repro.pkl"
CHOSEN = "/workspace/banma_moisture_4band/outputs/chosen.pkl"
CLEAN = "/workspace/banma_official_pdf_audit_2023_onward/clean_results_2023_onward.json"
SNAP = "/home/workdir/banma-hyo/validations/pred_20261228_draft/prod_snapshot/frontend"
MLOG = "/workspace/banma-moisture-state/moisture_prediction_log.json"
BANDPD = f"{SNAP}/src/data/band_prevday.json"
PROTECTED = [f"{SNAP}/src/data/learned_model.json", f"{SNAP}/src/data/learned_model_y_signals_p9.json",
             f"{SNAP}/src/data/learned_model_rain.json"]
START, END = "2023-01-02", "2026-12-21"
TOPJ = ["鈴木恵介", "阿部優哉", "今井千尋"]
LOWJ = ["中山直樹", "松本秀克", "村上章"]
LAYERS = ["≤3歳", "≥4歳平場", "重賞"]

def jp(s):
    d = dt.date.fromisoformat(str(s)[:10]); return f"{d.year}年{d.month}月{d.day}日"
def sha(p): return hashlib.sha256(open(p, "rb").read()).hexdigest()
prot_before = {p: sha(p) for p in PROTECTED}
inputs_before = {p: sha(p) for p in [RIDES, CLEAN, MLOG, REPRO, CHOSEN, KIT + "races.csv", KIT + "features.csv.gz"]}

# ======================= 1. rides =======================
df = pd.read_csv(RIDES, encoding="utf-8-sig")
df = df[(df.date >= START) & (df.date <= END)].copy()
df["umaban"] = df.umaban.astype(int)

# previous start of the same horse (strictly earlier race; uses only results before the race)
df = df.sort_values(["date", "race_no", "umaban"]).reset_index(drop=True)
df["prev_finish"] = np.nan; df["prev_field"] = np.nan; df["prev_status"] = None; df["prev_date"] = None
for h, g in df.groupby("horse", sort=False):
    idx = g.index.to_numpy()
    for a, b in zip(idx[:-1], idx[1:]):
        df.at[b, "prev_finish"] = df.at[a, "finish"]
        df.at[b, "prev_field"] = df.at[a, "field"]
        df.at[b, "prev_status"] = df.at[a, "status"]
        df.at[b, "prev_date"] = df.at[a, "date"]
df["has_prev"] = df.prev_date.notna()
df["prev_ratio"] = df.prev_finish / df.prev_field          # 1.0 = last
df["prev_win"] = df.prev_finish == 1
df["prev_top3"] = df.prev_finish <= 3
df["prev_bad"] = (df.prev_finish >= 6) | (df.has_prev & df.prev_finish.isna())   # 前走6着以下 or 前走完走せず

# popularity (post-race official; reference only)
pop = {}
clean = json.load(open(CLEAN))
for x in clean["races"]:
    if x["status"] != "final": continue
    rid = f"{x['date'].replace('-', '')}-R{x['race_no']:02d}"
    for h in x["horses"]:
        if h.get("actual_starter") and h.get("popularity") not in (None, ""):
            try: pop[(rid, int(h["horse_no"]))] = float(h["popularity"])
            except Exception: pass
df["popularity"] = [pop.get((r, u), np.nan) for r, u in zip(df.race_id, df.umaban)]

# ======================= 2. production boxes =======================
import pickle
P = pickle.load(open(REPRO, "rb"))
C = pickle.load(open(CHOSEN, "rb")); ARR = C["ARR"]["OB_PREV_t2.5_w0.5"]
kr = pd.read_csv(KIT + "races.csv")
kf = pd.read_csv(KIT + "features.csv.gz", usecols=["rid", "umaban", "layer", "prod_score", "mem"])
boxes, box_src, score = {}, {}, {}
yrids = sorted(kf.loc[kf.layer == "Y", "rid"].unique())
# Y race ids in prod_repro order: reproduce via harness ordering is unnecessary; bY aligned with Yo.rids.
# Recover Yo.rids order from the harness (read-only import).
import sys
sys.path.insert(0, "/workspace/banma_moisture_4band/scripts")
import io, contextlib
with contextlib.redirect_stdout(io.StringIO()):
    from m4 import *          # noqa
    exec(open("/workspace/banma_exp_age3_heavy_prevday/scripts/03_overlay_lib.py").read())
    import importlib.util as _iu
    _sp = _iu.spec_from_file_location("kit_eval_v2", KIT + "eval.py"); KE = _iu.module_from_spec(_sp); _sp.loader.exec_module(KE)
    K = KE.Kit()
assert len(Yo.rids) == len(P["bY"])
for i, rid in enumerate(Yo.rids):
    boxes[rid] = tuple(sorted(int(v) for v in P["bY"][i])); box_src[rid] = "本番リプレイv3(≤3歳)"
# >=4 / graded: v3 = class_up weight 0.5 when prevday band wet and yhat>=2.5, else production 0.25 in prevday wet band
_C, _PERM = KE._C, KE._PERM
kprev = kr.pred_prevday_moisture.values.astype(float)
a1 = K.adjustment(["z_class_up"], "O_normal", -1, 0.25) / 0.25
On = K.layer == "O_normal"; ri = K.feat.ri.values
prodwet = On & np.isin(kr.band_prev.values, ["rain", "heavy"])
w = np.where(prodwet, 0.25, 0.0); w = np.where(prodwet & (kprev >= 2.5), 0.5, w)
adj = a1 * w[ri]
lay_of = dict(zip(kr.rid, kr.layer))
for (kind, n), (L, rows) in K.G.items():
    S = (K.base + adj)[rows]; U = K.u[rows]
    if kind == "TOP":
        key = (K.mem[rows] != 1) * 1e9 - S + U * 1e-9
        top = np.argsort(key, axis=1, kind="stable")[:, :3]
        box = np.sort(np.take_along_axis(U, top, 1), axis=1)
    else:
        p = np.exp(S - S.max(1, keepdims=True)); p /= p.sum(1, keepdims=True); Cm = _C[n]; t = np.zeros((len(L), len(Cm)))
        for a, b, c in _PERM:
            pa, pb, pc = p[:, Cm[:, a]], p[:, Cm[:, b]], p[:, Cm[:, c]]
            t += pa * pb / np.maximum(1 - pa, 1e-12) * pc / np.maximum(1 - pa - pb, 1e-12)
        bi = np.argmax(t, 1); box = np.sort(U[np.arange(len(L))[:, None], Cm[bi]], axis=1)
    for j, i in enumerate(L):
        rid = kr.rid.values[i]
        if lay_of[rid] != "Y":
            boxes[rid] = tuple(int(v) for v in box[j]); box_src[rid] = "本番リプレイv3(≥4歳/重賞)"
for rid, u, s in zip(kf.rid, kf.umaban, kf.prod_score):
    score[(rid, int(u))] = float(s)
# check hits vs v3 arrays
pay = {}
for rid, cs, y in pd.read_csv(KIT + "payouts.csv").itertuples(index=False):
    pay.setdefault(rid, set()).add(frozenset(int(v) for v in str(cs).split("-")))
hit_replay = {rid: int(frozenset(b) in pay.get(rid, set())) for rid, b in boxes.items()}
chk = dict(zip(Yo.rids, ARR[0])); chk.update({r: h for r, h, l in zip(kr.rid, ARR[2], kr.layer) if l != "Y"})
agree = sum(hit_replay[r] == int(chk[r]) for r in chk if r in hit_replay)
replay_check = dict(n=len(chk), agree=int(agree))

# later races: saved production predictions (snapshot, else posthoc)
snap = json.load(open(f"{SNAP}/src/data/prediction_snapshot.json"))["races"]
prod = {x["race_id"]: (x, "保存予測(snapshot)") for x in snap}
for f in sorted(glob.glob(f"{SNAP}/src/data/posthoc/posthoc_*.json")):
    for x in json.load(open(f))["races"]:
        prod.setdefault(x["race_id"], (x, "保存予測(posthoc事後生成)"))
ver = json.load(open(f"{SNAP}/src/data/verified_results.json"))["races"]
race_ids = set(df.race_id)
for rid, (x, kind) in prod.items():
    if rid not in race_ids or rid < "20261108": continue
    t = x.get("tickets") or []
    boxes[rid] = tuple(sorted(set(int(v) for tk in t for v in tk))); box_src[rid] = kind
    tri = ((ver.get(rid) or {}).get("payouts") or {}).get("trifecta") or []
    hit_replay[rid] = int(frozenset(boxes[rid]) in [frozenset(q["combo"]) for q in tri])
    for p_ in x.get("predictions") or []:
        try: score[(rid, int(str(p_["horse_id"]).split("-")[-1]))] = float(p_.get("finish_score", p_.get("score")))
        except Exception: pass
missing_box = sorted(race_ids - set(boxes))
assert not missing_box, missing_box[:5]

# ======================= 3. race-level table =======================
yh = dict(zip(kr.rid, kr.pred_prevday_moisture.astype(float)))
for d, v in json.load(open(BANDPD))["days"].items():
    if v.get("yhat") is not None:
        for rno in range(1, 13): yh.setdefault(f"{d.replace('-', '')}-R{rno:02d}", float(v["yhat"]))
ml = json.load(open(MLOG))["races"]
pm1, pm2 = {}, {}
for rid, v in ml.items():
    if v.get("predicted_moisture") is not None: pm1[rid] = float(v["predicted_moisture"])
    e = ((v.get("v2") or {}).get("effective") or {}).get("value")
    if e is not None: pm2[rid] = float(e)

rows = []
for rid, g in df.groupby("race_id"):
    box = set(boxes[rid]); top = set(g.loc[g.finish <= 3, "umaban"])
    k = len(box & top); hit = hit_replay[rid]
    cat = "的中" if hit else {0: "0頭絡み", 1: "1頭絡み", 2: "2頭絡み", 3: "同着例外"}[k]
    b = g[g.umaban.isin(box)]; o = g[~g.umaban.isin(box)]
    missed = g[g.umaban.isin(top - box)]        # BOX外で3着内（取りこぼし）
    failed = b[~b.umaban.isin(top)]             # BOX内で4着以下（外した側）
    inner = int(b.umaban.between(1, 3).sum()); outer = int(b.umaban.between(8, 10).sum())
    if inner >= 2 and outer >= 1: comp = "内2頭以上かつ外1頭以上"
    elif inner >= 2: comp = "内枠偏重(内1-3が2頭以上)"
    elif outer >= 2: comp = "外枠偏重(外8-10が2頭以上)"
    else: comp = "バランス(内≤1かつ外≤1)"
    tj_in = int(b.jockey.isin(TOPJ).sum()); tj_out = int(o.jockey.isin(TOPJ).sum())
    lj_in = int(b.jockey.isin(LOWJ).sum()); lj_out = int(o.jockey.isin(LOWJ).sum())
    sc = {u: score.get((rid, u), np.nan) for u in g.umaban}
    sv = np.array([v for v in sc.values() if np.isfinite(v)])
    gap14 = gap34 = np.nan; box_is_top3score = np.nan
    if len(sv) >= 4 and len(sv) == len(g):
        order = sorted(sc, key=lambda u: (-sc[u], u)); sd = np.std(sv)
        if sd > 0:
            gap14 = (sc[order[0]] - sc[order[3]]) / sd; gap34 = (sc[order[2]] - sc[order[3]]) / sd
        box_is_top3score = int(set(order[:3]) == box)
    def m(s): return float(s.mean()) if len(s) and s.notna().any() else np.nan
    rows.append(dict(
        race_id=rid, date=g.date.iloc[0], race_no=int(g.race_no.iloc[0]), layer=g.layer.iloc[0], field=int(g.field.iloc[0]),
        moisture=g.moisture.iloc[0], box="-".join(map(str, sorted(box))), box_src=box_src[rid],
        top3="-".join(map(str, sorted(top))), n_top3=len(top), k_in_top3=k, hit=hit, cat=cat,
        yhat_prevday=yh.get(rid, np.nan), pred_moist_v1=pm1.get(rid, np.nan), pred_moist_v2eff=pm2.get(rid, np.nan),
        box_inner=inner, box_outer=outer, box_mid=3 - inner - outer, gate_comp=comp,
        topj_in_box=tj_in, topj_out_box=tj_out, topj_in_race=tj_in + tj_out,
        lowj_in_box=lj_in, lowj_out_box=lj_out, lowj_in_race=lj_in + lj_out,
        score_gap14_sd=gap14, score_gap34_sd=gap34, box_is_score_top3=box_is_top3score,
        box_prev_finish=m(b.prev_finish), missed_prev_finish=m(missed.prev_finish), failed_prev_finish=m(failed.prev_finish),
        box_prev_bad_n=int(b.prev_bad.sum()), missed_prev_bad_share=m(missed.prev_bad.astype(float)) if len(missed) else np.nan,
        failed_prev_bad_share=m(failed.prev_bad.astype(float)) if len(failed) else np.nan,
        missed_prev_top3_share=m(missed.prev_top3.astype(float)) if len(missed) else np.nan,
        box_prev_top3_share=m(b.prev_top3.astype(float)),
        box_prev_win_n=int(b.prev_win.sum()),
        missed_no_prev_n=int((~missed.has_prev).sum()) if len(missed) else 0,
        winner_in_box=int(len(set(g.loc[g.finish == 1, "umaban"]) & box) > 0),
        winner_umaban=int(g.loc[g.finish == 1, "umaban"].min()) if (g.finish == 1).any() else np.nan,
        box_pop_mean=m(b.popularity), missed_pop_mean=m(missed.popularity), failed_pop_mean=m(failed.popularity),
        top3_pop_mean=m(g.loc[g.finish <= 3, "popularity"]),
        fav_in_box=(int(len(set(g.loc[g.popularity == 1, "umaban"]) & box) > 0) if g.popularity.notna().any() else np.nan),
        pop_known=int(g.popularity.notna().sum()),
        missed_jockeys="・".join(missed.jockey.astype(str)), failed_jockeys="・".join(failed.jockey.astype(str)),
        box_jockeys="・".join(b.jockey.astype(str)),
    ))
R = pd.DataFrame(rows).sort_values(["date", "race_no"]).reset_index(drop=True)
N = len(R)
R["moist_band6"] = pd.cut(R.moisture, [-np.inf, 1.0, 1.5, 2.0, 2.5, 3.0, np.inf], right=False,
                          labels=["<1.0%", "1.0〜<1.5%", "1.5〜<2.0%", "2.0〜<2.5%", "2.5〜<3.0%", "≥3.0%"]).astype(object)
R.loc[R.moisture.isna(), "moist_band6"] = "公式水分なし"
R["yhat_err"] = R.yhat_prevday - R.moisture          # 予測−実測（負＝過小予測）
R["field_band"] = np.where(R.field >= 10, "10頭", np.where(R.field == 9, "9頭", "8頭以下"))
R.to_csv(f"{OUT}/race_level_miss_deep_dive.csv", index=False, encoding="utf-8-sig")

# ======================= 4. tables =======================
CATS = ["的中", "2頭絡み", "1頭絡み", "0頭絡み", "同着例外"]
tables = []
def fisher_vs_rest(sub, flag_col, mask_cond):
    a = sub[mask_cond]; b = sub[~mask_cond]
    if len(a) == 0 or len(b) == 0: return np.nan
    t = [[int(a[flag_col].sum()), int(len(a) - a[flag_col].sum())], [int(b[flag_col].sum()), int(len(b) - b[flag_col].sum())]]
    return float(stats.fisher_exact(t)[1])
R["is_hit"] = R.cat == "的中"; R["is_k0"] = R.cat == "0頭絡み"; R["is_k1"] = R.cat == "1頭絡み"; R["is_k2"] = R.cat == "2頭絡み"
R["is_miss"] = R.hit == 0

def summarize(section, dim, labels, base=None, extra_layers=True):
    base = R if base is None else base
    out = []
    groups = [("全体", base)] + ([(L, base[base.layer == L]) for L in LAYERS] if extra_layers else [])
    for lname, B_ in groups:
        lab = labels(B_)
        for v in pd.unique(lab.dropna()):
            msk = lab == v; s = B_[msk]
            if len(s) == 0: continue
            out.append(dict(section=section, dimension=dim, layer=lname, condition=str(v), N=len(s),
                            hits=int(s.is_hit.sum()), hit_rate=s.is_hit.mean(),
                            k2=int(s.is_k2.sum()), k2_rate=s.is_k2.mean(), k1=int(s.is_k1.sum()), k1_rate=s.is_k1.mean(),
                            k0=int(s.is_k0.sum()), k0_rate=s.is_k0.mean(), miss_rate=s.is_miss.mean(),
                            p_hit_vs_rest=fisher_vs_rest(B_, "is_hit", msk), p_k0_vs_rest=fisher_vs_rest(B_, "is_k0", msk),
                            p_k1_vs_rest=fisher_vs_rest(B_, "is_k1", msk), p_k2_vs_rest=fisher_vs_rest(B_, "is_k2", msk)))
    return out

# breakdown
for lname, B_ in [("全体", R)] + [(L, R[R.layer == L]) for L in LAYERS]:
    for c in CATS:
        tables.append(dict(section="1_内訳", dimension="区分", layer=lname, condition=c, N=int((B_.cat == c).sum()),
                           hit_rate=(B_.cat == c).mean()))
    tables.append(dict(section="1_内訳", dimension="区分", layer=lname, condition="合計", N=len(B_)))
    tables.append(dict(section="1_内訳", dimension="区分", layer=lname, condition="不的中全体", N=int(B_.is_miss.sum()), hit_rate=B_.is_miss.mean()))
# by year
R["year"] = R.date.str[:4] + "年"
tables += summarize("1_内訳", "年別", lambda B_: B_.year)
tables += summarize("2_条件", "層", lambda B_: B_.layer, extra_layers=False)
tables += summarize("2_条件", "公式水分帯", lambda B_: B_.moist_band6)
tables += summarize("2_条件", "頭数", lambda B_: B_.field_band)
# predicted moisture
def yb(B_):
    return pd.cut(B_.yhat_prevday, [-np.inf, 1.0, 1.5, 1.8, 2.5, 3.0, np.inf], right=False,
                  labels=["yhat<1.0", "yhat1.0〜<1.5", "yhat1.5〜<1.8", "yhat1.8〜<2.5", "yhat2.5〜<3.0", "yhat≥3.0"]).astype(object)
tables += summarize("2_条件", "前日帯yhat帯", yb, base=R[R.yhat_prevday.notna()])
def eb(B_):
    return pd.cut(B_.yhat_err, [-np.inf, -0.5, -0.2, 0.2, 0.5, np.inf], right=False,
                  labels=["過小≤-0.5", "過小-0.5〜<-0.2", "ほぼ一致-0.2〜<0.2", "過大0.2〜<0.5", "過大≥0.5"]).astype(object)
tables += summarize("2_条件", "前日帯yhat誤差(予測−実測)", eb, base=R[R.yhat_err.notna()])
def e1(B_):
    e = B_.pred_moist_v1 - B_.moisture
    return pd.cut(e, [-np.inf, -0.5, -0.2, 0.2, 0.5, np.inf], right=False,
                  labels=["過小≤-0.5", "過小-0.5〜<-0.2", "ほぼ一致-0.2〜<0.2", "過大0.2〜<0.5", "過大≥0.5"]).astype(object)
tables += summarize("2_条件", "水分ログv1予測誤差", e1, base=R[R.pred_moist_v1.notna() & R.moisture.notna()])
def e2(B_):
    e = B_.pred_moist_v2eff - B_.moisture
    return pd.cut(e, [-np.inf, -0.5, -0.2, 0.2, 0.5, np.inf], right=False,
                  labels=["過小≤-0.5", "過小-0.5〜<-0.2", "ほぼ一致-0.2〜<0.2", "過大0.2〜<0.5", "過大≥0.5"]).astype(object)
tables += summarize("2_条件", "水分ログv2effective誤差", e2, base=R[R.pred_moist_v2eff.notna() & R.moisture.notna()])
tables += summarize("2_条件", "BOX内枠数(馬番1-3)", lambda B_: "内" + B_.box_inner.astype(str) + "頭")
tables += summarize("2_条件", "BOX外枠数(馬番8-10)", lambda B_: "外" + B_.box_outer.astype(str) + "頭")
tables += summarize("2_条件", "BOX枠構成", lambda B_: B_.gate_comp)
tables += summarize("2_条件", "上位3騎手BOX内頭数", lambda B_: "BOX内" + B_.topj_in_box.astype(str) + "頭")
tables += summarize("2_条件", "上位3騎手BOX外頭数", lambda B_: "BOX外" + B_.topj_out_box.astype(str) + "頭")
tables += summarize("2_条件", "低3着内率3騎手BOX内頭数", lambda B_: "BOX内" + B_.lowj_in_box.astype(str) + "頭")
def qb(B_):
    q = B_.score_gap14_sd.quantile([0.25, 0.5, 0.75]).values
    return pd.cut(B_.score_gap14_sd, [-np.inf, *q, np.inf], labels=["Q1最接戦", "Q2", "Q3", "Q4最差大"]).astype(object)
tables += summarize("2_条件", "スコア差1位−4位(四分位)", qb, base=R[R.score_gap14_sd.notna()])
tables += summarize("2_条件", "BOX内の前走大敗頭数", lambda B_: "前走大敗" + B_.box_prev_bad_n.astype(str) + "頭")
tables += summarize("2_条件", "BOX内の前走勝利頭数", lambda B_: "前走勝利" + B_.box_prev_win_n.astype(str) + "頭")
tables += summarize("2_条件", "1番人気がBOX内か(事後参考)", lambda B_: B_.fav_in_box.map({1.0: "1番人気BOX内", 0.0: "1番人気BOX外"}), base=R[R.fav_in_box.notna()])
T = pd.DataFrame(tables)

# ======================= 5. worst combos =======================
conds = {
    "≤3歳": R.layer == "≤3歳", "≥4歳平場": R.layer == "≥4歳平場",
    "公式水分≥2.5%": R.moisture >= 2.5, "公式水分≥3.0%": R.moisture >= 3.0, "公式水分<1.5%": R.moisture < 1.5,
    "10頭立て": R.field >= 10,
    "内枠偏重": R.gate_comp.str.startswith("内枠偏重"), "外枠偏重": R.gate_comp.str.startswith("外枠偏重"),
    "BOX内に内枠2頭以上": R.box_inner >= 2, "BOX内に外枠2頭以上": R.box_outer >= 2,
    "低3着内率3騎手がBOX内": R.lowj_in_box >= 1, "上位3騎手がBOX外に2頭以上": R.topj_out_box >= 2,
    "上位3騎手がBOX内0頭": R.topj_in_box == 0,
    "接戦(1位−4位スコア差Q1)": R.score_gap14_sd <= R.score_gap14_sd.quantile(0.25),
    "BOX内に前走大敗2頭以上": R.box_prev_bad_n >= 2,
    "前日帯yhat過小≤-0.5": R.yhat_err <= -0.5,
}
names = list(conds); combos = []
for r_ in (1, 2, 3):
    for cmb in itertools.combinations(names, r_):
        if "≤3歳" in cmb and "≥4歳平場" in cmb: continue
        if "公式水分≥2.5%" in cmb and ("公式水分≥3.0%" in cmb or "公式水分<1.5%" in cmb): continue
        if "公式水分≥3.0%" in cmb and "公式水分<1.5%" in cmb: continue
        if "内枠偏重" in cmb and "BOX内に内枠2頭以上" in cmb: continue
        if "外枠偏重" in cmb and "BOX内に外枠2頭以上" in cmb: continue
        msk = np.logical_and.reduce([conds[c].fillna(False).values for c in cmb])
        s = R[msk]
        if len(s) < 50: continue
        combos.append(dict(combo=" × ".join(cmb), n_cond=r_, N=len(s), hits=int(s.is_hit.sum()), hit_rate=s.is_hit.mean(),
                           k0=int(s.is_k0.sum()), k0_rate=s.is_k0.mean(), k1_rate=s.is_k1.mean(), k2_rate=s.is_k2.mean(),
                           p_k0_vs_rest=fisher_vs_rest(R, "is_k0", pd.Series(msk, index=R.index)),
                           layers=" / ".join(f"{L}:{int((s.layer == L).sum())}" for L in LAYERS)))
CB = pd.DataFrame(combos).sort_values(["k0_rate", "N"], ascending=[False, False]).reset_index(drop=True)
CB.to_csv(f"{OUT}/worst_combinations_all.csv", index=False, encoding="utf-8-sig")
# top5 with redundancy control: skip a combo whose race set is >=80% contained in an already chosen combo and vice versa
chosen = []; sets = []
for _, c in CB.iterrows():
    msk = np.logical_and.reduce([conds[x.strip()].fillna(False).values for x in c.combo.split(" × ")])
    s = set(R.index[msk]); red = False
    for t in sets:
        ov = len(s & t) / min(len(s), len(t))
        if ov >= 0.8: red = True; break
    if red: continue
    chosen.append(c); sets.append(s)
    if len(chosen) == 5: break
TOP5 = pd.DataFrame(chosen)
for i, c in TOP5.iterrows():
    tables.append(dict(section="2_複合危険条件Top5", dimension="組み合わせ", layer="全体", condition=c.combo, N=int(c.N), hits=int(c.hits),
                       hit_rate=c.hit_rate, k0=int(c.k0), k0_rate=c.k0_rate, k1_rate=c.k1_rate, k2_rate=c.k2_rate, p_k0_vs_rest=c.p_k0_vs_rest, note=c.layers))

# ======================= 6. why: category profiles =======================
prof_cols = {
    "頭数": "field", "公式水分": "moisture", "前日帯yhat": "yhat_prevday", "前日帯yhat誤差(予測−実測)": "yhat_err",
    "BOX内枠数(1-3)": "box_inner", "BOX外枠数(8-10)": "box_outer",
    "上位3騎手BOX内": "topj_in_box", "上位3騎手BOX外": "topj_out_box", "低3着内率3騎手BOX内": "lowj_in_box",
    "スコア差1位−4位(SD)": "score_gap14_sd", "スコア差3位−4位(SD)": "score_gap34_sd",
    "BOX3頭の前走着順平均": "box_prev_finish", "BOX3頭の前走3着内率": "box_prev_top3_share", "BOX内の前走大敗頭数": "box_prev_bad_n",
    "取りこぼし馬の前走着順平均": "missed_prev_finish", "取りこぼし馬の前走大敗率": "missed_prev_bad_share", "取りこぼし馬の前走3着内率": "missed_prev_top3_share",
    "外した側(BOX内4着以下)の前走着順平均": "failed_prev_finish", "外した側の前走大敗率": "failed_prev_bad_share",
    "BOX3頭の平均人気(事後参考)": "box_pop_mean", "取りこぼし馬の平均人気(事後参考)": "missed_pop_mean", "外した側の平均人気(事後参考)": "failed_pop_mean",
    "1番人気がBOX内(事後参考)": "fav_in_box", "勝ち馬がBOX内": "winner_in_box",
}
prof = []
for c in CATS:
    s = R[R.cat == c]
    for nm, col in prof_cols.items():
        v = pd.to_numeric(s[col], errors="coerce")
        prof.append(dict(section="3_要因比較", dimension=nm, condition=c, N=int(v.notna().sum()), mean=float(v.mean()) if v.notna().any() else np.nan,
                         median=float(v.median()) if v.notna().any() else np.nan))
for nm, col in prof_cols.items():
    a = pd.to_numeric(R.loc[R.cat == "0頭絡み", col], errors="coerce").dropna()
    b = pd.to_numeric(R.loc[R.cat == "1頭絡み", col], errors="coerce").dropna()
    p = float(stats.mannwhitneyu(a, b)[1]) if len(a) > 5 and len(b) > 5 else np.nan
    prof.append(dict(section="3_要因比較", dimension=nm, condition="p(0頭絡み vs 1頭絡み, Mann-Whitney)", N=len(a) + len(b), mean=p))
    a2 = pd.to_numeric(R.loc[R.cat == "1頭絡み", col], errors="coerce").dropna()
    b2 = pd.to_numeric(R.loc[R.cat == "2頭絡み", col], errors="coerce").dropna()
    p2 = float(stats.mannwhitneyu(a2, b2)[1]) if len(a2) > 5 and len(b2) > 5 else np.nan
    prof.append(dict(section="3_要因比較", dimension=nm, condition="p(1頭絡み vs 2頭絡み, Mann-Whitney)", N=len(a2) + len(b2), mean=p2))
# categorical shares by category
for nm, col in [("層", "layer"), ("公式水分帯", "moist_band6"), ("頭数帯", "field_band"), ("BOX枠構成", "gate_comp")]:
    for c in CATS:
        s = R[R.cat == c]
        for v, n_ in s[col].value_counts().items():
            prof.append(dict(section="3_要因比較_構成比", dimension=nm, condition=f"{c}|{v}", N=int(n_), mean=n_ / len(s)))
    ct = pd.crosstab(R.loc[R.cat.isin(["0頭絡み", "1頭絡み"]), "cat"], R.loc[R.cat.isin(["0頭絡み", "1頭絡み"]), col])
    p = float(stats.chi2_contingency(ct)[1]) if ct.shape[1] > 1 else np.nan
    prof.append(dict(section="3_要因比較_構成比", dimension=nm, condition="p(0頭絡み vs 1頭絡み, χ²)", N=int(ct.values.sum()), mean=p))
# horse-level: missed horses and failed horses by jockey group
hl = []
for rid, g in df.groupby("race_id"):
    pass
boxmap = {rid: set(b) for rid, b in boxes.items()}
df["in_prod_box"] = [int(u in boxmap[r]) for r, u in zip(df.race_id, df.umaban)]
df["cat"] = df.race_id.map(dict(zip(R.race_id, R.cat)))
df["top3flag"] = df.finish <= 3
for c in ["0頭絡み", "1頭絡み", "2頭絡み"]:
    s = df[df.cat == c]
    miss = s[(s.in_prod_box == 0) & s.top3flag]; fail = s[(s.in_prod_box == 1) & ~s.top3flag]
    for nm, ss in [("取りこぼし馬(BOX外3着内)", miss), ("外した側(BOX内4着以下)", fail)]:
        hl.append(dict(section="3_馬単位", dimension=nm, condition=c, N=len(ss),
                       mean=float(ss.prev_finish.mean()), median=float(ss.popularity.mean()) if ss.popularity.notna().any() else np.nan,
                       hit_rate=float(ss.prev_bad.mean()), k0_rate=float(ss.jockey.isin(TOPJ).mean()), k1_rate=float(ss.jockey.isin(LOWJ).mean()),
                       k2_rate=float(ss.umaban.between(1, 3).mean()), miss_rate=float(ss.umaban.between(8, 10).mean()),
                       note="mean=前走着順平均, median=平均人気(事後), hit_rate=前走大敗率, k0_rate=上位3騎手率, k1_rate=低3着内率3騎手率, k2_rate=内枠1-3率, miss_rate=外枠8-10率"))
# jockey composition of missed horses: which jockeys most often come from outside the box into top3
miss_all = df[(df.in_prod_box == 0) & df.top3flag & (df.hit == 0)] if "hit" in df else None
df["race_hit"] = df.race_id.map(dict(zip(R.race_id, R.hit)))
out_rides = df[df.in_prod_box == 0]
jr = out_rides.groupby("jockey").agg(out_rides=("race_id", "size"), out_top3=("top3flag", "sum"))
jr["out_top3_rate"] = jr.out_top3 / jr.out_rides
in_rides = df[df.in_prod_box == 1]
jr2 = in_rides.groupby("jockey").agg(in_rides=("race_id", "size"), in_top3=("top3flag", "sum"))
jr2["in_top3_rate"] = jr2.in_top3 / jr2.in_rides
J = jr.join(jr2).reset_index().sort_values("out_rides", ascending=False)
J = J[J.out_rides >= 100]
for _, r_ in J.iterrows():
    tables.append(dict(section="3_騎手別BOX内外", dimension="騎手", layer="全体", condition=r_.jockey, N=int(r_.out_rides),
                       k0_rate=r_.out_top3_rate, hits=int(r_.in_rides), hit_rate=r_.in_top3_rate,
                       note="N=BOX外騎乗数, k0_rate=BOX外から3着内率, hits=BOX内騎乗数, hit_rate=BOX内3着内率"))
T = pd.concat([T, pd.DataFrame(prof), pd.DataFrame(hl)], ignore_index=True)
T.to_csv(f"{OUT}/deep_dive_tables.csv", index=False, encoding="utf-8-sig")

# coverage info
cov = dict(
    races=N, replay_check=replay_check,
    box_src=R.box_src.value_counts().to_dict(),
    cats=R.cat.value_counts().to_dict(),
    layers=R.layer.value_counts().to_dict(),
    moisture_missing=int(R.moisture.isna().sum()),
    yhat_n=int(R.yhat_prevday.notna().sum()), yhat_range=[R.date[R.yhat_prevday.notna()].min(), R.date[R.yhat_prevday.notna()].max()],
    yhat_dates_missing=sorted(set(R.date[R.yhat_prevday.isna()])),
    v1_n=int(R.pred_moist_v1.notna().sum()), v1_range=[R.date[R.pred_moist_v1.notna()].min(), R.date[R.pred_moist_v1.notna()].max()] if R.pred_moist_v1.notna().any() else None,
    v2_n=int(R.pred_moist_v2eff.notna().sum()), v2_range=[R.date[R.pred_moist_v2eff.notna()].min(), R.date[R.pred_moist_v2eff.notna()].max()] if R.pred_moist_v2eff.notna().any() else None,
    pop_races=int((R.pop_known > 0).sum()), pop_range=[R.date[R.pop_known > 0].min(), R.date[R.pop_known > 0].max()],
    score_gap_n=int(R.score_gap14_sd.notna().sum()),
    box_is_score_top3_by_layer={L: float(R.loc[R.layer == L, "box_is_score_top3"].mean()) for L in LAYERS},
    days=int(R.date.nunique()), zero_days=int((R.groupby("date").hit.sum() == 0).sum()),
)
prot_after = {p: sha(p) for p in PROTECTED}
inputs_after = {p: sha(p) for p in inputs_before}
cov["protected_before"] = prot_before; cov["protected_after"] = prot_after
cov["protected_unchanged"] = prot_before == prot_after
cov["inputs_unchanged"] = inputs_before == inputs_after
json.dump(cov, open(f"{OUT}/coverage_integrity.json", "w"), ensure_ascii=False, indent=1, default=str)
print(json.dumps(cov, ensure_ascii=False, indent=1, default=str))
