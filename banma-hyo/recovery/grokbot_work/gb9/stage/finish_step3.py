
import pandas as pd, numpy as np, json, os, ast
OUT='/home/workdir/banma-hyo/validations/finish_position_breakdown_20270101/'
assert os.path.isdir(OUT) and not os.listdir(OUT)
meta = pd.read_csv('race_level_work2.csv', dtype={'rid': str})
d = pd.read_pickle('horses_work.pkl')
race = pd.read_csv('/home/workdir/banma-hyo/validations/missed_horse_profile_20270101/race_dataset.csv', dtype={'rid':str})
meta['box']=meta.rid.map(race.set_index('rid').box)
for c in ['layer','band','year']:
    meta[c]=meta[c].astype(str)
d = d.merge(meta[['rid','band','miss']], on='rid', how='left')
d['year']=d.year.astype(str); d['layer']=d.layer.astype(str)

slices=[('全体','all',None)]
for L in ['≤3歳','≥4歳平場','重賞']:
    slices.append(('層',L,('layer',L)))
for y in ['2023','2024','2025','2026']:
    slices.append(('年',y+'年',('year',y)))
for b in ['乾<1.8','雨1.8-2.9','重≥3.0','不明']:
    slices.append(('水分帯',b,('band',b)))
def sub(df, key):
    if key is None: return df
    return df[df[key[0]]==key[1]]

# 1 rank table
rows=[]
for st,sv,key in slices:
    dd=sub(d,key)
    for k in range(1,11):
        g=dd[dd.model_rank==k]; n=len(g)
        rows.append(dict(slice_type=st,slice=sv,pred_rank=k,horses=n,
            win1=int(g.f1.sum()), win2=int(g.f2.sum()), win3=int(g.f3.sum()), placed=int(g.placed_calc.sum()), no_finish=int(g.finish.isna().sum()),
            win1_rate=g.f1.mean() if n else np.nan, win2_rate=g.f2.mean() if n else np.nan, win3_rate=g.f3.mean() if n else np.nan, placed_rate=g.placed_calc.mean() if n else np.nan))
rank_tbl=pd.DataFrame(rows)

# 2 box capture of actual finishers
rows=[]
for st,sv,key in slices:
    dd=sub(d,key)
    for k in [1,2,3]:
        g=dd[dd.finish==k]
        rows.append(dict(slice_type=st,slice=sv,finish=k,horses=len(g),races=g.rid.nunique(),in_box=int(g.inb.sum()),in_box_rate=g.inb.mean() if len(g) else np.nan))
box_tbl=pd.DataFrame(rows)

# 3 miss causes
causes=['1着馬だけ外した','2着馬だけ外した','3着馬だけ外した','2頭外した','3頭とも外した']
rows=[]
for st,sv,key in slices:
    mm=sub(meta,key); ms=mm[mm.hit==0]
    row=dict(slice_type=st,slice=sv,races=len(mm),hits=int(mm.hit.sum()),hit_rate=mm.hit.mean(),misses=len(ms))
    for c in causes:
        n=int((ms.cause==c).sum()); row[c]=n; row[c+'_share']=n/len(ms) if len(ms) else np.nan
    n2p=int(ms.cause.isin(['2頭外した','3頭とも外した']).sum())
    row['2頭以上外した']=n2p; row['2頭以上外した_share']=n2p/len(ms) if len(ms) else np.nan
    rows.append(row)
cause_tbl=pd.DataFrame(rows)

# missed horse predicted rank distribution
mrank={}
for rid,g in d.groupby('rid'):
    mrank[rid]=dict(zip(g.umaban,g.model_rank))
mrows=[]
miss=meta[meta.hit==0].copy()
for _,x in miss.iterrows():
    hs=[int(v) for v in str(x.missed_horses).split('-')] if isinstance(x.missed_horses,str) and x.missed_horses else []
    ps=[int(v) for v in str(x.missed_positions).split('-')]
    for h,p in zip(hs,ps):
        mrows.append(dict(rid=x.rid,cause=x.cause,umaban=h,finish=p,pred_rank=int(mrank[x.rid][h]),layer=x.layer,year=x.year,band=x.band))
