#!/usr/bin/env python3
"""ばん馬表 H_prev_all3 ≥4歳平場（凍結 O_H50 ＋ class_up 前日帯補正 ＋ PL 3頭BOX）の毎朝スコア。再学習なし。
（1月1日21:30の /home/workdir 消失後に /workspace 上へ作り直した版）

usage:
  python3 age4flat_daily.py --date 2027-01-03 [--yhat 2.27] [--card-dir DIR] [--official-json F ...] [--fetch-official] [--out PATH]

- 出走表: fetch_racecard_kit.py の出力（DIR/entries_YYYYMMDD.csv）。既定 DIR = age4flat_lambda2/racecard/YYYYMMDD
- 前日までの結果: races_unified.json（〜11月8日）＋ 公式月次JSON（tables 形式）。既定で age4flat_lambda2/official/obihiro_2026_11.json・_12.json を読み、
  追加の結果（例: 2027年1月分）は --official-json で渡す。--fetch-official は対象日の前日を含む月の月次ZIPを official_daily/ に取得（任意）
- yhat: --yhat 指定があればそれ。無ければ 0.777+0.485*L+0.322*log1p(P0)（L=前の開催日の最終Rの公式水分, P0=Open-Meteo 前日発行予報; P0取得失敗時は yhat=L）
- 対象レース: 出走表 layer=O_normal、または「ばんえい記念まであと○日」等のカウントダウン平場（出走表では O_graded）。全頭4歳以上（pure_O）に限る
- 出力: 既定 /workspace/banma-hyo/ops/h_daily/out/YYYYMMDD/age4flat_scores.csv（＋ .meta.json）。同名ファイルがあれば上書きせず終了コード3
- 仮判定: 前日(対象日−1日)の出走表が card-root にあるのに、その日の結果が取り込まれていなければ provisional=True（「暫定」列・meta・ログに明記）
"""
import sys, os, json, re, math, argparse, itertools, collections, unicodedata, urllib.request, datetime as dt, importlib.util
from pathlib import Path
import numpy as np, pandas as pd
HERE = Path(__file__).resolve().parent
sys.path.insert(0, "/workspace/banma_card_horse_score_experiment"); import pipeline as P
sys.path.insert(0, "/workspace/banma_fieldlevel/scripts"); import fl_features as FL
FEATS = P.F1 + ["R5_elo_0", "R5_elo_1"]
BAND_COEF = [0.7770628077596384, 0.48529863341640816, 0.3223385080660951]
CU_COEF = 0.605
DEFAULT_OFFICIAL = [str(HERE / 'official' / 'obihiro_2026_11.json'), str(HERE / 'official' / 'obihiro_2026_12.json')]
N = lambda s: unicodedata.normalize('NFKC', s or '')
LAD = {'A1': 1, 'A2': 2, 'B1': 3, 'B2': 4, 'B3': 5, 'B4': 6, 'C1': 7, 'C2': 8}
def parse_class(name):   # build_dataset.py と同一
    n = N(name).replace(' ', '').replace('\u3000', '')
    ms = list(re.finditer(r'([23])歳([A-D])(?:-(\d+))?', n)); m = ms[-1] if ms else None
    if m: return ('Y', 'ABCD'.index(m.group(2)) + 1 + (int(m.group(3)) / 20 if m.group(3) else 0.0), m.group(0))
    ms = list(re.finditer(r'([ABC][12]|B[34])(?:-(\d+))?', n)); m = ms[-1] if ms else None
    if m: return ('G', LAD[m.group(1)] + (int(m.group(2)) / 20 if m.group(2) else 0.0), m.group(0))
    if 'オープン' in n: return ('G', 0.0, 'オープン')
    if '選抜' in n: return (('Y', 0.5, '2歳選抜') if '2歳選抜' in n else ('G', 0.0, '選抜'))
    if n.endswith('2歳新馬'): return ('Y', 5.0, '2歳新馬')
    return (None, None, None)
def is_countdown(name): n = N(name); return ('まであと' in n) or ('カウントダウン' in n)
def num(s):
    s = N(str(s)); s = re.sub(r'^[☆★△▲◇]\s*', '', s)
    return float(s) if re.fullmatch(r'\d+(?:\.\d+)?', s) else None
def log(*a): print("[age4flat_daily]", *a, flush=True)
ST = {'finished': 'finished', '競走中止': 'did_not_finish', '失格': 'disqualified'}

