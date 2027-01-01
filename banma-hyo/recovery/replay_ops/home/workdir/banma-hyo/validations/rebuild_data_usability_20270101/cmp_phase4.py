
import pandas as pd, numpy as np, json
pd.set_option('display.width', 250); pd.set_option('display.max_columns', 40); pd.set_option('display.max_rows', 300)
OUT='/home/workdir/banma-hyo/validations/rebuild_data_usability_20270101/'
S='/home/workdir/banma-v2-rebuild/share_for_lambda/'
p4=pd.read_csv(S+'phase4_time_components.csv.gz')
h=pd.read_pickle('/home/workdir/banma-hyo/validations/missed_horse_profile_20270101/horse_dataset.pkl')
tf=pd.read_csv('/home/workdir/banma-hyo/validations/adjusted_time_salvage_20261228/time_features.csv')
print('dup p4', p4.duplicated(['rid','umaban']).sum(), 'dup h', h.duplicated(['rid','umaban']).sum())
m=p4.merge(h,on=['rid','umaban'],how='outer',suffixes=('_p4','_h'),indicator=True)
print(m._merge.value_counts().to_dict())
print('horse name mismatch', (m.horse_p4!=m.horse_h).sum(), 'layer mismatch', (m.layer_p4!=m.layer_h).sum(), 'date mismatch',(m.date_p4!=m.date_h).sum())
rows=[]
def cmp(a,b,name,ref):
    both=a.notna()&b.notna()
    eq=((a-b).abs()<1e-6)|(~a.notna()&~b.notna())
    r=dict(col=name,ref=ref,n=len(a),match_incl_nan=eq.mean(),both_nonnull=both.sum(),match_both=( ((a-b).abs()<1e-6)&both).sum()/max(both.sum(),1),
           na_share=a.isna().mean(), na_ref=b.isna().mean(), na_mismatch=(a.isna()!=b.isna()).sum(), corr=a[both].corr(b[both]) if both.sum()>2 else np.nan,
           maxabsdiff=(a[both]-b[both]).abs().max() if both.sum() else np.nan)
    rows.append(r)
for c in ['pt_prev_margin','pt_best3_margin','pt_prev_time','pt_best3_time','prev_start_moisture','prev_start_sled','red_kg']:
    cmp(m[c+'_p4'], m[c+'_h'], c, 'missed_horse_profile horse_dataset')
t=p4.merge(tf,on=['rid','umaban'],how='left')
cmp(t.pt_prev_margin,t.pmargin,'pt_prev_margin','time_features.pmargin')
cmp(t.pt_best3_margin,t.best3,'pt_best3_margin','time_features.best3')
cmp(t.pt_prev_margin,t.prev_margin,'pt_prev_margin','horse_dataset.prev_margin')
cmp(t.pt_best3_margin,t.best3_margin,'pt_best3_margin','horse_dataset.best3_margin')
res=pd.DataFrame(rows); print(res.to_string())
res.to_csv(OUT+'cmp_phase4_time_components.csv',index=False)
# outliers
for c in ['pt_prev_margin','pt_best3_margin','pt_prev_time','pt_best3_time','prev_start_moisture','prev_start_sled','red_kg']:
    s=p4[c]; print(c, s.describe()[['count','mean','min','50%','max']].round(2).to_dict(), 'neg', (s<0).sum())
print('red_kg values', p4.red_kg.value_counts(dropna=False).to_dict())
# by year missing
p4['year']=p4.date.str[:4]
print(p4.groupby('year')[['pt_prev_margin','pt_best3_margin','pt_prev_time','pt_best3_time','prev_start_moisture','prev_start_sled']].apply(lambda d: d.isna().mean()).round(4))
# mismatches best3
mm=t[(t.pt_best3_margin.notna()&t.best3.notna())&((t.pt_best3_margin-t.best3).abs()>1e-6)]
print('best3 mismatch rows', len(mm)); print(mm[['rid','umaban','horse_x','pt_best3_margin','best3','n_prev_timed']].head(10).to_string())
print(mm.date.str[:4].value_counts().to_dict())
