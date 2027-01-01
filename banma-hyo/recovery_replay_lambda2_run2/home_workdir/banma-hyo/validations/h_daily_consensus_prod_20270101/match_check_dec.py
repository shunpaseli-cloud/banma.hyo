
import pandas as pd, numpy as np, glob, os, json
B='/home/workdir/banma-hyo/validations/prod_app_backtest_20270101/runs/asis/prod/'
OUT='/home/workdir/banma-hyo/validations/h_daily_consensus_prod_20270101/'
H=pd.read_csv('/home/workdir/banma-hyo/validations/one_hit_vs_zero_hit_20261228/_horse_level_h_prev_all3.csv')
days=['20261204','20261205','20261206','20261212','20261213','20261214','20261219','20261220','20261221']
rows=[]
for d in days:
    p=pd.read_csv(B+d+'/horses.csv')
    p['rid']=p.race_id.astype(str)
    m=H.merge(p[['rid','umaban','score','pred_rank','in_box']].rename(columns={'score':'s_p','in_box':'ib_p'}),on=['rid','umaban'],how='inner')
    for rid,g in m.groupby('rid'):
        n=len(g); hb=set(g.umaban[g.in_box==1]); pb=set(g.umaban[g.ib_p==1])
        rho=g[['score','s_p']].corr(method='spearman').iloc[0,1] if n>2 else np.nan
        top1=int(g.sort_values('model_rank').umaban.iloc[0]==g.sort_values('pred_rank').umaban.iloc[0])
        rows.append(dict(date=d,rid=rid,layer=g.layer.iloc[0],n=n,box_same=int(hb==pb),box_overlap=len(hb&pb),spearman=rho,top1_same=top1,
          score_exact=int(np.allclose(g.score,g.s_p,atol=1e-6))))
D=pd.DataFrame(rows); D.to_csv(OUT+'match_prodcode_vs_saved_H_dec.csv',index=False)
def s(x): return dict(races=len(x),box_same=f"{x.box_same.sum()}/{len(x)} ({x.box_same.mean()*100:.1f}%)",overlap_mean=round(x.box_overlap.mean(),2),spearman_med=round(x.spearman.median(),3),top1=f"{x.top1_same.mean()*100:.1f}%",score_exact=int(x.score_exact.sum()))
print('ALL',s(D))
for L,x in D.groupby('layer'): print(L,s(x))
