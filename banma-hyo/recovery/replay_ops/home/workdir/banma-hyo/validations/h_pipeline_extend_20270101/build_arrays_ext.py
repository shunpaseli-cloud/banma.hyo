#!/usr/bin/env python3
# age_models の horse_arrays.npz / horse_index.csv 相当を 2026年12月30日まで延長して作る（01_build_dataset.py の extras 規則の移植）。
# 既存ファイルは読み取りのみ。出力はこのフォルダ。11月7日以前の行は既存と完全一致を検査する。
import json, re, unicodedata, sys
from collections import defaultdict
from pathlib import Path
import numpy as np, pandas as pd
HERE = Path(__file__).resolve().parent
AM = Path('/workspace/banma_age_models/outputs')
N = lambda s: unicodedata.normalize('NFKC', s or '')
LAD = {'A1':1,'A2':2,'B1':3,'B2':4,'B3':5,'B4':6,'C1':7,'C2':8}
def parse_class(name):
    n = N(name).replace(' ','').replace('\u3000','')
    ms = list(re.finditer(r'([23])歳([A-D])(?:-(\d+))?', n)); m = ms[-1] if ms else None
    if m: return ('Y', 'ABCD'.index(m.group(2))+1 + (int(m.group(3))/20 if m.group(3) else 0.0), m.group(0))
    ms = list(re.finditer(r'([ABC][12]|B[34])(?:-(\d+))?', n)); m = ms[-1] if ms else None
    if m: return ('G', LAD[m.group(1)] + (int(m.group(2))/20 if m.group(2) else 0.0), m.group(0))
    if 'オープン' in n: return ('G', 0.0, 'オープン')
    if '選抜' in n: return (('Y',0.5,'2歳選抜') if '2歳選抜' in n else ('G',0.0,'選抜'))
    if n.endswith('2歳新馬'): return ('Y', 5.0, '2歳新馬')
    return (None, None, None)

D = json.load(open(HERE/'horse_rows_ext.json'))
feats29 = D['features']; age_i = feats29.index('age'); last5_i = feats29.index('last5_fin_mean'); sled_i = feats29.index('sled_weight'); grade_i = feats29.index('is_grade')
CAN = json.load(open(HERE/'canonical_races_ext.json'))
uni_old = [r for r in json.load(open('/workspace/banma_card_horse_score_experiment/races_unified.json')) if r['date'] <= '2026-11-07']
uni_new = []
pc_check = []
for r in CAN:
    if r['date'] < '2026-11-08': continue
    ct, cv, craw = parse_class(r['name'])
    hs = [dict(no=e['umaban'], key=N(e['name'])+'|'+str(e['birth_date']), starter=True, finish=e['finish'],
               status={'finished':'finished','競走中止':'did_not_finish','失格':'disqualified'}[e['status']]) for e in r['entries']]
    uni_new.append(dict(rid=r['race_id'], date=r['date'], name=r['name'], ctype=ct, cval=cv, horses=hs))
# parse_class の検査: 11月1日〜7日を canonical の名前から解析して races_unified と比べる
canby = {r['race_id']: r for r in CAN}
for r in uni_old:
    if r['date'] >= '2026-10-01' and r['rid'] in canby:
        ct, cv, _ = parse_class(canby[r['rid']]['name']); pc_check.append((ct == r['ctype']) and (cv == r['cval']))
uni = uni_old + uni_new
hist = defaultdict(list); class_hist = {}; extras_map = {}
bydate = defaultdict(list)
for r in uni: bydate[r['date']].append(r)
for date in sorted(bydate):
    pending = []
    for race in bydate[date]:
        starters = [h for h in race['horses'] if h.get('starter')]
        for h in starters:
            key = h['key']; H = hist[key]; last = H[-1] if H else None
            form_last1 = last['nf'] if last and last['nf'] is not None else None
            t3s = 0
            for x in reversed(H):
                if x['top3']: t3s += 1
                else: break
            prev_c = class_hist.get(key); class_up = class_down = None
            if prev_c and race.get('ctype') and prev_c[1] == race.get('ctype') and prev_c[2] is not None and race.get('cval') is not None:
                if race['cval'] < prev_c[2]: class_up, class_down = 1.0, 0.0
                elif race['cval'] > prev_c[2]: class_up, class_down = 0.0, 1.0
                else: class_up, class_down = 0.0, 0.0
            extras_map[(race['rid'], int(h['no']))] = dict(form_last1=form_last1, top3_streak=float(t3s), class_up=class_up, class_down=class_down)
        pending.append((race, starters))
    for race, starters in pending:
        n = max(len(starters), 1)
        for h in starters:
            dnf = h.get('status') in ('did_not_finish', 'disqualified') or h.get('finish') is None
            fin = None if dnf else h.get('finish')
            nf = None if dnf else ((n - fin) / (n - 1) if n > 1 else 1.0)
            hist[h['key']].append(dict(nf=nf, top3=(not dnf) and fin <= 3))
            class_hist[h['key']] = (date, race.get('ctype'), race.get('cval'))

