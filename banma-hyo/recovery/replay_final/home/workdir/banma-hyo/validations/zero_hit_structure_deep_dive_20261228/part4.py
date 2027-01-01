import pandas as pd, numpy as np, ast, itertools, json
pd.set_option('display.width',260); pd.set_option('display.max_rows',400); pd.set_option('display.max_columns',40)
z=pd.read_pickle("_horses_enriched2.pkl").rename(columns={'cat':'cat_'})
RR=pd.read_pickle("_race_signals.pkl")
b=pd.read_csv("../one_hit_vs_zero_hit_20261228/_baseline_race.csv")
pays={r:[ (frozenset(c), y) for c,y in ast.literal_eval(p)] for r,p in zip(b.rid,b.pays)}
placed={r:frozenset(ast.literal_eval(s)) if isinstance(s,str) else frozenset(s) for r,s in zip(b.rid,b.top3set)}
def eval_box(rid, box):
    bs=frozenset(box); hit=0; pay=0
    for c,y in pays[rid]:
        if c==bs: hit=1; pay=y
    k=len(bs & placed[rid])
    return hit, pay, k
# verify baseline
chk=[eval_box(r, [int(x) for x in bx.split('-')]) for r,bx in zip(b.rid,b.box)]
print("baseline repro hits", sum(c[0] for c in chk), "pay", sum(c[1] for c in chk), "orig", b.hit.sum(), b.pay.sum())

# ---------- swap variants ----------
horses={r:g for r,g in z.groupby('rid')}
def clock_swap(rid, margin_rank=0, only_worst=True):
    g=horses[rid]; box=g[g.in_box]; out=g[~g.in_box]
    if box.best3_adj_time_rank.isna().all() or out.best3_adj_time_rank.isna().all(): return list(box.umaban)
    wb=box.loc[box.best3_adj_time_rank.idxmax()] if box.best3_adj_time_rank.notna().any() else None
    bo=out.loc[out.best3_adj_time_rank.idxmin()]
    if wb is None: return list(box.umaban)
    if bo.best3_adj_time_rank + margin_rank < wb.best3_adj_time_rank:
        return [u for u in box.umaban if u!=wb.umaban]+[int(bo.umaban)]
    return list(box.umaban)
def h2h_swap(rid, thr=0.67):
    g=horses[rid]; box=g[g.in_box]; out=g[~g.in_box]
    cand=out[out.h2h_vs_box>=thr]
    if len(cand)==0: return list(box.umaban)
    # replace worst model-score box horse with best score candidate? use model score to choose replacement target: lowest score box
    c=cand.loc[cand.h2h_vs_box.idxmax()]
    worst=box.loc[box.score.idxmin()]
    return [u for u in box.umaban if u!=worst.umaban]+[int(c.umaban)]
def clock_top3_box(rid):
    g=horses[rid].dropna(subset=['best3_adj_time_rank'])
    if len(g)<3: return list(horses[rid][horses[rid].in_box].umaban)
    return list(g.sort_values(['best3_adj_time_rank','model_rank']).umaban.head(3))
def blend_box(rid, w):
    # rank blend: model rank + w * clock rank
    g=horses[rid].copy()
    cr=g.best3_adj_time_rank.fillna(g.best3_adj_time_rank.mean() if g.best3_adj_time_rank.notna().any() else 5)
    g['bl']=g.model_rank + w*cr
    return list(g.sort_values(['bl','model_rank']).umaban.head(3))

variants={'現行BOX': lambda r: list(horses[r][horses[r].in_box].umaban)}
for m in [0,1,2,3]:
    variants[f'時計入替(差>{m})']= (lambda m: lambda r: clock_swap(r,m))(m)
for t in [0.5,0.67,0.75]:
    variants[f'直接対決入替(>={t})']=(lambda t: lambda r: h2h_swap(r,t))(t)
for w in [0.25,0.5,0.75,1.0]:
    variants[f'順位ブレンド(時計重み{w})']=(lambda w: lambda r: blend_box(r,w))(w)
variants['時計上位3BOX']=clock_top3_box

recs=[]
for vn,fn in variants.items():
    for rid in RR.rid:
        box=fn(rid); hit,pay,k=eval_box(rid, box)
        recs.append((vn,rid,hit,pay,k,len(set(box))))
E=pd.DataFrame(recs,columns=['variant','rid','hit_v','pay_v','k_v','nbox'])
assert (E.nbox==3).all()
E=E.merge(RR[['rid','date','layer','year','cat','gate3','prod_reco','reco_1229','p_learn2324','p_val2025','p_test2026','p_check','p_train2325']],on='rid')
E['is0_v']=(E.k_v==0).astype(int)
E.to_pickle("_swap_eval.pkl")
# period masks
E['h1_2026']=(E.year==2026)&(E.date<'2026-07-01'); E['h2_2026']=(E.year==2026)&(E.date>='2026-07-01')
periods={'2023':E.year==2023,'2024':E.year==2024,'2025':E.year==2025,'2026':E.year==2026,'2026前半':E.h1_2026,'2026後半':E.h2_2026,
         '確認期間':E.p_check,'全期間':E.rid.notna()}
rows=[]
for vn in variants:
    for pn,pm in periods.items():
        for ln,lm in [('合計',E.rid.notna()),('≤3歳',E.layer=='≤3歳'),('≥4歳平場',E.layer=='≥4歳平場'),('重賞',E.layer=='重賞')]:
            s=E[(E.variant==vn)&pm&lm]
            rows.append(dict(variant=vn,period=pn,layer=ln,R=len(s),hits=int(s.hit_v.sum()),hit_rate=round(s.hit_v.mean()*100,2),
                             roi=round(s.pay_v.sum()/(600*len(s))*100,2),zero=int(s.is0_v.sum()),zero_rate=round(s.is0_v.mean()*100,2),
                             one=int((s.k_v==1).sum()),two=int((s.k_v==2).sum())))
S=pd.DataFrame(rows); S.to_csv("t4_swap_variants_by_period_layer.csv",index=False)
print(S[(S.layer=='合計')].pivot(index='variant',columns='period',values='hits').to_string())
print(S[(S.layer=='合計')].pivot(index='variant',columns='period',values='zero').to_string())
print(S[(S.layer=='合計')].pivot(index='variant',columns='period',values='roi').to_string())
