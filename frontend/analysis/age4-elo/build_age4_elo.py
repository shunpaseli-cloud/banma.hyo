#!/usr/bin/env python3
"""Production export for the >=4yo flat Elo-relative BOX selector (age4-elo-r5-v1, t399u).

Ports the validated shadow variant AGE4_ELO (/workspace/banma_shadow: age4_pre.py / age4_features.py) to bundled data:
  * src/data/learned_model_age4_elo.json : frozen 2026-11 monthly PL model (card17 + R5_elo, trained on pure_O races < 2026-11-01),
                                            copied verbatim from /workspace/banma_shadow/models/age4_models.json["models"]["ELO"]
  * src/data/card_history_age4_elo.json  : card17 history (same schema as card_history_age4.json) through the last meeting day
                                            whose official results PDF is available and strictly before --target
  * src/data/elo_age4.json               : multi-horse Elo (K=24, R0=1500, updated after each whole meeting day) as of the
                                            same history_through; key = horse name -> [[birth YYYYMMDD, rating], ...]
History = research corpus (through 2026-11-08) + official result PDFs (banei-keiba.or.jp) of later meeting days < target,
built with exactly the shadow code (age4_data.pdf_day_unified). Only prior days. No popularity / odds. learned_model.json untouched.
usage: python3 build_age4_elo.py --target 2026-12-04
"""
import argparse, json, sys, os, hashlib, datetime as dt, collections
import numpy as np
sys.path.insert(0, "/workspace/banma_shadow/scripts")
import shadow_pre as S, age4_data as A, age4_pre as AP
sys.path.insert(0, "/workspace/banma_fieldlevel/scripts"); import fl_features as F
HERE = os.path.dirname(os.path.abspath(__file__)); FRONT = os.path.abspath(os.path.join(HERE, "..", ".."))
sys.path.insert(0, os.path.join(FRONT, "analysis/card-score-age4")); import fit_and_export as FE
sha = lambda p: hashlib.sha256(open(p, "rb").read()).hexdigest()


