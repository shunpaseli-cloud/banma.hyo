import sys, time, json, pickle
sys.path.insert(0, '.')
import numpy as np, pandas as pd
import lib
from lib import *
SRC = '/home/workdir/banma-hyo/validations/moisture_01pct_bands_20261228'
BP = pd.read_csv(f'{SRC}/bin_parameters.csv')
FEATN = EN.FEATS29

def params_from_csv(fam, stage):
    g = BP[(BP.candidate == fam) & (BP.stage == stage)].sort_values('moisture_bin_pct')
    assert len(g) == NB
    out = []
    for _, row in g.iterrows():
        out.append(dict(mode=row['mode'], w=(0.0 if pd.isna(row.w_rain) else float(row.w_rain)),
                        mult=row[FEATN].values.astype(float), n=int(row.fit_races)))
    return out

def splice_eval(spec_inner, spec_final):
    a = evaluate(spec_inner); b = evaluate(spec_final)
    m26 = (a.date >= '2026-01-01').values
    for c in ['hit', 'pay', 'zero', 'box']:
        a.loc[m26, c] = b.loc[m26, c].values
    return a

def eval_wf_params(pin, pfin):
    return splice_eval(spec_from(pin), spec_from(pfin))

def quick(Ev, name=''):
    out = []
    for pn in ['inner_val_2025', 'train_2023_2025', 'test_2026', 'confirm_2025_to_20261107', 'all_2023_2026']:
        a = summ(Ev, pn); b = summ(Eb, pn)
        pm = period_mask(Ev, pn)
        ch = int((Ev.box[pm].values != Eb.box[pm].values).sum())
        out.append(f"{pn[:12]}: {a['hits']}({a['hits']-b['hits']:+d}) roi {a['roi_pct']:.2f}({a['roi_pct']-b['roi_pct']:+.2f}) z {a['zero']}({a['zero']-b['zero']:+d}) chg {ch}")
    return name + ' | ' + ' | '.join(out)
