#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""各出走の単勝オッズ・人気をローカル既存データから収集（読み取り専用入力）。出力はこのフォルダのみ。"""
import json, re, glob, os, collections
import pandas as pd, numpy as np
OUT = os.path.dirname(os.path.abspath(__file__))
C = '①②③④⑤⑥⑦⑧⑨⑩⑪⑫⑬⑭⑮⑯⑰⑱⑲⑳'
PAT = re.compile(r'([\d,]+)\s*([%s])\s+(\d+\.\d)' % C)
rows = []
src_count = collections.Counter()
# 1) clean_results
j = json.load(open('/workspace/banma_official_pdf_audit_2023_onward/clean_results_2023_onward.json'))
targets = json.load(open('/workspace/banma_upset_favorite_deviation/umanity_targets.json'))
rid_of = {c: r for c, r, k in targets}
def parse_umanity(path):
    s = open(path, encoding='utf-8', errors='replace').read()
    i = s.find('通過順'); jj = s.find('払戻金', i)
    if i < 0 or jj < 0: return None
    out = {}
    for tr in re.findall(r'<tr[^>]*>(.*?)</tr>', s[i:jj], flags=re.S):
        cells = [re.sub(r'\s+', '', re.sub(r'<[^>]+>', '', c)) for c in re.findall(r'<td[^>]*>(.*?)</td>', tr, flags=re.S)]
        if len(cells) < 12 or not cells[2].isdigit(): continue
        no = int(cells[2]); odds = cells[10]; pop = cells[11]
        out[no] = (float(odds) if re.fullmatch(r'\d+\.\d', odds) else None, int(pop) if pop.isdigit() else None)
    return out
for z in j['races']:
    if z['status'] != 'final': continue
    hs = z['horses']
    haspdf = any(h.get('pdf_raw_row') for h in hs)
    u = None
    if not haspdf:
        fn = f"/workspace/banma_upset_favorite_deviation/umanity_cache/{rid_of.get(z['canonical_id'])}.html"
        if os.path.exists(fn): u = parse_umanity(fn)
    for h in hs:
        odds = None; src = None
        if haspdf:
            m = PAT.search(h.get('pdf_raw_row') or '')
            if m: odds = float(m.group(3)); src = 'official_pdf_raw_row'
        elif u and h['horse_no'] in u:
            odds = u[h['horse_no']][0]; src = 'umanity_cache'
        pop = h.get('popularity')
        rows.append(dict(date=z['date'], race_no=z['race_no'], umaban=h['horse_no'], horse=h['name'], odds=odds, pop=pop, src=src or ('pop_only' if pop is not None else None)))
        src_count[src] += 1
# 2) 2026-11-14 umanity result pages
for fn in sorted(glob.glob('/workspace/banma_results_20261114/raw/20261114031604??_*.html')):
    rno = int(os.path.basename(fn)[14:16])
    s = open(fn, encoding='utf-8', errors='replace').read()
    i = s.find('通過順'); jj = s.find('払戻金', i)
    for tr in re.findall(r'<tr[^>]*>(.*?)</tr>', s[i:jj], flags=re.S):
        cells = [re.sub(r'\s+', '', re.sub(r'<[^>]+>', '', c)) for c in re.findall(r'<td[^>]*>(.*?)</td>', tr, flags=re.S)]
        if len(cells) < 12 or not cells[2].isdigit(): continue
        odds = float(cells[10]) if re.fullmatch(r'\d+\.\d', cells[10]) else None
        pop = int(cells[11]) if cells[11].isdigit() else None
        rows.append(dict(date='2026-11-14', race_no=rno, umaban=int(cells[2]), horse=cells[3], odds=odds, pop=pop, src='umanity_20261114'))
        src_count['umanity_20261114'] += 1
# 3) sportsnavi result pages 2026-11-15..12-14
best = {}
for f in glob.glob('/workspace/**/*.htm*', recursive=True):
    s = open(f, encoding='utf-8', errors='replace').read()
    if '競走成績' not in s or 'オッズ' not in s: continue
    txt = re.sub(r'\s+', ' ', re.sub(r'<[^>]+>', ' ', s))
    m = re.search(r'(\d+)R 2026年(\d{1,2})月(\d{1,2})日', txt)
    if not m: continue
    d = f"2026-{int(m.group(2)):02d}-{int(m.group(3)):02d}"
    if not ('2026-11-15' <= d <= '2026-12-18'): continue
    seg = txt[txt.find('競走成績'):]
    seg = seg[:seg.find('※')] if '※' in seg else seg
    parsed = []
    for mm in re.finditer(r'(?:\d+|中止|取消|除外|失格)\s+(\d+)\s+(\d+)\s+(\S+)\s+(?:牡|牝|せん|セ)\d+\s*/.*?\s(\d+|---|--)?\s*\(([\d.]+|---|--)\)', seg):
        gate, uma, name, pop, odds = mm.groups()
        parsed.append(dict(date=d, race_no=int(m.group(1)), umaban=int(uma), horse=name,
                           odds=float(odds) if odds and re.fullmatch(r'\d+\.\d+', odds) else None,
                           pop=int(pop) if pop and pop.isdigit() else None, src='sportsnavi_result'))
    k = (d, int(m.group(1)))
    if k not in best or len(parsed) > len(best[k]): best[k] = parsed
for k, v in best.items():
    rows += v; src_count['sportsnavi_result'] += len(v)
O = pd.DataFrame(rows)
O = O.drop_duplicates(['date', 'race_no', 'umaban'], keep='first')
# join to rides
rides = pd.read_csv('/home/workdir/banma-hyo/validations/jockey_weekly_2023_2026/horse_rides_dataset.csv', encoding='utf-8-sig')
rides = rides[(rides.date >= '2023-01-02') & (rides.date <= '2026-12-21')].copy()
rides['umaban'] = rides.umaban.astype(int)
M = rides[['race_id', 'date', 'race_no', 'umaban', 'horse', 'status', 'finish']].merge(O.drop(columns=['horse']).assign(horse_o=O.horse), on=['date', 'race_no', 'umaban'], how='left')
name_mismatch = int((M.horse_o.notna() & (M.horse_o != M.horse)).sum())
print('rides', len(M), 'odds known', int(M.odds.notna().sum()), 'pop known', int(M['pop'].notna().sum()), 'name mismatch', name_mismatch)
print(M.src.value_counts(dropna=False).to_dict())
miss = M[M.odds.isna()].groupby('date').size()
print('odds missing by date:'); print(miss.to_string())
missp = M[M['pop'].isna()].groupby('date').size()
print('pop missing by date:'); print(missp.to_string())
# consistency: odds rank vs pop
M['odds_rank'] = M.groupby(['date', 'race_no']).odds.rank(method='min')
ok = M[M.odds.notna() & M['pop'].notna()]
print('odds rank == pop share', round(float((ok.odds_rank == ok['pop']).mean()), 4), 'n', len(ok))
M.to_csv(f'{OUT}/horse_odds_popularity.csv', index=False, encoding='utf-8-sig')
print(dict(src_count))