def subtype_of(ages):
    ages = [int(a) for a in ages if a is not None]
    if not ages: return 'unknown'
    has2 = any(a <= 2 for a in ages); has3 = any(a == 3 for a in ages); has4 = any(a >= 4 for a in ages)
    if has2 and not has3 and not has4: return 'pure_2'
    if has3 and not has2 and not has4: return 'pure_3'
    if has3 and has4 and not has2: return 'mixed_3_4plus'
    if has2 and (has3 or has4): return 'mixed_2_plus'
    if has4 and not has2 and not has3: return 'pure_O'
    return 'other'
race_ages = defaultdict(list); race_grade = {}
for r in D['rows']:
    a = r['x'][age_i]; race_ages[r['rid']].append(None if a is None else a); race_grade[r['rid']] = r['x'][grade_i]
race_sub = {rid: subtype_of(a) for rid, a in race_ages.items()}
IDX0 = pd.read_csv(AM/'horse_index.csv')
old_layer = dict(zip(IDX0.rid, IDX0.layer))
rows = []
for r in D['rows']:
    rid, u = r['rid'], int(r['u']); x = [np.nan if v is None else float(v) for v in r['x']]
    sub = race_sub[rid]
    if rid in old_layer: layer = old_layer[rid]
    elif sub in ('pure_2','pure_3','mixed_3_4plus','mixed_2_plus'): layer = 'Y'
    elif sub == 'pure_O': layer = 'O_graded' if race_grade[rid] == 1 else 'O_normal'
    else: layer = 'other'
    ex = extras_map.get((rid, u), {})
    fl = ex.get('form_last1'); fl = None if fl is None else float(fl)
    last5 = x[last5_i]
    fs = fl - last5 if (fl is not None and not np.isnan(last5)) else None
    cu = ex.get('class_up'); moist = r['m']; wet = moist is not None and moist >= 1.8
    wx = None if cu is None else (1.0 if (wet and cu == 1.0) else 0.0)
    rows.append(dict(rid=rid, date=r['d'], u=u, mem=int(r['mem']), hs=r['hs'] if r['hs'] is not None else 0, m=moist, y=r['y'], fin=r['fin'], x=x,
                     form_last1=fl, form_slope=fs, top3_streak=ex.get('top3_streak', 0.0), class_up=cu, class_down=ex.get('class_down'), wet_x_class_up=wx,
                     sled=x[sled_i], age=x[age_i], layer=layer, subtype=sub))
by_rid = defaultdict(list)
for i, row in enumerate(rows): by_rid[row['rid']].append(i)
for rid, idxs in by_rid.items():
    bands = defaultdict(list)
    band = lambda a: 'unk' if a is None or np.isnan(a) else ('Y' if a <= 3 else 'O')
    for i in idxs:
        s = rows[i]['sled']
        if not np.isnan(s): bands[band(rows[i]['age'])].append(s)
    means = {b: float(np.mean(v)) for b, v in bands.items() if v}
    for i in idxs:
        b = band(rows[i]['age']); s = rows[i]['sled']
        rows[i]['sled_rel_band'] = float(s - means[b]) if (b in means and not np.isnan(s)) else None
EXN = ['form_last1','form_slope','top3_streak','class_up','class_down','wet_x_class_up','sled_rel_band']
X29 = np.array([r['x'] for r in rows], float)
Xex = np.array([[np.nan if r[k] is None else float(r[k]) for k in EXN] for r in rows], float)
y = np.array([np.nan if r['y'] is None else float(r['y']) for r in rows], float)
arr = dict(X29=X29, Xex=Xex, y=y, u=np.array([r['u'] for r in rows]), mem=np.array([r['mem'] for r in rows]), hs=np.array([r['hs'] for r in rows], float),
           m=np.array([np.nan if r['m'] is None else float(r['m']) for r in rows]), fin=np.array([np.nan if r['fin'] is None else float(r['fin']) for r in rows]))
A0 = np.load(AM/'horse_arrays.npz'); n0 = len(A0['y'])
chk = {k: bool(np.array_equal(np.nan_to_num(arr[k][:n0].astype(float), nan=-9e9), np.nan_to_num(A0[k].astype(float), nan=-9e9))) for k in A0.files}
idx = pd.DataFrame(dict(i=range(len(rows)), rid=[r['rid'] for r in rows], date=[r['date'] for r in rows], u=arr['u'], layer=[r['layer'] for r in rows], subtype=[r['subtype'] for r in rows]))
chk['index'] = bool((idx.iloc[:n0][['rid','date','u','layer','subtype']].values == IDX0[['rid','date','u','layer','subtype']].values).all())
np.savez_compressed(HERE/'horse_arrays_ext.npz', **arr)
idx.to_csv(HERE/'horse_index_ext.csv', index=False)
new = idx.iloc[n0:]
print('old rows', n0, 'new rows', len(new), 'equal', chk)
print('parse_class check Oct-Nov7', sum(pc_check), '/', len(pc_check))
print('new races by layer', new.groupby('layer').rid.nunique().to_dict(), 'class_up nan new', int(np.isnan(Xex[n0:,3]).sum()))
