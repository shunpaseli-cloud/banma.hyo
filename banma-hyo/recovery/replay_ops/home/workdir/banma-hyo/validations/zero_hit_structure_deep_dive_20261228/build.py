import pandas as pd, numpy as np, json
V="../"
z=pd.read_pickle(V+"zero_base_raw_features_20261228/_zb_horses.pkl").copy()
b=pd.read_csv(V+"one_hit_vs_zero_hit_20261228/_baseline_race.csv")
rf=pd.read_pickle(V+"miss_deep_dive_20261228/_race_features.pkl")
A=pd.read_pickle("_aux_horses_audit.pkl"); Rr=pd.read_pickle("_aux_races_audit.pkl"); L=pd.read_pickle("_aux_horses_pdf.pkl")

def parse_audit(t):
    try:
        s=str(t).strip()
        if not s or not s.isdigit(): return np.nan
        s=s.zfill(4); return int(s[:-3])*60 + int(s[-3:-1]) + int(s[-1])/10
    except: return np.nan
def parse_pdf(t):
    try:
        p=str(t).split('.')
        if len(p)==3: return int(p[0])*60+int(p[1])+int(p[2])/10
        if len(p)==2: return int(p[0])*60+float('0.'+p[1])
    except: pass
    return np.nan
A['t_audit']=A.time_raw.map(parse_audit); L['t_pdf']=L.time_pdf.map(parse_pdf)
z['umaban']=z.umaban.astype(int)
z=z.merge(A[['rid','umaban','t_audit','trainer','gate','status']].rename(columns={'status':'status_audit'}), on=['rid','umaban'], how='left')
z=z.merge(L[['rid','umaban','t_pdf']], on=['rid','umaban'], how='left')
z['time_sec']=z.t_audit.fillna(z.t_pdf)
# time of non-finishers invalid
z.loc[~z.status.isin(['finished']), 'time_sec']=np.nan
print("time coverage", z.time_sec.notna().mean(), z[z.status=='finished'].time_sec.notna().mean())
print(z.time_sec.describe())

# race-level winner time and margins
z['win_time']=z.groupby('rid').time_sec.transform('min')
z['margin_sec']=z.time_sec - z.win_time
# adjusted time: residual vs moisture + sled, fit on 2023-2024 finished rows only
fit=z[(z.date<'2025-01-01') & z.time_sec.notna() & z.moisture.notna() & z.sled.notna()]
X=np.c_[np.ones(len(fit)), fit.moisture, fit.sled, fit.moisture**2]
coef,*_=np.linalg.lstsq(X, fit.time_sec.values, rcond=None)
print("adj coef", coef)
Xa=np.c_[np.ones(len(z)), z.moisture.fillna(fit.moisture.mean()), z.sled.fillna(fit.sled.mean()), z.moisture.fillna(fit.moisture.mean())**2]
z['adj_time']=z.time_sec - Xa@coef
z['adj_time_vs_win']=z.adj_time - z.groupby('rid').adj_time.transform('min')

# horse history: previous starts strictly before current date (same horse name key)
z['hkey_']=z.horse
z=z.sort_values(['hkey_','date','race_no']).reset_index(drop=True)
g=z.groupby('hkey_', sort=False)
z['prev_time']=g.time_sec.shift(1)
z['prev_margin']=g.margin_sec.shift(1)
z['prev_adj_time']=g.adj_time.shift(1)
z['prev_adj_margin']=g.adj_time_vs_win.shift(1)
z['prev_rid_chk']=g.rid.shift(1)
# best adjusted time over previous up to 3 starts
pa=[g.adj_time.shift(k) for k in (1,2,3)]
z['best3_adj_time']=pd.concat(pa,axis=1).min(axis=1)
pm=[g.margin_sec.shift(k) for k in (1,2,3)]
z['best3_margin']=pd.concat(pm,axis=1).min(axis=1)
z['prev2_finish']=g.finish.shift(2)
# check prev_rid consistency
ok=(z.prev_rid_chk.isna() & z.prev_rid.isna()) | (z.prev_rid_chk==z.prev_rid)
print("prev rid consistent", ok.mean(), z.prev_rid.notna().mean())
# if inconsistent, recompute via prev_rid mapping
tm=z.set_index(['rid','hkey_'])
def lookup(col):
    idx=pd.MultiIndex.from_arrays([z.prev_rid, z.hkey_])
    return tm[col].reindex(idx).values
