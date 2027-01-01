
import pandas as pd, numpy as np, json
pd.set_option('display.width', 250); pd.set_option('display.max_rows', 300); pd.set_option('display.max_columns', 30)
OUT='/home/workdir/banma-hyo/validations/rebuild_data_usability_20270101/'
S='/home/workdir/banma-v2-rebuild/share_for_lambda/'
R='/home/workdir/banma-v2-rebuild/'
bw=pd.read_csv(S+'body_weight_20261228_20261230.csv')
bw2=pd.read_csv(S+'phase5_rebuild/fwd_bw_20261228_30.csv')
bw21=pd.read_csv(S+'phase5_rebuild/fwd_bw_20261221.csv')
res=pd.read_csv(R+'data_ro/results_20261228_20261230.csv',encoding='utf-8-sig')
rr=pd.read_csv(S+'results_races_20261228_20261230.csv')
rows=[]
# PDF bw vs NAR bw
a=bw.merge(bw2,on=['rid','umaban'],how='outer',suffixes=('_pdf','_nar'),indicator=True)
print('pdf vs nar keys', a._merge.value_counts().to_dict())
both=a.body_weight_today.notna()&a.bw_official.notna()
print('bw pdf vs nar: both', both.sum(), 'equal', ((a.body_weight_today-a.bw_official).abs()<1e-6)[both].sum(), 'pdf nan', a.body_weight_today.isna().sum(), 'nar nan', a.bw_official.isna().sum())
print(a[a.body_weight_today.isna()|a.bw_official.isna()][['rid','umaban','horse_pdf','body_weight_today','bw_official']].to_string())
print('name mismatch pdf/nar', (a.horse_pdf!=a.horse_nar).sum())
# vs results
b=bw.merge(res,on=['rid','umaban'],how='outer',suffixes=('','_r'),indicator=True)
print('bw vs results keys', b._merge.value_counts().to_dict())
for c,c2 in [('horse','horse_r'),('finish','finish_r'),('time_sec','time_sec_r')]:
    eq=(b[c]==b2) if (b2:=b[c2]) is not None else None
    eqn = ((b[c]-b[c2]).abs()<1e-6) if b[c].dtype!=object else (b[c]==b[c2])
    nanboth=b[c].isna()&b[c2].isna()
    print(c, 'match', int((eqn|nanboth).sum()), '/', len(b))
    bad=b[~(eqn|nanboth)]
    if len(bad): print(bad[['rid','umaban','horse',c,c2,'status_ref','status']].to_string())
# trifecta & moisture per race
g=res.groupby('rid').agg(combo=('trifecta_combo','first'),pay=('trifecta_yen_per_100','first'),moist=('official_moisture_pct_postrace','first'),npay=('trifecta_n_payouts','first')).reset_index()
q=rr.merge(g,on='rid',how='outer',indicator=True)
print('race keys', q._merge.value_counts().to_dict())
print('combo match', (q.trifecta_combos.astype(str)==q.combo.astype(str)).sum(), 'pay match', (q.trifecta_yen_per_100==q.pay).sum(), 'moisture match', ((q.moisture_pct_postrace-q.moist).abs()<1e-6).sum(), 'of', len(q))
print('multi payout races', (q.npay>1).sum())
# bw range
print(bw.body_weight_today.describe().to_dict())
print('bw out of 700-1300', ((bw.body_weight_today<700)|(bw.body_weight_today>1300)).sum())
# 12/21 bw
print('bw21', bw21.shape, bw21.rid.nunique(), bw21.bw_official.describe().to_dict(), 'nan', bw21.bw_official.isna().sum(), 'dup', bw21.duplicated(['rid','umaban']).sum())
H=pd.read_pickle('/home/workdir/banma-hyo/validations/zero_hit_structure_deep_dive_20261228/_horses_enriched2.pkl')
H['umaban']=H.umaban.astype(int)
h21=H[H.date=='2026-12-21']
print('enriched2 12/21 rows', len(h21), 'bw_today nonnull', h21.bw_today.notna().sum(), 'bw_today_ref nonnull', h21.bw_today_ref.notna().sum())
j=bw21.merge(h21[['rid','umaban','horse','bw_today','bw_today_ref','finish']],on=['rid','umaban'],how='outer',indicator=True)
print('bw21 vs enriched keys', j._merge.value_counts().to_dict(), 'name mismatch', (j.horse_x!=j.horse_y).sum())
print(j[j._merge!='both'][['rid','umaban','horse_x','horse_y','_merge']].to_string())
# next-start prev_bw consistency: horses whose previous start is 12/21? check starts features
st=pd.read_pickle('/home/workdir/banma-hyo/validations/jockey_and_sled_affinity_20261228/_starts_features.pkl')
print('starts', type(st), getattr(st,'shape',None))
if isinstance(st,pd.DataFrame):
    print(list(st.columns)[:60]); print(st.date.min() if 'date' in st else '', st.date.max() if 'date' in st else '')
