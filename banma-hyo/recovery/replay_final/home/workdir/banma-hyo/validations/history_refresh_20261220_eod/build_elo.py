"""Rebuild >=4yo Elo/card history through 2026-12-20 with the production builder logic (analysis/age4-elo/build_age4_elo.py).
12/01..12/19 days: official result PDFs (cached) via A.pdf_day_unified; 12/20: NAR RaceMarkTable + verified_results (official PDF res not yet published)."""
import json, sys, os, hashlib, datetime as dt, collections
import numpy as np
sys.path.insert(0, "/workspace/banma_shadow/scripts")
import shadow_pre as S, age4_data as A, age4_pre as AP
sys.path.insert(0, "/workspace/banma_fieldlevel/scripts"); import fl_features as F
FRONT='/home/workdir/banma-hyo/validations/sel_pick_deploy_20261217/repo/frontend'
sys.path.insert(0, os.path.join(FRONT, "analysis/card-score-age4")); import fit_and_export as FE
OUT='history_out/'
def elo_state(races):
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

def export(hist, D, tag):
    through = max(r["date"] for r in hist)
    keep = (FE.d2(through) - dt.timedelta(days=400)).isoformat()
    horses = FE.summary(hist, D, scratch_keep_from=keep)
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
    json.dump(ch, open(OUT+f"card_history_age4_elo_{tag}.json","w"), ensure_ascii=False, separators=(",", ":"))
    json.dump(eo, open(OUT+f"elo_age4_{tag}.json","w"), ensure_ascii=False, separators=(",", ":"))
    return through

cardsl = json.load(open(FRONT+"/src/data/races_from_pdf.json"))
uni, birth = A.load_base()
ver = json.load(open('backup_before/verified_results.json'))["races"]
names = {k: v.get("race_name") for k, v in ver.items()}

def pdf_days(D, cards):
    bydate = {}
    for rid, c in cards.items(): bydate.setdefault(c["race_date"], {})[rid] = c
    res_ext, days = A.res_extension(D)
    need = sorted(d for d in bydate if A.BASE_THROUGH < d < D)
    ext = []
    for d in need:
        if d not in days: raise SystemExit(f"missing pdf day {d}")
        ext += A.pdf_day_unified(d, days[d], bydate[d], res_ext, birth, names)
    return ext, need

# --- reproduction check of r20261219 (target 2026-12-20)
cards20 = AP.card_cache(cardsl, "2026-12-20")
ext, need = pdf_days("2026-12-20", cards20)
hist19 = [r for r in uni if r["date"] < "2026-12-20"] + [r for r in ext if r["date"] < "2026-12-20"]
print('repro days', need, 'through', export(hist19, "2026-12-20", "repro_r20261219"))
for a,b in [("card_history_age4_elo_repro_r20261219.json","backup_before/card_history_age4_elo_r20261219.json"),("elo_age4_repro_r20261219.json","backup_before/elo_age4_r20261219.json")]:
    ja=json.load(open(OUT+a)); jb=json.load(open(b))
    print(a, 'identical content:', ja==jb, 'bytes equal:', open(OUT+a,'rb').read()==open(b,'rb').read())

# --- through 2026-12-20 (target 2026-12-21)
cards21 = AP.card_cache(cardsl, "2026-12-21")
ext, need = pdf_days("2026-12-21", cards21)
print('days <12/21 from pdf:', need)
marks = json.load(open('marks_1220.json'))
cards_1220 = {r['race_id']: r for r in json.load(open('backup_before/racecard_2026-12-20.json'))['races']}
day20 = []
for rid in sorted(cards_1220):
    c = cards_1220[rid]; m = marks[rid]
    vfin = {f['umaban']: f for f in ver[rid]['finishes']}
    ctype, cval = A.parse_class(c.get("name") or "")
    if ctype is None and names.get(rid): ctype, cval = A.parse_class(names[rid])
    hs = []
    for e in sorted(c["entries"], key=lambda e: e["umaban"]):
        n = e["umaban"]; mm = m[str(n)]
        assert A.nk(mm['name']) == A.nk(e['name'])
        st = vfin[n]['status']
        status = {"finished":"finished","dnf":"did_not_finish","disqualified":"disqualified","cancelled":"withdrawn","excluded":"excluded"}[st]
        starter = st in ("finished","dnf","disqualified")
        fin = mm['finish'] if st == "finished" else None
        if st == "finished": assert fin == vfin[n]['finish']
        k, b = A.key_for(e["name"], e["age"], c["race_date"], birth)
        hs.append(dict(no=n, key=k, age=e["age"], sex=e["sex"] if e["sex"] != "セ" else "セン", birth=b, w=e["sled_weight"], jockey=e.get("jockey"), finish=fin, status=status, starter=starter, popularity=None))
    day20.append(dict(rid=rid, date="2026-12-20", name=c.get("name"), ctype=ctype, cval=cval, craw=None, horses=hs, trifecta=[], tri_yen=[], pdf_verified=None, src="ext_nar_mark"))
hist20 = [r for r in uni if r["date"] < "2026-12-21"] + [r for r in ext if r["date"] < "2026-12-21"] + day20
print('12/20 races', len(day20), 'through', export(hist20, "2026-12-21", "r20261220"))
json.dump(day20, open('day20_unified.json','w'), ensure_ascii=False, indent=1)
# compare keys with unified ext card rows for 12/20 (birth keys)
u = {r['rid']: r for r in json.load(open('../k_top3mass_forward_20261220/work/races_unified_ext.json'))}
bad = [(r['rid'], h['no'], h['key'], [x['key'] for x in u[r['rid']]['horses'] if x['no']==h['no']]) for r in day20 for h in r['horses'] if h['key'] not in [x['key'] for x in u[r['rid']]['horses'] if x['no']==h['no']]]
print('birth key mismatches vs unified ext:', bad)
