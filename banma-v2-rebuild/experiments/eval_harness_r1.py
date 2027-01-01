#!/usr/bin/env python3
# 復旧版 評価: 三連単3頭BOX（600円/R）。的中・参考回収率・0頭絡み・3層＋合計、開催日ブロック95%CI
import sys, numpy as np, pandas as pd
def rankpct(df,col): return df.groupby('rid')[col].rank(pct=True)
def build_scores(d):
    # d: dict model->pred df. returns merged frame with blends
    M=None
    for k,v in d.items():
        v=v[['rid','date','race_no','horse_no','name','layer','score']].rename(columns={'score':k})
        M=v if M is None else M.merge(v[['rid','horse_no',k]],on=['rid','horse_no'])
    for k in d: M['rp_'+k]=rankpct(M,k)
    M['NP_blend']=(M['rp_NP_P2_base_bag']+M['rp_NP_P2_rank_feat_bag'])/2
    M['P4_basebag+P3rank']=(M['rp_NP_P2_base_bag']+M['rp_NP_P3_rank_bag'])/2
    # tie-break by base score
    M['NP_blend_rank']=M.sort_values(['rid','NP_blend','NP_P2_base_bag'],ascending=[True,False,False]).groupby('rid').cumcount().reindex(M.sort_values(['rid','NP_blend','NP_P2_base_bag'],ascending=[True,False,False]).index)
    return M
def top3(M,col):
    S=M.sort_values(['rid',col,'NP_P2_base_bag'],ascending=[True,False,False])
    return S.groupby('rid').head(3).groupby('rid').horse_no.apply(lambda x:tuple(sorted(int(i) for i in x)))
def boxes(M):
    b=pd.DataFrame({'NP_blend':top3(M,'NP_blend'),'P4g':top3(M,'P4_basebag+P3rank')})
    lay=M.groupby('rid').layer.first(); b['layer']=lay
    b['P4_layer_rule']=np.where(b.layer=='重賞',b.P4g,b.NP_blend)
    return b
def evaluate(b, col, H, R):
    fin=H[H.fin<=3].groupby('rid').horse_no.apply(lambda x:set(int(i) for i in x))
    e=b[[col,'layer']].copy(); e['date']=[r[:8] for r in e.index]
    e['top']=fin.reindex(e.index)
    e=e[e.top.notna()]
    pay=R.set_index('rid').tri_pay
    e['hit']=[int(set(a)==t) for a,t in zip(e[col],e.top)]
    e['ret']=np.where(e.hit==1,pay.reindex(e.index).fillna(0),0)
    e['zero']=[int(len(set(a)&t)==0) for a,t in zip(e[col],e.top)]
    return e
def ci(e, stat, n=2000, seed=0):
    rng=np.random.default_rng(seed); g=e.groupby('date'); keys=list(g.groups); parts=[g.get_group(k) for k in keys]
    vals=[]
    for _ in range(n):
        idx=rng.integers(0,len(parts),len(parts)); s=pd.concat([parts[i] for i in idx]); vals.append(stat(s))
    return np.percentile(vals,[2.5,97.5])
def summarize(e, label):
    out=[]
    for lay in ['≤3歳','≥4歳平場','重賞','合計']:
        s=e if lay=='合計' else e[e.layer==lay]
        if len(s)==0: continue
        hr=lambda x:100*x.hit.mean(); rr=lambda x:100*x.ret.sum()/(600*len(x))
        c1=ci(s,hr,500); c2=ci(s,rr,500)
        out.append(dict(period=label,layer=lay,R=len(s),hits=int(s.hit.sum()),hit_rate=round(hr(s),2),hit_ci=f'[{c1[0]:.2f}, {c1[1]:.2f}]',roi=round(rr(s),2),roi_ci=f'[{c2[0]:.2f}, {c2[1]:.2f}]',zero=int(s.zero.sum())))
    return out
