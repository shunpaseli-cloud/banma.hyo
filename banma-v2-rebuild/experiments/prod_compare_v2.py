#!/usr/bin/env python3
# バックテスト集計（汎用版） usage: prod_compare_v2.py BTDIR OUTCSV
import sys, pandas as pd
sys.path.insert(0,'/workspace/banma-v2-rebuild/experiments')
from eval_harness_r1 import build_scores, boxes, evaluate, summarize
BT=sys.argv[1]; OUTCSV=sys.argv[2]
H=pd.read_pickle('/workspace/banma-v2-rebuild/data/features_r2.pkl'); R=pd.read_pickle('/workspace/banma-v2-rebuild/data/base_runs_v1.pkl')['races']
E={}
for f in ['F2024','F2025','F2026','S2']:
    d={m:pd.read_csv(f'{BT}/{f}/pred_{m}.csv') for m in ['NP_P2_base_bag','NP_P2_rank_feat_bag','NP_P3_rank_bag']}
    b=boxes(build_scores(d))
    for col in ['P4_layer_rule','NP_blend','P4g']: E[(f,col)]=evaluate(b,col,H,R)
rows=[]
lab={'F2026':'Split1/Fold2026 テスト2026年','S2':'Split2 テスト2026年後半','F2024':'Fold2024','F2025':'Fold2025'}
for col in ['P4_layer_rule','NP_blend','P4g']:
    for f in ['F2026','S2','F2024','F2025']: rows+= [dict(model=col,**x) for x in summarize(E[(f,col)],lab[f])]
    oos=pd.concat([E[(f,col)] for f in ['F2024','F2025','F2026']]); rows+=[dict(model=col,**x) for x in summarize(oos,'OOS連結(2024〜2026年)')]
    con=oos[(oos.date>='20250101')&(oos.date<='20261107')]; rows+=[dict(model=col,**x) for x in summarize(con,'確認期間(2025年1月1日〜2026年11月7日)')]
T=pd.DataFrame(rows); import os
assert not os.path.exists(OUTCSV)
T.to_csv(OUTCSV,index=False)
print(T[T.layer=='合計'].to_string(index=False))
print(T[(T.model=='P4_layer_rule')&(T.layer!='合計')].to_string(index=False))
