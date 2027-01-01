#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""本番アプリ特徴量のリーク検査用データ作成。
研究用コーパス A_horses / A_races（2019〜2026年）から、本番 frontend/src/data と同じ形式の履歴ファイルを作る。
variant=full: 全期間。variant=cut, D: 開催日 D より前の結果だけ（D 以降の結果は入れない）。
D 当日の出走表（カード）は結果を含めずに cards_D.json として別に作る。
出力: work/prod/data_<variant>/ （新規のみ）
"""
import os, sys, json, re, unicodedata
import numpy as np, pandas as pd

BASE = '/home/workdir/banma-hyo/validations/leak_check_20270101'
SRC = '/home/workdir/banma-hyo/validations/baseline_backfill_2019_2022_lambda2'
PRODDATA = f'{BASE}/prod_copy/src/data'
WX = '/home/workdir/banma-hyo/validations/prod_publish_20270102/repo/frontend/analysis/moisture_v2/training_weather_daily.json'

A = pd.read_pickle(f'{SRC}/A_horses.pkl'); R = pd.read_pickle(f'{SRC}/A_races.pkl')
R['date'] = R.date.astype(str)
A = A.merge(R[['rid', 'date', 'name', 'kind']].rename(columns={'name': 'race_name'}), on='rid', how='left')
A['starter'] = A.status.isin(['finished', 'dnf', 'disqualified'])
GRADE = json.load(open(f'{PRODDATA}/grade_races.json'))
KW = [unicodedata.normalize('NFKC', k) for k in GRADE.get('name_keywords', [])]
GD = set(str(x) for x in GRADE.get('dates', []))

def nk(s): return unicodedata.normalize('NFKC', str(s if s is not None else ''))
def is_graded_name(rid, name, kind):
    n = nk(name)
    return kind == '重賞' or bool(re.search(r'BG[123]', n)) or any(k in n for k in KW) or rid[:8] in GD

# cardScoreAge4.parseClass と同じ
LAD = {'A1': 1, 'A2': 2, 'B1': 3, 'B2': 4, 'B3': 5, 'B4': 6, 'C1': 7, 'C2': 8}
def parse_class(name):
    n = re.sub(r'[\s\u3000]', '', nk(name))
    n = re.sub(r'[\u2212\u2010-\u2015\uFF0D]', '-', n)
    ms = list(re.finditer(r'([23])歳([A-D])(?:-(\d+))?', n)); m = ms[-1] if ms else None
    if m: return ('Y', 'ABCD'.index(m.group(2)) + 1 + (int(m.group(3)) / 20 if m.group(3) else 0))
    ms = list(re.finditer(r'([ABC][12]|B[34])(?:-(\d+))?', n)); m = ms[-1] if ms else None
    if m: return ('G', LAD[m.group(1)] + (int(m.group(2)) / 20 if m.group(2) else 0))
    if 'オープン' in n: return ('G', 0.0)
    if '選抜' in n: return ('Y', 0.5) if '2歳選抜' in n else ('G', 0.0)
    if n.endswith('2歳新馬'): return ('Y', 5.0)
    return (None, None)

def fnum(v):
    try:
        f = float(v)
        return None if not np.isfinite(f) else f
    except Exception:
        return None

def build(variant, D=None):
    out = f'{BASE}/work/prod/data_{variant}'
    if os.path.exists(out):
        print('exists', out); return out
    os.makedirs(out)
    if D is None:
        H = A.copy(); RR = R.copy()
    else:
        H = A[A.date < D].copy(); RR = R[R.date < D].copy()
    H = H.sort_values(['rid', 'umaban'])
    starters = H[H.starter]
    # results_from_pdf.json（prevFinish.js / learnScore.js の馬体重履歴）
    races = {}
    for rid, g in starters.groupby('rid', sort=True):
        rows = []
        for h in g.itertuples():
            fin = int(h.finish) if (h.status == 'finished' and fnum(h.finish) is not None) else None
            rows.append(dict(finish=fin, gate=int(h.gate) if fnum(h.gate) is not None else None, umaban=int(h.umaban), name=h.name,
                             sex=h.sex, age=int(h.age) if fnum(h.age) is not None else None,
                             sled_weight=fnum(h.sled), body_weight=fnum(h.body_weight)))
        races[rid] = rows
    through = max(RR.date) if len(RR) else None
    json.dump({'meta': {'source': 'leak_check corpus', 'variant': variant, 'through': through}, 'races': races, 'trio_payouts': {}, 'win_payouts': {}},
              open(f'{out}/results_from_pdf.json', 'w'), ensure_ascii=False)
    json.dump({'schema': 'supplement', 'races': {}}, open(f'{out}/body_weight_history_supplement.json', 'w'))
    # jockey_history.json
    horses = sorted(set(H.name.dropna())); jockeys = sorted(set(j for j in H.jockey.dropna() if isinstance(j, str) and j))
    hi = {h: i for i, h in enumerate(horses)}; ji = {j: i for i, j in enumerate(jockeys)}
    jr = {}
    for rid, g in starters.groupby('rid', sort=True):
        rows = []
        for h in g.itertuples():
            fin = int(h.finish) if (h.status == 'finished' and fnum(h.finish) is not None) else 0
            rows.append([hi[h.name], ji.get(h.jockey, -1) if isinstance(h.jockey, str) else -1, fin])
        jr[rid] = [len(g), rows]
    json.dump({'schema': 'banma-jockey-history-v1', 'through': through, 'horses': horses, 'jockeys': jockeys, 'races': jr},
              open(f'{out}/jockey_history.json', 'w'), ensure_ascii=False)
    # y_signals_history.json
    yr = {}; ys = {}
    for rid, g in starters.groupby('rid', sort=True):
        ct, cv = parse_class(g.race_name.iloc[0]); yr[rid] = [ct, cv]
        n = len(g)
        for h in g.itertuples():
            fin = int(h.finish) if (h.status == 'finished' and fnum(h.finish) is not None) else 0
            ys.setdefault(h.name, []).append([rid, fin, n])
    json.dump({'version': 1, 'through': through, 'races': yr, 'starts': ys}, open(f'{out}/y_signals_history.json', 'w'), ensure_ascii=False)
    # card_history_age4.json（cardScoreAge4 / age4Elo 用）
    field = starters.groupby('rid').size()
    ch = {}
    for h in H.sort_values(['date', 'rid']).itertuples():
        key = nk(h.name)
        e = ch.setdefault(key, {'b': str(h.birth), 'n': 0, 'bt': None, 'h': [], 's': [], '_births': set()})
        e['_births'].add(str(h.birth))
        if not h.starter:
            e['s'].append(h.date); continue
        n = int(field[h.rid]); fin_ok = h.status == 'finished' and fnum(h.finish) is not None
        ct, cv = parse_class(h.race_name)
        nf = ((h.finish - 1) / (n - 1) if n > 1 else 0.5) if fin_ok else 1.0
        win = 1 if fin_ok and h.finish == 1 else 0
        top3 = 1 if fin_ok and h.finish <= 3 else 0
        sl = fnum(h.sled)
        e['n'] += 1
        if top3 and sl is not None:
            e['bt'] = sl if e['bt'] is None else max(e['bt'], sl)
        e['h'].append([h.date, nf, win, top3, sl, ct, cv, 0 if fin_ok else 1])
    for k, e in ch.items():
        e['h'] = e['h'][-5:]
        e['s'] = e['s'][-60:]
        e.pop('_births')
    json.dump({'schema': 'card-history-age4-v1', 'history_through': through, 'horses': ch}, open(f'{out}/card_history_age4.json', 'w'), ensure_ascii=False)
    # elo_age4.json（stageB と同じ多頭 Elo、K=24、R0=1500、日単位で更新）
    elo = {}; eh = {}
    S = starters.copy()
    for d, gd in S.groupby('date', sort=True):
        new = {}
        for rid, g in gd.groupby('rid', sort=True):
            g = g.sort_values('umaban'); n = len(g)
            if n < 2: continue
            keys = list(zip(g.name.map(lambda s: nk(s).replace(' ', '').replace('\u3000', '')), g.birth.astype(str)))
            Rr = np.array([elo.get(k, 1500.0) for k in keys])
            fin_ok = (g.status == 'finished').values & g.finish.notna().values
            rk = np.where(fin_ok, g.finish.values.astype(float), n + 1)
            for i in range(n):
                oth = np.arange(n) != i
                Sc = (np.sum(rk[oth] > rk[i]) + 0.5 * np.sum(rk[oth] == rk[i])) / (n - 1)
                Ee = np.mean(1 / (1 + 10 ** ((Rr[oth] - Rr[i]) / 400)))
                new[keys[i]] = Rr[i] + 24.0 * (Sc - Ee)
        elo.update(new)
    for (nm, b), v in elo.items():
        eh.setdefault(nm, []).append([b, v])
    json.dump({'schema': 'elo-age4-v1', 'history_through': through, 'k': 24.0, 'r0': 1500.0, 'horses': eh}, open(f'{out}/elo_age4.json', 'w'), ensure_ascii=False)
    # graded_form_history_age4.json
    gh = {}
    for h in S.sort_values(['date', 'rid']).itertuples():
        key = nk(h.name); n = int(field[h.rid]); fin_ok = h.status == 'finished' and fnum(h.finish) is not None
        e = gh.setdefault(key, {'b': str(h.birth), 'n': 0, 'wins': 0, 'graded_n': 0, 'h': []})
        gr = 1 if is_graded_name(h.rid, h.race_name, h.kind) else 0
        nf = ((h.finish - 1) / (n - 1) if n > 1 else 0.5) if fin_ok else None
        e['n'] += 1; e['wins'] += int(fin_ok and h.finish == 1); e['graded_n'] += gr
        e['h'].append([h.date, int(h.finish) if fin_ok else None, nf, int(fin_ok and h.finish == 1), int(fin_ok and h.finish <= 3), n, gr, 0 if fin_ok else 1])
    for e in gh.values(): e['h'] = e['h'][-40:]
    json.dump({'schema': 'graded-form-history-age4-v1', 'history_through': through, 'horses': gh}, open(f'{out}/graded_form_history_age4.json', 'w'), ensure_ascii=False)
    # official_recent_form.json（prevBigLossBoostAge4 用）
    fr = {}
    for rid, g in H.groupby('rid', sort=True):
        st = g[g.starter]
        runs = []
        for h in g.itertuples():
            if h.starter:
                fin_ok = h.status == 'finished' and fnum(h.finish) is not None
                runs.append([h.name, int(h.finish)] if fin_ok else [h.name, None, 'dnf'])
            else:
                runs.append([h.name, None, 'withdrawn'])
        fr[rid] = [rid[2:8], int(rid[-2:]), None, len(st), runs]
    json.dump({'meta': {'variant': variant}, 'races': fr}, open(f'{out}/official_recent_form.json', 'w'), ensure_ascii=False)
    json.dump({'races': {}}, open(f'{out}/verified_results.json', 'w'))
    # weather（アーカイブ日次。本番の weather_obihiro.json と同じキーに変換）
    W = json.load(open(WX))['days']
    days = {d: {'precip': v.get('precipitation_sum'), 'rh': v.get('relative_humidity_2m_mean'), 'et0': v.get('et0_fao_evapotranspiration')} for d, v in W.items()}
    json.dump({'source': 'training_weather_daily archive', 'days': days}, open(f'{out}/weather_obihiro.json', 'w'))
    if D is not None:
        days2 = {d: v for d, v in days.items() if d < D}
        json.dump({'source': 'training_weather_daily archive, dates < D removed D and later', 'days': days2}, open(f'{out}/weather_obihiro_beforeD.json', 'w'))
    print('built', out, 'through', through, 'races', len(races))
    return out

def build_cards(D):
    p = f'{BASE}/work/prod/cards_{D}.json'
    if os.path.exists(p): return p
    Rd = R[R.date == D]; Hd = A[(A.date == D) & A.starter]
    cards = []
    for r in Rd.sort_values('race_no').itertuples():
        ents = []
        for h in Hd[Hd.rid == r.rid].sort_values('umaban').itertuples():
            ents.append(dict(gate=int(h.gate) if fnum(h.gate) is not None else None, umaban=int(h.umaban), name=h.name,
                             sled_weight=fnum(h.sled), jockey=h.jockey if isinstance(h.jockey, str) else None, weight_reduction=None,
                             sex=h.sex, age=int(h.age) if fnum(h.age) is not None else None, status=None,
                             race_id=r.rid, horse_id=f'{r.rid}-{int(h.umaban):02d}'))
        pt = str(r.post_time) if r.post_time is not None else None
        if pt and len(pt) == 4 and ':' not in pt: pt = pt[:2] + ':' + pt[2:]
        cards.append(dict(race_id=r.rid, race_date=D, race_no=int(r.race_no), name=r.race_name, post_time=pt, entries=ents))
    json.dump(cards, open(p, 'w'), ensure_ascii=False)
    return p

if __name__ == '__main__':
    os.makedirs(f'{BASE}/work/prod', exist_ok=True)
    build('full')
    for D in json.load(open(f'{BASE}/sample_dates.json'))['dates']:
        build('cut_' + D, D); build_cards(D)
