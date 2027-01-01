#!/usr/bin/env python3
# 復旧版 前向き予想: frozen_candidate の予測から NP_blend / P4_basebag+P3rank / P4_layer_rule を日付別に出す
# usage: run_forward_r1.py YYYYMMDD OUTDIR
import sys, os, pandas as pd, numpy as np
sys.path.insert(0,'/workspace/banma-v2-rebuild/experiments')
from eval_harness_r1 import build_scores, boxes
day, outdir = sys.argv[1], sys.argv[2]
FZ='/workspace/banma-v2-rebuild/experiments/frozen_candidate'
d={m:pd.read_csv(f'{FZ}/pred_{m}.csv') for m in ['NP_P2_base_bag','NP_P2_rank_feat_bag','NP_P3_rank_bag']}
for m in d: d[m]=d[m][d[m].rid.str.startswith(day)]
M=build_scores(d); b=boxes(M)
os.makedirs(outdir, exist_ok=True)
def w(df,name):
    p=f'{outdir}/{name}'
    if os.path.exists(p): raise SystemExit(f'exists: {p}')
    df.to_csv(p,index=False)
j=lambda t:'-'.join(map(str,t))
box=pd.DataFrame({'rid':b.index,'layer':b.layer.values,'box_P4_layer_rule':[j(t) for t in b.P4_layer_rule],'box_NP_P2_gate':[j(t) for t in b.NP_blend]})
S=M.sort_values(['rid','NP_blend','NP_P2_base_bag'],ascending=[True,False,False]).copy()
S['rank_NP_blend']=S.groupby('rid').cumcount()+1
hs=S[['rid','race_no','horse_no','name','layer','NP_blend','rank_NP_blend','NP_P2_base_bag','NP_P2_rank_feat_bag','NP_P3_rank_bag','P4_basebag+P3rank']].rename(columns={'horse_no':'umaban','NP_blend':'score_NP_blend','NP_P2_base_bag':'score_base_bag','NP_P2_rank_feat_bag':'score_rank_feat_bag','NP_P3_rank_bag':'score_P3_rank_bag','P4_basebag+P3rank':'score_P4_basebag+P3rank'})
g=[]
for rid,r in b[b.layer=='重賞'].iterrows():
    rn=int(rid.split('-R')[1])
    for model,t in [('P4_basebag+P3rank',r.P4g),('NP_blend',r.NP_blend)]:
        # 元ファイル同様、スコア順に umaban1〜3
        col='P4_basebag+P3rank' if model!='NP_blend' else 'NP_blend'
        order=M[M.rid==rid].sort_values([col,'NP_P2_base_bag'],ascending=False).horse_no.head(3).astype(int).tolist()
        g.append(dict(rid=rid,race_no=rn,umaban1=order[0],umaban2=order[1],umaban3=order[2],layer='重賞',model=model,train_end='2026-12-21'))
suf=sys.argv[3] if len(sys.argv)>3 else ''
w(box,f'box{suf}.csv'); w(hs,f'horse_scores{suf}.csv'); w(pd.DataFrame(g,columns=['rid','race_no','umaban1','umaban2','umaban3','layer','model','train_end']),f'box_p4_graded{suf}.csv')
print(box.to_string(index=False)); print(pd.DataFrame(g).to_string(index=False))
