#!/usr/bin/env python3
"""再現の抜き取り: 検証 evaluate.py と同じ日の入力（基準 H_prev_all3 の model_rank・保存BOX、P4_layer_rule スコア、発走前水分）を
本番用 consensus_rain_apply.compute() に与え、検証の box_R1（雨帯）/ box_base（それ以外）と一致するかを見る。入力は読み取り専用。"""
import sys, json, ast, pathlib, tempfile, csv
import pandas as pd, numpy as np
sys.path.insert(0, '/home/workdir/banma-hyo/ops/prod'); sys.dont_write_bytecode = True
import consensus_rain_apply as CR
HYO = '/home/workdir/banma-hyo/'; RB = '/home/workdir/banma-v2-rebuild/experiments/'
OUT = pathlib.Path(HYO + 'validations/consensus_rain_prod_20270101')
H = pd.read_pickle(HYO + 'validations/missed_horse_profile_20270101/horse_dataset.pkl')
R = pd.read_csv(HYO + 'validations/missed_horse_profile_20270101/race_dataset.csv')
V = pd.read_csv(HYO + 'validations/consensus_box_20270101/race_level_consensus.csv')
p4 = pd.read_csv(RB + 'outputs/phase4_scores.csv.gz')
p4 = p4[(p4.model == 'P4_layer_rule') & p4.split.isin(['Split3_Fold2024', 'Split3_Fold2025', 'Split3_Fold2026'])]
cfg = json.loads(open(HYO + 'ops/prod/consensus_rain_prod.json').read()); cfg = dict(cfg, enabled=True, disabled_layers=[])
V = V[(V.date >= '2024-01-01') & (V.date <= '2026-12-21')]
rng = np.random.default_rng(20270101)
days = sorted(rng.choice(sorted(V.date.unique()), 8, replace=False))
rows = []
for D in days:
    DN = D.replace('-', '')
    v = V[V.date == D]; rr = R[R.rid.isin(v.rid)].set_index('rid')
    tmp = pathlib.Path(tempfile.mkdtemp(prefix='crrepro_'))
    races, horses, share = [], [], []
    for rid in v.rid:
        h = H[H.rid == rid].sort_values(['model_rank', 'umaban'])
        top = [int(u) for u in h[h.in_box == 1].sort_values(['model_rank', 'umaban']).umaban]
        lay = v[v.rid == rid].layer.iloc[0]
        pm = rr.loc[rid, 'prerace_moist'] if 'prerace_moist' in rr.columns else None
        races.append({'race_id': rid, 'race_no': int(rid[-2:]), 'post_time': '12:00', 'race_name': '', 'layer': lay,
                      'box': '-'.join(map(str, sorted(top))), 'box_rank_order': '-'.join(map(str, top)), 'moisture_model_pct': pm})
        for q in h.itertuples(): horses.append({'race_id': rid, 'umaban': int(q.umaban), 'pred_rank': int(q.model_rank), 'score': q.score})
        for q in p4[p4.rid == rid].itertuples(): share.append({'rid': rid, 'layer': lay, 'umaban': int(q.umaban), 'score': q.score})
    for name, data in [('races.csv', races), ('horses.csv', horses)]:
        pd.DataFrame(data).to_csv(tmp / name, index=False)
    pd.DataFrame(share).to_csv(tmp / 'share.csv', index=False)
    out, ok = CR.compute(D, tmp, None, cfg, tmp / 'share.csv')
    for o in out:
        w = v[v.rid == o['race_id']].iloc[0]
        expect = w.box_R1 if w.band_prerace == '雨1.8-2.9' else w.box_base
        if w.layer == '重賞': expect = w.box_base
        rows.append(dict(date=D, rid=o['race_id'], layer=w.layer, band=w.band_prerace, moist=o['moisture_pct'], rain_flag=o['rain_band'],
                         expect=expect, got=o['box'], match=int(expect == o['box'])))
df = pd.DataFrame(rows); df.to_csv(OUT / 'repro_check.csv', index=False)
print('days', days); print('races', len(df), 'match', int(df.match.sum()), 'rain', int((df.band == '雨1.8-2.9').sum()),
      'rain_match', int(df[df.band == '雨1.8-2.9'].match.sum()), 'band_flag_agree', float(((df.band == '雨1.8-2.9').astype(int) == df.rain_flag).mean()))
print(df[df.match == 0].to_string())