def load_history(official_jsons):
    """races_unified.json ＋ 公式月次JSON（取消・除外・取止めは除き、完走/中止/失格のみ。未実施レースは除く）。
    戻り値: races(unified形式), moist{rid:(date, race_no, 公式馬場水分)}, added(追加rid), raw_racelist{rid:racelist行}"""
    U = json.load(open("/workspace/banma_card_horse_score_experiment/races_unified.json")); have = {r['rid'] for r in U}; moist = {}
    out = list(U); added = []; raw = {}
    for path in official_jsons:
        d = json.load(open(path)); R = {}; Hh = collections.defaultdict(dict); Pp = collections.defaultdict(list)
        key = lambda r: r['競走年月日'] + f"-R{int(r['レース番号']):02d}"
        for r in d['tables']['racelist']: R[key(r)] = r
        for e in d['tables']['horselist']: Hh[key(e)][int(e['馬番'])] = e
        for p in d['tables']['payback']: Pp[key(p)].append(p)
        for rid, r in sorted(R.items()):
            date = rid[:4] + '-' + rid[4:6] + '-' + rid[6:8]
            hs = []
            for n, e in sorted(Hh[rid].items()):
                f = int(e['着順']) if str(e['着順']).isdigit() else None; st = 'finished' if f is not None else str(e['着差']).strip()
                if st not in ST: continue
                hs.append(dict(no=n, key=N(e['馬名']) + '|' + str(e['生年月日']), age=int(num(e['齢'])), sex={'セン': 'セ'}.get(e['性'], e['性']), birth=str(e['生年月日']), w=num(e['負担重量']),
                               jockey=e['騎手名'], finish=f, status=ST[st], starter=True, popularity=None))
            if not hs or all(h['finish'] is None for h in hs): continue
            moist[rid] = (date, int(r['レース番号']), num(r['馬場'])); raw[rid] = r
            if rid in have: continue
            pays = []
            for p in Pp[rid]:
                c = [num(p[f'３連単組番馬番{i}']) for i in (1, 2, 3)]; a = num(p['３連単払戻金（円）'])
                if all(v is not None for v in c) and a is not None: pays.append(([int(x) for x in c], a))
            nm = r.get('レース名') or r.get('競走名') or ''
            ct, cv, craw = parse_class(nm)
            out.append(dict(rid=rid, date=date, name=nm, ctype=ct, cval=cv, craw=craw, horses=hs, trifecta=[c for c, _ in pays], tri_yen=[a for _, a in pays],
                            pdf_verified=None, src='official_json:' + Path(path).name)); have.add(rid); added.append(rid)
    out.sort(key=lambda x: (x['date'], x['rid']))
    return out, moist, added, raw

def fetch_official_month(y, m):
    spec = importlib.util.spec_from_file_location('fom', '/workspace/banma_confidence_backtest_2023_2026/fetch_official_monthly.py')
    src = open(spec.origin).read().split("if __name__=='__main__':")[0]
    od = HERE / 'official_daily'; od.mkdir(exist_ok=True); (od / 'cache').mkdir(exist_ok=True)
    g = {'__file__': str(od / 'fetch_official_monthly.py')}; exec(compile(src, 'fom', 'exec'), g); res = g['month'](y, m)
    f = od / f'obihiro_{y}_{m:02d}.json'; return str(f) if f.exists() else None, res

def p0_fetch(day):
    u = ('https://previous-runs-api.open-meteo.com/v1/forecast?latitude=42.917397&longitude=143.1454&hourly=precipitation_previous_day1'
         f'&timezone=Asia%2FTokyo&start_date={day}&end_date={day}')
    try:
        j = json.load(urllib.request.urlopen(urllib.request.Request(u, headers={'User-Agent': 'banma-hyo-band-prevday'}), timeout=30))
        v = [x for t, x in zip(j['hourly']['time'], j['hourly']['precipitation_previous_day1']) if t[:10] == day]
        return (round(sum(v), 4), u) if len(v) == 24 and all(x is not None for x in v) else (None, u)
    except Exception as e: return None, u + ' ERR ' + repr(e)
def yhat_of(L, P0): return BAND_COEF[0] + BAND_COEF[1] * L + BAND_COEF[2] * math.log1p(P0) if P0 is not None else float(L)

def class_up_map(races):   # age4ClassUpWet.js 定義（前走同系統で今回cvalが小さい=1, 同じ/降級=0, 前走なし/系統違い=NaN）
    last = {}; out = {}; byd = collections.defaultdict(list)
    for r in races: byd[r['date']].append(r)
    for d in sorted(byd):
        for r in byd[d]:
            for h in r['horses']:
                if not h['starter']: continue
                L = last.get(h['key'])
                out[(r['rid'], h['no'])] = np.nan if (L is None or not r['ctype'] or L[0] != r['ctype']) else (1.0 if r['cval'] < L[1] else 0.0)
        for r in byd[d]:
            for h in r['horses']:
                if h['starter'] and h.get('w') is not None and h.get('age') is not None: last[h['key']] = (r['ctype'], r['cval'])
    return out
