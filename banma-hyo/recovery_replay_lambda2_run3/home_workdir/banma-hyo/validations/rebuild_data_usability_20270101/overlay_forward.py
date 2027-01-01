
import pandas as pd, numpy as np, ast, json
pd.set_option('display.width', 250); pd.set_option('display.max_rows', 400); pd.set_option('display.max_columns', 40)
OUT='/home/workdir/banma-hyo/validations/rebuild_data_usability_20270101/'
V='/home/workdir/banma-hyo/validations/'
h=pd.read_pickle(V+'missed_horse_profile_20270101/horse_dataset.pkl')
R=pd.read_csv(V+'fourth_horse_addon_20270101/race_base_outcomes.csv')
p4=pd.read_csv('/home/workdir/banma-v2-rebuild/share_for_lambda/phase4_time_components.csv.gz')
h=h.drop(columns=[c for c in ['pt_prev_margin','pt_best3_margin','pt_prev_time','pt_best3_time','prev_start_moisture','prev_start_sled','red_kg'] if c in h.columns])
h=h.merge(p4.drop(columns=['date','layer','horse']),on=['rid','umaban'],how='left')
h=h.sort_values(['rid','umaban']).reset_index(drop=True)
def rz(col, sign):
    g=h.groupby('rid')[col]
    mu=g.transform('mean'); sd=g.transform('std')
    z=(h[col]-mu)/sd.where(sd>1e-9,1)
    return (sign*z).fillna(0.0)
h['s_z']=rz('score',1)
feats={
 'prev_margin_good': rz('pt_prev_margin',-1),   # 前走で勝ち馬に近いほど加点
 'best3_margin_good': rz('pt_best3_margin',-1),
 'prev_time_fast': rz('pt_prev_time',-1),
 'best3_time_fast': rz('pt_best3_time',-1),
 'red_kg': rz('red_kg',1),
}
pays=R.set_index('rid').pays.apply(ast.literal_eval)
t3=R.set_index('rid').top3set.apply(ast.literal_eval)
dh=R.set_index('rid').deadheat.astype(bool)
meta=R.set_index('rid')[['date','layer','half','band_prerace']]
rids=h.rid.values
def evaluate(score):
    d=pd.DataFrame({'rid':rids,'umaban':h.umaban.values,'s':score})
    d=d.sort_values(['rid','s','umaban'],ascending=[True,False,True]).groupby('rid').head(3)
    bx=d.groupby('rid').umaban.apply(lambda s: frozenset(int(x) for x in s))
    out=pd.DataFrame({'box':bx})
    hit=[];pay=[];zero=[]
    for rid,b in out.box.items():
        p=sum(y for combo,y in pays[rid] if frozenset(int(c) for c in combo)==b)
        k=len(b & set(int(x) for x in t3[rid]))
        hit.append(int(p>0)); pay.append(p); zero.append(int(k==0 and not dh[rid]))
    out['hit']=hit; out['pay']=pay; out['zero']=zero
    return out.join(meta)
cands={'baseline': evaluate(h.s_z.values)}
for fn,fv in feats.items():
    for w in [0.1,0.2,0.3,0.5]:
        cands[f'{fn}_w{w}']=evaluate(h.s_z.values + w*fv.values)
        for L in ['≤3歳','≥4歳平場','重賞']:
            sc=h.s_z.values + np.where(h.layer.values==L, w*fv.values, 0)
            cands[f'{fn}_w{w}_only{L}']=evaluate(sc)
print('candidates', len(cands))
def summ(df):
    return dict(n=len(df), hits=int(df.hit.sum()), hit_rate=round(df.hit.mean()*100,2), roi=round(df.pay.sum()/(600*len(df))*100,2), zero=int(df.zero.sum()))
