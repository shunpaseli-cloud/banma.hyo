
import pandas as pd, numpy as np, glob, os
B='/home/workdir/banma-hyo/validations/prod_app_backtest_20270101/runs/asis/prod/'
H=pd.read_csv('/home/workdir/banma-hyo/validations/one_hit_vs_zero_hit_20261228/_horse_level_h_prev_all3.csv')
h0=pd.read_csv(B+'20261219/horses.csv'); print(h0.columns.tolist()[:40])