def elo_state(races):
    """final Elo per key after all given races (F.base_indicators update rule, day-level)."""
    elo = collections.defaultdict(lambda: F.R0); bydate = collections.defaultdict(list)
    for r in races: bydate[r["date"]].append(r)
    for date in sorted(bydate):
        newelo = {}
        for r in bydate[date]:
            st = [h for h in r["horses"] if h.get("starter")]
            n = len(st)
            if n < 2: continue
            rk = np.array([n + 1 if (h.get("status") in ("did_not_finish", "disqualified") or h.get("finish") is None) else int(h["finish"]) for h in st], float)
            R = np.array([elo[h["key"]] for h in st])
            for i, h in enumerate(st):
                o = np.arange(n) != i
                S_ = (np.sum(rk[o] > rk[i]) + 0.5 * np.sum(rk[o] == rk[i])) / (n - 1)
                E = np.mean(1 / (1 + 10 ** ((R[o] - R[i]) / 400)))
                newelo[h["key"]] = R[i] + F.K_ELO * (S_ - E)
        elo.update(newelo)
    return dict(elo)


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--target", required=True); a = ap.parse_args(); D = a.target
    cardsl = json.load(open(os.path.join(FRONT, "src/data/races_from_pdf.json")))
    cards = AP.card_cache(cardsl, D)
    ghp = S.git("rev-parse", "origin/gh-pages").decode().strip()
    ver = json.loads(S.git("show", f"{ghp}:verified-results.json"))["races"]
    uni, birth = A.load_base(); res_ext, days = A.res_extension(D)
    bydate = {}
    for rid, c in cards.items(): bydate.setdefault(c["race_date"], {})[rid] = c
    need = sorted(d for d in bydate if A.BASE_THROUGH < d < D)
    ext, missing = [], []
    for d in need:
        if d not in days: missing.append(d); continue
        ext += A.pdf_day_unified(d, days[d], bydate[d], res_ext, birth, {k: v.get("race_name") for k, v in ver.items()})
    if missing: raise SystemExit(f"history incomplete: {missing}")
    hist = [r for r in uni if r["date"] < D] + [r for r in ext if r["date"] < D]
    through = max(r["date"] for r in hist)
    # card17 history (identical update rule to pipeline.build_features via fit_and_export.summary)
    keep = (FE.d2(through) - dt.timedelta(days=400)).isoformat()
    try:
        horses = FE.summary(hist, D, scratch_keep_from=keep)
    except SystemExit as e:
        raise SystemExit(f"card history: {e}")
    ch = dict(schema="card-history-age4-v1", history_through=through, built_for_race_dates_from=D,
              source="official confirmed results: research corpus through 2026-11-08 + official result PDFs (banei-keiba.or.jp) of later meeting days; prior dates only",
              fields=dict(b="birth date YYYYMMDD", n="#prior starts", bt="max sled weight with a prior top3 (null none)",
                          h="last5 [date,nf,win,top3,w,ctype,cval,dnf]", s="withdrawn/excluded dates (kept >= history_through-400d)"),
              horses=dict(sorted(horses.items())))
    el = elo_state(hist); byname = collections.defaultdict(list)
    for k, v in el.items():
        nm, _, b = k.partition("|"); byname[nm].append([b, round(float(v), 9)])
    eo = dict(schema="elo-age4-v1", history_through=through, built_for_race_dates_from=D, k=F.K_ELO, r0=F.R0,
              rule="multi-horse Elo over all starters of every race (all ages); ratings updated after each whole meeting day; DNF ranked last; prior dates only",
              lookup="name (NFKC, no spaces) + birth year = race year - card age; several -> smallest birth date; none -> r0",
              horses={k: sorted(v) for k, v in sorted(byname.items())})
    M = json.load(open("/workspace/banma_shadow/models/age4_models.json"))["models"]["ELO"]
    model = dict(version="age4-elo-r5-v1", kind="pl_card17_plus_elo_relative", effective_from_race_date="2026-12-04",
                 features=M["features"], mu=M["mu"], sd=M["sd"], beta=M["beta"], elo_cols=M["elo_cols"],
                 train_before=M["train_before"], n_train_races=M["n_train_races"], frozen="2026-11 monthly model, not refit in December",
                 elo_definition={"R5_elo_0": "(own Elo - mean Elo of the other starters)/100", "R5_elo_1": "(own Elo - mean of the top-3 Elo among the other starters)/100"},
                 source="/workspace/banma_shadow/models/age4_models.json ELO (reproduces banma_fieldlevel R5_elo validation utilities, max|diff|=0)",
                 validation="2025-26 >=4yo flat (1,377R): R5_elo 122 vs production-equivalent 100 (single-layer CI excluded 0, Bonferroni included 0; overall 3-layer CI included 0 -> not adopted by pre-registered rule; adopted by user instruction t399u 2026-12-04)",
                 popularity_odds="unused", learned_model_json="not read, not written",
                 history_files=dict(card="src/data/card_history_age4_elo.json", elo="src/data/elo_age4.json", history_through=through))
    out = lambda n: os.path.join(FRONT, "src/data", n)
    json.dump(ch, open(out("card_history_age4_elo.json"), "w"), ensure_ascii=False, separators=(",", ":"))
    json.dump(eo, open(out("elo_age4.json"), "w"), ensure_ascii=False, separators=(",", ":"))
    model["history_files"]["card_sha256"] = sha(out("card_history_age4_elo.json")); model["history_files"]["elo_sha256"] = sha(out("elo_age4.json"))
    json.dump(model, open(out("learned_model_age4_elo.json"), "w"), ensure_ascii=False, indent=1)
    print(json.dumps(dict(through=through, ext_days=need, card_horses=len(horses), elo_horses=len(el))))


if __name__ == "__main__":
    main()
