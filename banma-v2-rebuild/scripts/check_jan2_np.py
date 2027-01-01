import pandas as pd
FZ='/workspace/banma-v2-rebuild/experiments/frozen_candidate'
a=pd.read_csv(FZ+'/pred_NP_P2_base_bag.csv'); b=pd.read_csv(FZ+'/pred_NP_P2_rank_feat_bag.csv')
M=a.merge(b[['rid','horse_no','score']],on=['rid','horse_no'],suffixes=('_b','_r'))
M['bl']=(M.groupby('rid').score_b.rank(pct=True)+M.groupby('rid').score_r.rank(pct=True))/2
rec={1:'6-7-9',2:'2-3-4',3:'4-8-9',4:'1-3-8',5:'2-5-9',6:'3-7-9',7:'1-6-7',8:'3-4-5',9:'4-6-8',10:'1-4-5',11:'2-4-7',12:'1-2-3'}
m=0
for rid,g in M[M.rid.str.startswith('20270102')].groupby('rid'):
    g=g.sort_values(['bl','score_b'],ascending=False); t='-'.join(map(str,sorted(g.horse_no.head(3))))
    tb='-'.join(map(str,sorted(g.sort_values('score_b',ascending=False).horse_no.head(3))))
    rn=int(rid[-2:]); ok=t==rec[rn]; m+=ok; print(rid,t,rec[rn],'OK' if ok else 'diff','| base',tb, '| order',list(g.horse_no.head(5)))
print('match',m,'/12')