def zin(v):
    v = np.asarray(v, float); ok = np.isfinite(v)
    if ok.sum() < 2: return np.zeros(len(v))
    m = v[ok].mean(); s = v[ok].std(); return np.where(ok, (v - m) / s, 0.0) if s > 0 else np.zeros(len(v))
def wv(y): return 0.0 if y is None else (0.5 if y >= 2.5 else (0.25 if y >= 1.8 else 0.0))
PERM = list(itertools.permutations(range(3)))
def plbox(s):
    s = np.asarray(s, float); p = np.exp(s - s.max()); p /= p.sum(); best = None; bv = -1
    for c in itertools.combinations(range(len(s)), 3):
        t = sum(p[c[a]] * p[c[b]] / (1 - p[c[a]]) * p[c[x]] / (1 - p[c[a]] - p[c[b]]) for a, b, x in PERM)
        if t > bv: bv = t; best = c
    return best
def attach_fl(fe, rel):
    cols = [c for cand in FL.CANDS for c in FL.colnames(cand)]
    for r in fe:
        for x in r['rows']:
            dd = rel[(r['rid'], int(x['no']))]
            for k, v in zip(cols, [v for cand in FL.CANDS for v in dd[cand]]): x['f'][k] = v
def card_races(C, hist, day):
    birth = collections.defaultdict(set)
    for r in hist:
        for h in r['horses']: birth[N(h['key'].split('|')[0])].add(h['birth'])
    C = C[C.change_info.isna() | ~C.change_info.astype(str).str.contains('取消|除外|取止')]
    races = []; nob = amb = 0; layer = {}
    for rid, g in C.groupby('rid', sort=True):
        hs = []
        for _, e in g.iterrows():
            nm = N(e['name']); bs = birth.get(nm, set())
            b = next(iter(bs)) if len(bs) == 1 else 'None'; nob += len(bs) == 0; amb += len(bs) > 1
            hs.append(dict(no=int(e.umaban), key=nm + '|' + b, age=int(e.age), sex=e.sex, birth=b, w=float(e.sled_weight), jockey=e.jockey, finish=None, status='finished', starter=True, popularity=None))
        nm = g.race_name.iloc[0]; ct, cv, craw = parse_class(nm)
        lay = g.layer.iloc[0]; layer[rid] = ('O_normal(countdown)' if (lay == 'O_graded' and is_countdown(nm)) else lay)
        races.append(dict(rid=rid, date=day, name=nm, ctype=ct, cval=cv, craw=craw, horses=hs, trifecta=[], tri_yen=[], pdf_verified=None, src='racecard'))
    return races, layer, nob, amb