for c_src,c_dst in [('time_sec','prev_time'),('margin_sec','prev_margin'),('adj_time','prev_adj_time'),('adj_time_vs_win','prev_adj_margin')]:
    z[c_dst]=lookup(c_src)
print("prev time coverage among has_prev", z.loc[z.prev_rid.notna(),'prev_time'].notna().mean())

# within-race ranks (lower time = better). NaN stays NaN
for c in ['prev_adj_time','best3_adj_time','prev_margin','best3_margin','prev_adj_margin']:
    z[c+'_rank']=z.groupby('rid')[c].rank(method='min')
    z[c+'_rel']=z[c]-z.groupby('rid')[c].transform('mean')

# race meta
z=z.merge(Rr, on='rid', how='left')
T=pd.read_csv("/workspace/banma_winter_temp_moisture_20261214/outputs/race_temp_pit.csv")
z=z.merge(T[['rid','temp_c','post_time','night']].rename(columns={'post_time':'post_time_T'}), on='rid', how='left')
z['post_time']=z.post_time.fillna(z.post_time_T)
z['post_hour']=z.post_time.astype(str).str.slice(0,2).where(z.post_time.notna()).astype(float)
W=json.load(open(V+"age3_gate2_prod_20261228/repo/frontend/src/data/weather_obihiro.json"))['days']
z['precip_day']=z.date.map(lambda d: W.get(d,{}).get('precip', np.nan))
z['rh_day']=z.date.map(lambda d: W.get(d,{}).get('rh', np.nan))

# weight reduction: sled relative? not available. trainer available.
# sled burden ratio using previous official body weight
z['sled_per_bw']=z.sled / z.prev_bw
z['sled_per_bw_rank']=z.groupby('rid').sled_per_bw.rank(method='min')

# scratch adjacency: horses in audit with status withdrawn/excluded in same race
scr=A[A.status.isin(['withdrawn','excluded'])][['rid','umaban','gate','status']]
scr_map=scr.groupby('rid').umaban.apply(list).to_dict()
z['n_scratch_race']=z.rid.map(lambda r: len(scr_map.get(r,[]))).fillna(0)
def adj(row):
    s=scr_map.get(row.rid)
    if not s: return 0
    return int(any(abs(int(row.umaban)-int(u))==1 for u in s))
z['adj_scratch']=z.apply(adj, axis=1)
print("races with scratch", len(scr_map), "adj rows", z.adj_scratch.sum())

# placed flag: use is_top3; for deadheat, placed includes payout horses
z['placed_']=z.placed.astype(bool) if z.placed.dtype==bool else z.placed.astype(str).isin(['True','1','1.0'])
print(pd.crosstab(z.placed_, z.is_top3))
z.to_pickle("_horses_enriched.pkl")

# race table
R=b[['rid','date','layer','hit','pay','zero','box','deadheat']].merge(rf.drop(columns=['date','layer','hit','pay','box','deadheat']), on='rid', how='left')
meta=z.groupby('rid').agg(post_hour=('post_hour','first'), temp_c=('temp_c','first'), precip_day=('precip_day','first'), rh_day=('rh_day','first'),
    weather_txt=('weather_txt','first'), race_name=('race_name','first'), race_cond=('race_cond','first'), n_scratch_race=('n_scratch_race','first'),
    meeting_day=('meeting_day','first'), night=('night','first')).reset_index()
R=R.merge(meta, on='rid', how='left')
R['year']=R.date.str[:4].astype(int); R['month']=R.date.str[5:7].astype(int)
R.to_pickle("_races_enriched.pkl")
print(R.shape, R.cat.value_counts().to_dict())
print("temp coverage", R.temp_c.notna().mean(), "post_hour", R.post_hour.notna().mean(), "precip", R.precip_day.notna().mean(), "weather_txt", R.weather_txt.notna().mean())
