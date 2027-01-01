
import pandas as pd, numpy as np
pd.set_option('display.width', 250); pd.set_option('display.max_rows', 300)
OUT='/home/workdir/banma-hyo/validations/rebuild_data_usability_20270101/'
S='/home/workdir/banma-v2-rebuild/share_for_lambda/'
p4=pd.read_csv(S+'phase4_time_components.csv.gz')
H=pd.read_pickle('/home/workdir/banma-hyo/validations/zero_hit_structure_deep_dive_20261228/_horses_enriched2.pkl')
H['umaban']=H.umaban.astype(int)
wr=pd.read_csv(S+'weight_reduction_marks_from_lambda.csv')
wr0=pd.read_csv('/home/workdir/banma-v2-rebuild/data_ro/weight_reduction_marks.csv')
print('wrm identical to data_ro copy:', wr.equals(wr0), wr.shape, wr0.shape)
print('mark', wr.mark.value_counts(dropna=False).to_dict(), 'reduction', wr.reduction_kg.value_counts(dropna=False).to_dict())
print(pd.crosstab(wr.mark.fillna('none'), wr.reduction_kg))
m=p4.merge(H[['rid','umaban','prev_moisture','prev_sled','lowj','withdrawn','excluded','prev_date','date']].rename(columns={'date':'date_H'}),on=['rid','umaban'],how='left')
m=m.merge(wr[['rid','umaban','reduction_kg','mark']],on=['rid','umaban'],how='left')
rows=[]
def cmp(a,b,name,ref):
    both=a.notna()&b.notna()
    eq=((a-b).abs()<1e-6)|(a.isna()&b.isna())
    rows.append(dict(col=name,ref=ref,n=len(a),match_incl_nan=round(eq.mean(),5),both_nonnull=int(both.sum()),
      match_both=round((((a-b).abs()<1e-6)&both).sum()/max(both.sum(),1),5),
      na_share=round(a.isna().mean(),5), na_ref=round(b.isna().mean(),5), na_mismatch=int((a.isna()!=b.isna()).sum()),
      corr=round(a[both].corr(b[both]),5) if both.sum()>2 else np.nan))
cmp(m.prev_start_moisture,m.prev_moisture,'prev_start_moisture','enriched2.prev_moisture (前走水分)')
cmp(m.prev_start_sled,m.prev_sled,'prev_start_sled','enriched2.prev_sled (前走橇)')
cmp(m.red_kg,m.reduction_kg,'red_kg','weight_reduction_marks.reduction_kg')
res=pd.DataFrame(rows); print(res.to_string())
res.to_csv(OUT+'cmp_phase4_moisture_sled_reduction.csv',index=False)
d=m[(m.prev_start_moisture.isna()!=m.prev_moisture.isna())]
print('moisture nan mismatch', len(d), d.date.str[:4].value_counts().to_dict())
print(d[['rid','umaban','horse','prev_start_moisture','prev_moisture','prev_date']].head(5).to_string())
d=m[(m.prev_start_moisture.notna()&m.prev_moisture.notna())&((m.prev_start_moisture-m.prev_moisture).abs()>1e-6)]
print('moisture value mismatch', len(d)); print(d[['rid','umaban','horse','prev_start_moisture','prev_moisture','prev_date']].head(8).to_string())
d=m[(m.prev_start_sled.notna()&m.prev_sled.notna())&((m.prev_start_sled-m.prev_sled).abs()>1e-6)]
print('sled value mismatch', len(d)); print(d[['rid','umaban','horse','prev_start_sled','prev_sled']].head(5).to_string())
print('prev_date == date (same day prev)', (m.prev_date==m.date).sum())
print('withdrawn/excluded among p4', m.withdrawn.value_counts(dropna=False).to_dict(), m.excluded.value_counts(dropna=False).to_dict())
x=m[m.horse.isna()]; print(x[['rid','umaban','withdrawn','excluded']].to_string())
print('lowj vs red', pd.crosstab(m.lowj, m.red_kg).to_string())