mh=pd.DataFrame(mrows)
rows=[]
for st,sv,key in slices:
    mm=sub(mh,key)
    for grp,g in [('外した馬すべて',mm)]+[(c, mm[mm.cause==c]) for c in causes]:
        cnt=g.pred_rank.value_counts()
        row=dict(slice_type=st,slice=sv,group=grp,missed_horses=len(g))
        for k in range(1,11):
            row[f'rank{k}']=int(cnt.get(k,0))
        row['rank4_5']=int(cnt.get(4,0)+cnt.get(5,0)); row['rank4_7']=int(sum(cnt.get(k,0) for k in range(4,8)))
        row['rank8_10']=int(sum(cnt.get(k,0) for k in range(8,11)))
        row['rank1_3']=int(sum(cnt.get(k,0) for k in range(1,4)))
        rows.append(row)
dist_tbl=pd.DataFrame(rows)
# missed horse rank x finish position
rf=pd.crosstab(mh.pred_rank, mh.finish, margins=True, margins_name='計').reset_index()
rf.columns=['pred_rank']+[f'finish{c}' if c!='計' else '計' for c in rf.columns[1:]]

# 4 other bet types
rows=[]
for st,sv,key in slices:
    mm=sub(meta,key); n=len(mm)
    stake=600*n
    rows.append(dict(slice_type=st,slice=sv,races=n,
        sanrentan_box_hits=int(mm.hit.sum()), sanrentan_box_hit_rate=mm.hit.mean(), sanrentan_box_return_yen=int(mm.pay.sum()), sanrentan_box_stake_yen=stake, sanrentan_box_roi=mm.pay.sum()/stake,
        sanrenpuku_box_hits=int(mm.sanrenpuku_box_hit.sum()), sanrenpuku_box_hit_rate=mm.sanrenpuku_box_hit.mean(),
        umatan_box_hits=int(mm.umatan_box_hit2.sum()), umatan_box_hit_rate=mm.umatan_box_hit2.mean(),
        tansho_box_hits=int(mm.tansho_box_hit.sum()), tansho_box_hit_rate=mm.tansho_box_hit.mean(),
        tansho_rank1_hits=int(mm.tansho_rank1_hit.sum()), tansho_rank1_hit_rate=mm.tansho_rank1_hit.mean()))
bet_tbl=pd.DataFrame(rows)

def pct(df, cols):
    df=df.copy()
    for c in cols:
        df[c]=(df[c]*100).round(2)
    return df
rank_out=pct(rank_tbl,['win1_rate','win2_rate','win3_rate','placed_rate'])
box_out=pct(box_tbl,['in_box_rate'])
cause_out=pct(cause_tbl,[c for c in cause_tbl.columns if c.endswith('_share')]+['hit_rate'])
bet_out=pct(bet_tbl,[c for c in bet_tbl.columns if c.endswith('_rate') or c.endswith('_roi')])
for name,df in [('rank_finish_rates.csv',rank_out),('actual_finishers_in_box.csv',box_out),('miss_cause_breakdown.csv',cause_out),('missed_horse_pred_rank_distribution.csv',dist_tbl),('missed_horse_rank_x_finish.csv',rf),('reference_bet_types.csv',bet_out)]:
    df.to_csv(OUT+name,index=False,mode='x')
rcols=['rid','date','year','layer','moisture','band','box','hit','pay','deadheat','cause','n_missing','closest_combo','missed_horses','missed_positions','missed_ranks','n_placed','placed_outside_box','umatan_box_hit2','tansho_box_hit','tansho_rank1_hit','sanrenpuku_box_hit']
meta[rcols].rename(columns={'band':'band_official_used','umatan_box_hit2':'umatan_box_hit'}).to_csv(OUT+'race_level.csv',index=False,mode='x')
mh.to_csv(OUT+'missed_horses_detail.csv',index=False,mode='x')

pd.set_option('display.width',250); pd.set_option('display.max_columns',40); pd.set_option('display.max_rows',400)
print(rank_out[rank_out.slice_type=='全体'].to_string())
print(box_out.to_string())
print(cause_out.to_string())
print(dist_tbl[dist_tbl.slice_type=='全体'].to_string())
print(dist_tbl[(dist_tbl.group=='外した馬すべて')].to_string())
print(rf.to_string())
print(bet_out.to_string())
print('missed horses total', len(mh), 'miss races', len(miss))
print(pd.crosstab(mh.cause, mh.finish))