# sanity baseline
b=cands['baseline']; print('baseline all', summ(b), 'forward', summ(b[b.date>='2024-01-01']))
halves=['2023前半','2023後半','2024前半','2024後半','2025前半','2025後半','2026前半','2026後半']
print(sorted(R.half.unique()))
tests=['2024前半','2024後半','2025前半','2025後半','2026前半','2026後半']
sel=[]; parts=[]
for t in tests:
    prev=halves[:halves.index(t)]
    best=None
    for name,df in cands.items():
        tr=df[df.half.isin(prev)]
        roi=tr.pay.sum()/(600*len(tr)); hr=tr.hit.mean()
        key=(roi, hr)
        if best is None or key>best[0]: best=(key,name)
    name=best[1]
    te=cands[name][cands[name].half==t].copy(); te['chosen']=name
    bt=cands['baseline'][cands['baseline'].half==t]
    sel.append(dict(test_half=t, train_halves='+'.join(prev), chosen=name, train_roi=round(best[0][0]*100,2),
        n=len(te), hits=int(te.hit.sum()), roi=round(te.pay.sum()/(600*len(te))*100,2), zero=int(te.zero.sum()),
        base_hits=int(bt.hit.sum()), base_roi=round(bt.pay.sum()/(600*len(bt))*100,2), base_zero=int(bt.zero.sum())))
    parts.append(te)
S=pd.DataFrame(sel); print(S.to_string()); S.to_csv(OUT+'overlay_forward_selections.csv',index=False)
F=pd.concat(parts); Bf=cands['baseline'][cands['baseline'].half.isin(tests)]
rows=[]
for lay in ['≤3歳','≥4歳平場','重賞','合計']:
    f=F if lay=='合計' else F[F.layer==lay]; bq=Bf if lay=='合計' else Bf[Bf.layer==lay]
    rows.append(dict(layer=lay, n=len(f), fwd_hits=int(f.hit.sum()), fwd_hit_rate=round(f.hit.mean()*100,2), fwd_roi=round(f.pay.sum()/(600*len(f))*100,2), fwd_zero=int(f.zero.sum()),
                     base_hits=int(bq.hit.sum()), base_hit_rate=round(bq.hit.mean()*100,2), base_roi=round(bq.pay.sum()/(600*len(bq))*100,2), base_zero=int(bq.zero.sum())))
T=pd.DataFrame(rows); print(T.to_string()); T.to_csv(OUT+'overlay_forward_by_layer.csv',index=False)
rows=[]
for bd in ['乾<1.8','雨1.8-2.9','重≥3.0','不明']:
    f=F[F.band_prerace==bd]; bq=Bf[Bf.band_prerace==bd]
    if len(f)==0: continue
    rows.append(dict(band_prerace=bd, n=len(f), fwd_hits=int(f.hit.sum()), fwd_roi=round(f.pay.sum()/(600*len(f))*100,2), fwd_zero=int(f.zero.sum()),
                     base_hits=int(bq.hit.sum()), base_roi=round(bq.pay.sum()/(600*len(bq))*100,2), base_zero=int(bq.zero.sum())))
T=pd.DataFrame(rows); print(T.to_string()); T.to_csv(OUT+'overlay_forward_by_prerace_moisture_band.csv',index=False)
F.drop(columns=['box']).assign(box=F.box.apply(lambda b: '-'.join(map(str,sorted(b))))).to_csv(OUT+'overlay_forward_race_level.csv',index=False)
# reference: each candidate on forward period and full period (post-hoc)
rows=[]
for name,df in cands.items():
    f=df[df.half.isin(tests)]
    r=dict(candidate=name, **{'fwd_'+k:v for k,v in summ(f).items()})
    for lay in ['≤3歳','≥4歳平場','重賞']:
        s=summ(f[f.layer==lay]); r[f'{lay}_hits']=s['hits']; r[f'{lay}_roi']=s['roi']
    for y in ['2024','2025','2026']:
        s=summ(f[f.date.str[:4]==y]); r[f'y{y}_roi']=s['roi']
    rows.append(r)
T=pd.DataFrame(rows); T.to_csv(OUT+'overlay_reference_candidates_posthoc.csv',index=False)
print(T.sort_values('fwd_roi',ascending=False).head(15).to_string())
print(T[T.candidate=='baseline'].to_string())
