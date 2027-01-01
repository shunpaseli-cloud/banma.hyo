import pandas as pd, numpy as np, ast
pd.set_option('display.width',260); pd.set_option('display.max_rows',500); pd.set_option('display.max_columns',40)
z=pd.read_pickle("_horses_enriched2.pkl").rename(columns={'cat':'cat_'})
RS=pd.read_pickle("_race_signals.pkl")
R0=pd.read_pickle("_races_enriched.pkl")
b=pd.read_csv("../one_hit_vs_zero_hit_20261228/_baseline_race.csv")
# full 6979 with signals (deadheat exceptions kept, signals merged)
sigcols=[c for c in RS.columns if c not in R0.columns]
RR=R0.merge(RS[['rid']+sigcols],on='rid',how='left')
assert len(RR)==6979
pays={r:[ (frozenset(c), y) for c,y in ast.literal_eval(p)] for r,p in zip(b.rid,b.pays)}
placed={}
for r,s in zip(b.rid,b.top3set):
    v=ast.literal_eval(s) if isinstance(s,str) else s
    placed[r]=frozenset(int(x) for x in v)
def eval_box(rid, box):
    bs=frozenset(int(x) for x in box); hit=0; pay=0
    for c,y in pays[rid]:
        if c==bs: hit=1; pay=y
    return hit, pay, len(bs & placed[rid])
BASEBOX={r:[int(x) for x in bx.split('-')] for r,bx in zip(b.rid,b.box)}
horses={r:g for r,g in z.groupby('rid')}
FIXED={r for r in BASEBOX if not set(BASEBOX[r])<=set(horses[r].umaban)}
chk=[eval_box(r, BASEBOX[r]) for r in b.rid]
print("baseline repro", sum(c[0] for c in chk), sum(c[1] for c in chk), "fixed", FIXED)

def clock_swap(rid, m):
    g=horses[rid]; box=BASEBOX[rid]
    bx=g[g.umaban.isin(box)]; out=g[~g.umaban.isin(box)]
    if bx.best3_adj_time_rank.notna().sum()==0 or out.best3_adj_time_rank.notna().sum()==0: return box
    wb=bx.loc[bx.best3_adj_time_rank.idxmax()]; bo=out.loc[out.best3_adj_time_rank.idxmin()]
    if bo.best3_adj_time_rank + m < wb.best3_adj_time_rank:
        return [u for u in box if u!=wb.umaban]+[int(bo.umaban)]
    return box
def h2h_swap(rid, thr):
    g=horses[rid]; box=BASEBOX[rid]
    bx=g[g.umaban.isin(box)]; out=g[~g.umaban.isin(box)]
    cand=out[out.h2h_vs_box>=thr]
    if len(cand)==0 or len(bx)==0: return box
    c=cand.sort_values(['h2h_vs_box','score'],ascending=[False,False]).iloc[0]
    worst=bx.loc[bx.score.idxmin()]
    return [u for u in box if u!=worst.umaban]+[int(c.umaban)]
def blend_box(rid, w):
    g=horses[rid].copy()
    if g.best3_adj_time_rank.notna().sum()==0: return BASEBOX[rid]
    cr=g.best3_adj_time_rank.fillna(g.best3_adj_time_rank.mean())
    g['bl']=g.model_rank + w*cr
    return list(g.sort_values(['bl','model_rank']).umaban.head(3))
def clock_top3(rid):
    g=horses[rid].dropna(subset=['best3_adj_time_rank'])
    if len(g)<3: return BASEBOX[rid]
    return list(g.sort_values(['best3_adj_time_rank','model_rank']).umaban.head(3))
V={'現行BOX': lambda r: BASEBOX[r]}
for m in [0,1,2,3]: V[f'時計入替(順位差>{m})']=lambda r,m=m: clock_swap(r,m)
for t in [0.5,0.67,0.75]: V[f'直接対決入替(先着率>={t})']=lambda r,t=t: h2h_swap(r,t)
for w in [0.25,0.5,1.0]: V[f'順位ブレンド(時計重み{w})']=lambda r,w=w: blend_box(r,w)
V['時計上位3頭BOX']=clock_top3
recs=[]
for vn,fn in V.items():
    for rid in RR.rid:
        box=BASEBOX[rid] if rid in FIXED else fn(rid)
        hit,pay,k=eval_box(rid, box)
        recs.append((vn,rid,hit,pay,k,int(set(box)!=set(BASEBOX[rid]))))
E=pd.DataFrame(recs,columns=['variant','rid','hit_v','pay_v','k_v','changed'])
E=E.merge(RR[['rid','date','layer','year','cat','gate3','prod_reco','reco_1229']],on='rid')
E['is0_v']=(E.k_v==0).astype(int)
E.to_pickle("_swap_eval.pkl")
E['y']=E.year
per={'2023':E.y==2023,'2024':E.y==2024,'2025':E.y==2025,'2026前半':(E.y==2026)&(E.date<'2026-07-01'),'2026後半':(E.y==2026)&(E.date>='2026-07-01'),
     '2026':E.y==2026,'確認期間':(E.date>='2025-01-01')&(E.date<='2026-11-07'),'全期間':E.rid.notna()}
rows=[]
for vn in V:
    for pn,pm in per.items():
        for ln in ['合計','≤3歳','≥4歳平場','重賞']:
            s=E[(E.variant==vn)&pm&((E.layer==ln) if ln!='合計' else True)]
            rows.append(dict(variant=vn,period=pn,layer=ln,R=len(s),changed=int(s.changed.sum()),hits=int(s.hit_v.sum()),hit_rate=round(s.hit_v.mean()*100,2),
                roi=round(s.pay_v.sum()/(600*len(s))*100,2),zero=int(s.is0_v.sum()),zero_rate=round(s.is0_v.mean()*100,2)))
S=pd.DataFrame(rows); S.to_csv("t4_swap_variants_by_period_layer.csv",index=False)
t=S[S.layer=='合計']
print(t.pivot(index='variant',columns='period',values='hits').to_string())
print(t.pivot(index='variant',columns='period',values='zero').to_string())
print(t.pivot(index='variant',columns='period',values='roi').to_string())
print(t.pivot(index='variant',columns='period',values='changed').to_string())