def main():
    ap = argparse.ArgumentParser(); ap.add_argument('--date', required=True); ap.add_argument('--yhat', type=float); ap.add_argument('--card-dir')
    ap.add_argument('--card-root', default=str(HERE / 'racecard')); ap.add_argument('--official-json', nargs='*', default=[]); ap.add_argument('--no-default-official', action='store_true')
    ap.add_argument('--fetch-official', action='store_true'); ap.add_argument('--out'); ap.add_argument('--model', default=str(HERE / 'frozen_model_oct_nov2026.json')); ap.add_argument('--model-month', default='2026-11')
    a = ap.parse_args(); day = a.date; tag = day.replace('-', ''); prevday = (dt.date.fromisoformat(day) - dt.timedelta(days=1)).isoformat(); ptag = prevday.replace('-', '')
    out = Path(a.out) if a.out else Path(f"/workspace/banma-hyo/ops/h_daily/out/{tag}/age4flat_scores.csv"); meta_p = out.with_suffix('.meta.json')
    if out.exists() or meta_p.exists(): log("出力が既に存在するため上書きせず停止:", out); sys.exit(3)
    card_dir = Path(a.card_dir) if a.card_dir else Path(a.card_root) / tag
    C = pd.read_csv(card_dir / f"entries_{tag}.csv")
    offs = ([] if a.no_default_official else list(DEFAULT_OFFICIAL)) + list(a.official_json); fetch_info = None
    if a.fetch_official:
        pd_ = dt.date.fromisoformat(prevday); f, fetch_info = fetch_official_month(pd_.year, pd_.month)
        if f: offs.append(f)
    hist, moist, added, _ = load_history(offs)
    hist = [r for r in hist if r['date'] < day]
    log("履歴", len(hist), "R / 最終開催日", max(r['date'] for r in hist), "/ 公式JSONから追加", len(added), "R")
    prev_card = (Path(a.card_root) / ptag / f"entries_{ptag}.csv").exists() or any(Path(a.card_root).glob(f"*{ptag}*/entries_{ptag}.csv"))
    have_prev = any(r['date'] == prevday for r in hist)
    provisional = bool(prev_card and not have_prev)
    races, layer, nob, amb = card_races(C, hist, day)
    AL = sorted(hist + races, key=lambda x: (x['date'], x['rid']))
    fe = [r for r in P.build_features(AL) if r['date'] == day]; base, rel = FL.build(AL); cu = class_up_map(AL)
    ml = {}
    for rid, (d, n, m) in sorted(moist.items(), key=lambda x: (x[1][0], x[1][1])):
        if m is not None and d < day: ml[d] = m
    prev_meet = max(ml); L = ml[prev_meet]
    if a.yhat is not None: yh = a.yhat; P0 = None; p0src = 'not used (--yhat given)'; formula = '--yhat'
    else:
        P0, p0src = p0_fetch(day); yh = yhat_of(L, P0); formula = 'const+b*L+c*log1p(P0)' if P0 is not None else 'L_only (P0 unavailable)'
    w = wv(yh)
    MJ = json.load(open(a.model))[a.model_month]; mu, sd, beta = (np.array(MJ[k]) for k in ('mu', 'sd', 'beta')); assert MJ['feats'] == FEATS
    note = f"仮: {prevday} の結果未反映（前日の出走表はあるが結果が未取り込み）・水分も前の開催日 {prev_meet} 基準" if provisional else ""
    rows = []; scored = []
    tgt = [r for r in fe if layer.get(r['rid']) in ('O_normal', 'O_normal(countdown)') and r['rtype'] == 'pure_O']; attach_fl(tgt, rel)
    for r in tgt:
        u = [x['no'] for x in r['rows']]; sc = ((np.array([[x['f'][k] for k in FEATS] for x in r['rows']]) - mu) / sd) @ beta
        c = np.array([cu[(r['rid'], no)] for no in u]); fin = sc - CU_COEF * w * zin(c); bx = sorted(u[j] for j in plbox(fin)); rk = np.argsort(-fin).argsort() + 1
        scored.append(dict(rid=r['rid'], layer=layer[r['rid']], box=bx))
        for j, no in enumerate(u):
            rows.append(dict(日付=day, レース=r['rid'], 馬=no, スコア=round(float(fin[j]), 6), 順位=int(rk[j]), BOXの3頭='-'.join(map(str, bx)), O_H50基礎=round(float(sc[j]), 6), class_up=c[j],
                             水分_前日帯yhat=round(yh, 4), 補正重み=w, 暫定=note))
    out.parent.mkdir(parents=True, exist_ok=True)
    pd.DataFrame(rows).to_csv(out, index=False, encoding='utf-8-sig')
    meta = dict(date=day, created_at=dt.datetime.now(dt.timezone(dt.timedelta(hours=9))).isoformat(), output=str(out), races=len(scored), horses=len(rows), scored=scored,
                skipped={rid: l for rid, l in layer.items() if rid not in {s['rid'] for s in scored}}, provisional=provisional, provisional_note=note,
                history_last_date=max(r['date'] for r in hist), official_json=offs, official_added_races=len(added), fetch_official=str(fetch_info)[:500] if fetch_info else None,
                moisture=dict(prev_meeting=prev_meet, L=L, P0_mm=P0, P0_source=p0src, yhat=yh, formula=formula, weight=w), birth_unmatched=nob, birth_ambiguous=amb,
                model=dict(path=a.model, month=a.model_month, frozen=True, n_train=MJ['n_train']), card_dir=str(card_dir),
                rules="O_H50(2026-11 frozen) - 0.605*w(yhat)*z_in_race(class_up); w=0.5 if yhat>=2.5, 0.25 if >=1.8; PL 3-horse BOX; countdown races (O_graded in card, 'まであと') treated as O_normal")
    json.dump(meta, open(meta_p, 'w'), ensure_ascii=False, indent=1)
    log("出力", out, "レース", len(scored), "頭", len(rows), "yhat", round(yh, 4), "重み", w, "L", L, "(", prev_meet, ") P0", P0)
    if provisional: log("【仮の値】", note)
if __name__ == '__main__': main()
