#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""本番アプリ特徴量のリーク検査: 各 D について
 full（全期間の履歴）/ cut（D より前の履歴）/ cut_wx（D より前の履歴＋D 以降の天気を除いた天気）で
 D 当日の出走馬の特徴量を出し、full と比べる。
出力: work/prod_dump/<variant>_<D>.json, prod_feature_diff_by_date.csv, prod_feature_diff_summary.csv（新規のみ）"""
import os, json, subprocess, sys
import numpy as np, pandas as pd
BASE = '/home/workdir/banma-hyo/validations/leak_check_20270101'
P3 = f'{BASE}/work/prod3'; DD = f'{BASE}/work/prod_dump'
os.makedirs(DD, exist_ok=True)
dates = json.load(open(f'{BASE}/sample_dates.json'))['dates']
def complete(d):
    return os.path.isdir(d) and os.path.exists(f'{d}/weather_obihiro.json')
def run(data, cards, out, wx=None):
    if os.path.exists(out): return
    cmd = ['node', f'{BASE}/scripts/dump_prod_features.mjs', data, cards, out] + ([wx] if wx else [])
    p = subprocess.run(cmd, capture_output=True, text=True)
    if p.returncode != 0:
        print('FAIL', out, p.stderr[-1500:]); sys.exit(1)
for D in dates:
    cards = f'{P3}/cards_{D}.json'
    if not (complete(f'{P3}/data_full') and complete(f'{P3}/data_cut_{D}') and os.path.exists(cards)):
        print('not ready', D); continue
    run(f'{P3}/data_full', cards, f'{DD}/full_{D}.json')
    run(f'{P3}/data_cut_{D}', cards, f'{DD}/cut_{D}.json')
    run(f'{P3}/data_cut_{D}', cards, f'{DD}/cutwx_{D}.json', f'{P3}/data_cut_{D}/weather_obihiro_beforeD.json')
    print('dumped', D, flush=True)

def load(p):
    d = json.load(open(p)); return {(x['race_id'], x['umaban']): x for x in d}
rows = []
done = []
for D in dates:
    if not all(os.path.exists(f'{DD}/{v}_{D}.json') for v in ['full', 'cut', 'cutwx']): continue
    done.append(D)
    Fu = load(f'{DD}/full_{D}.json')
    for v in ['cut', 'cutwx']:
        Cu = load(f'{DD}/{v}_{D}.json')
        keys = sorted(set(Fu) & set(Cu))
        feats = sorted(set(k for x in Fu.values() for k in x['feats']))
        for f in feats + ['used_bw', 'prev_bw_rid', 'model_moist', 'resolved_moist']:
            n = 0; n2 = 0
            for k in keys:
                a = Fu[k]['feats'].get(f) if f not in ('used_bw', 'prev_bw_rid', 'model_moist', 'resolved_moist') else Fu[k].get(f)
                b = Cu[k]['feats'].get(f) if f not in ('used_bw', 'prev_bw_rid', 'model_moist', 'resolved_moist') else Cu[k].get(f)
                if isinstance(a, (int, float)) and isinstance(b, (int, float)):
                    diff = abs(a - b) > 1e-12
                else:
                    diff = a != b
                if diff:
                    n += 1
                    if int(k[0][-2:]) >= 2: n2 += 1
            rows.append(dict(D=D, year=D[:4], variant=v, feature=f, rows=len(keys), diff=n, diff_R2plus=n2))
T = pd.DataFrame(rows)
for p in ['prod_feature_diff_by_date.csv', 'prod_feature_diff_summary.csv']:
    if os.path.exists(f'{BASE}/{p}'): raise SystemExit(p + ' は既にある')
T.to_csv(f'{BASE}/prod_feature_diff_by_date.csv', index=False, encoding='utf-8-sig')
S = T.groupby(['variant', 'feature']).agg(dates=('D', 'nunique'), rows=('rows', 'sum'), diff=('diff', 'sum'), diff_R2plus=('diff_R2plus', 'sum'), dates_with_diff=('diff', lambda s: int((s > 0).sum()))).reset_index().sort_values(['variant', 'diff'], ascending=[True, False])
S.to_csv(f'{BASE}/prod_feature_diff_summary.csv', index=False, encoding='utf-8-sig')
print('dates compared', len(done))
print(S[S['diff'] > 0].to_string(index=False))
