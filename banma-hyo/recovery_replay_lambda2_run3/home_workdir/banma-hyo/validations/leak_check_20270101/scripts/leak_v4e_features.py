#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""v4e 特徴量のリーク検査（T-201）。
v4e の特徴量生成 stageB_features_a22.py → stageB_patch_a22.py の写しを、入力だけ差し替えて走らせる。
- full: 全期間の入力
- cut_D: 開催日 D より前の結果はそのまま。D 当日は出走表の項目（枠・馬番・馬名・性・齢・生年・騎手・ソリ・出走/取消）だけ残し、
         結果の項目（着順・当日計量馬体重・公式水分）を消す。D より後の開催は入力から外す。
使い方: python3 leak_v4e_features.py
出力: work/v4e/<variant>/B_feat_v5mb_a22.pkl など（既存ファイルは上書きしない）
"""
import os, sys, shutil, subprocess, json
import numpy as np, pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
BASE = os.path.dirname(HERE)
MB = '/home/workdir/banma-hyo/validations/moisture_backfill_2019_2022_lambda2'
SRC = '/home/workdir/banma-hyo/validations/baseline_backfill_2019_2022_lambda2'
WORK = f'{BASE}/work/v4e'

DATES = json.load(open(f'{BASE}/sample_dates.json'))['dates']

def build_inputs(variant, D=None):
    d = f'{WORK}/{variant}/inputs'
    os.makedirs(d, exist_ok=True)
    R = pd.read_pickle(f'{SRC}/A_races.pkl'); H = pd.read_pickle(f'{SRC}/A_horses.pkl')
    ST = pd.read_csv('/home/workdir/banma-hyo/data_dig_lambda2/outputs/d_status_history_v4.csv', usecols=['rid', 'umaban', 'post_status'])
    BS = pd.read_csv('/home/workdir/banma-hyo/data_dig_lambda2/outputs/b_runner_prerace_attrs_2019_2026_v2.csv', usecols=['rid', 'umaban', 'pre_sled_kg'])
    MM = pd.read_csv(f'{MB}/s2_race_moisture.csv', encoding='utf-8-sig')
    if D is not None:
        R = R[R.date.astype(str) <= D].copy()
        keep = set(R.rid)
        H = H[H.rid.isin(keep)].copy()
        onD = set(R[R.date.astype(str) == D].rid)
        # 当日の結果項目を消す（出走表の項目は残す）
        m = H.rid.isin(onD)
        H.loc[m, 'finish'] = np.nan
        H.loc[m, 'finish_raw'] = None
        H.loc[m, 'body_weight'] = np.nan
        R.loc[R.rid.isin(onD), 'moist'] = np.nan
        # 直前レースの公式水分: 当日の結果を使わず作り直す。1R は前開催日の最終レース、2R以降は同日直前レースの公式 → 当日分は不明なので前開催日の最終レースで代替
        MM = MM[MM.date.astype(str) <= D].copy().sort_values(['date', 'race_no']).reset_index(drop=True)
        pr = MM.official.shift(1).ffill()
        MM['prev_race_full'] = pr
        # 当日のレースの直前が当日のレースなら、前開催日の最終公式水分（lag）に置き換える
        same_day_prev = (MM.date == D) & (MM.race_no >= 2)
        MM.loc[same_day_prev, 'prev_race'] = MM.loc[same_day_prev, 'lag']
        MM.loc[MM.date == D, 'official'] = np.nan
        ST = ST[ST.rid.isin(keep)].copy()
        BS = BS[BS.rid.isin(keep)].copy()
    R.to_pickle(f'{d}/A_races.pkl'); H.to_pickle(f'{d}/A_horses.pkl')
    ST.to_csv(f'{d}/d_status_history_v4.csv', index=False)
    BS.to_csv(f'{d}/b_runner_prerace_attrs_2019_2026_v2.csv', index=False)
    MM.to_csv(f'{d}/s2_race_moisture.csv', index=False, encoding='utf-8-sig')
    return d

def run_variant(variant, D=None):
    out = f'{WORK}/{variant}'
    if os.path.exists(f'{out}/B_feat_v5mb_a22.pkl'):
        print('skip', variant); return
    d = build_inputs(variant, D)
    sb = open(f'{HERE}/v4e_stageB_a22_template.py', encoding='utf-8').read()
    sb = sb.replace(f"SRC='/home/workdir/banma-hyo/validations/baseline_backfill_2019_2022_lambda2'", f"SRC='{d}'")
    sb = sb.replace("'/home/workdir/banma-hyo/data_dig_lambda2/outputs/d_status_history_v4.csv'", f"'{d}/d_status_history_v4.csv'")
    sb = sb.replace("'/home/workdir/banma-hyo/data_dig_lambda2/outputs/b_runner_prerace_attrs_2019_2026_v2.csv'", f"'{d}/b_runner_prerace_attrs_2019_2026_v2.csv'")
    sb = sb.replace("f'{OUT}/s2_race_moisture.csv'", f"'{d}/s2_race_moisture.csv'")
    assert d in sb and f'{d}/s2_race_moisture.csv' in sb
    open(f'{out}/stageB.py', 'w', encoding='utf-8').write(sb)
    pa = open(f'{HERE}/v4e_patch_a22_template.py', encoding='utf-8').read()
    pa = pa.replace(f"SRC='/home/workdir/banma-hyo/validations/baseline_backfill_2019_2022_lambda2'", f"SRC='{d}'")
    open(f'{out}/patch.py', 'w', encoding='utf-8').write(pa)
    for s in ['stageB.py', 'patch.py']:
        p = subprocess.run([sys.executable, f'{out}/{s}'], cwd=out, capture_output=True, text=True)
        open(f'{out}/{s}.log', 'w').write(p.stdout + '\n' + p.stderr)
        if p.returncode != 0:
            print('FAIL', variant, s, p.stderr[-2000:]); raise SystemExit(1)
    print('done', variant, flush=True)

if __name__ == '__main__':
    os.makedirs(WORK, exist_ok=True)
    run_variant('full')
    for D in DATES:
        run_variant('cut_' + D, D)
