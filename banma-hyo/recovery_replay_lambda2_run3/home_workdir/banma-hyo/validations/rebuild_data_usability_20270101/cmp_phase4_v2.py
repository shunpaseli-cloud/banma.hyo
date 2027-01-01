
import pandas as pd, numpy as np
pd.set_option('display.width', 250); pd.set_option('display.max_columns', 40); pd.set_option('display.max_rows', 300)
OUT='/home/workdir/banma-hyo/validations/rebuild_data_usability_20270101/'
S='/home/workdir/banma-v2-rebuild/share_for_lambda/'
p4=pd.read_csv(S+'phase4_time_components.csv.gz')
h=pd.read_pickle('/home/workdir/banma-hyo/validations/missed_horse_profile_20270101/horse_dataset.pkl')
tf=pd.read_csv('/home/workdir/banma-hyo/validations/adjusted_time_salvage_20261228/time_features.csv')
hc=[c for c in h.columns if c not in ('date','layer','horse')]
m=p4.merge(h[hc+['horse']],on=['rid','umaban'],how='left',suffixes=('','_h'))
m=m.merge(tf[['rid','umaban','w3','best3','pmargin','n_prev_timed','moisture']],on=['rid','umaban'],how='left')
print(m[m.horse!=m.horse_h][['rid','umaban','horse','horse_h']].to_string())
rows=[]
def cmp(a,b,name,ref):
    both=a.notna()&b.notna()
    eq=((a-b).abs()<1e-6)|(a.isna()&b.isna())
    rows.append(dict(col=name,ref=ref,n=len(a),match_incl_nan=round(eq.mean(),5),both_nonnull=int(both.sum()),
      match_both=round((((a-b).abs()<1e-6)&both).sum()/max(both.sum(),1),5),
      na_share=round(a.isna().mean(),5), na_ref=round(b.isna().mean(),5), na_mismatch=int((a.isna()!=b.isna()).sum()),
      corr=round(a[both].corr(b[both]),5) if both.sum()>2 else np.nan,
      maxabsdiff=(a[both]-b[both]).abs().max() if both.sum() else np.nan))
for c in ['pt_prev_margin','pt_best3_margin','pt_prev_time','pt_best3_time','prev_start_moisture','prev_start_sled','red_kg']:
    cmp(m[c], m[c+'_h'], c, 'missed_horse_profile horse_dataset (copied from p4)')
cmp(m.pt_prev_margin,m.pmargin,'pt_prev_margin','time_features.pmargin')
cmp(m.pt_best3_margin,m.best3,'pt_best3_margin','time_features.best3')
cmp(m.pt_prev_margin,m.prev_margin,'pt_prev_margin','horse_dataset.prev_margin')
cmp(m.pt_best3_margin,m.best3_margin,'pt_best3_margin','horse_dataset.best3_margin')
res=pd.DataFrame(rows); print(res.to_string())
res.to_csv(OUT+'cmp_phase4_time_components.csv',index=False)
for c in ['pt_prev_margin','pt_best3_margin','pt_prev_time','pt_best3_time','prev_start_moisture','prev_start_sled','red_kg']:
    s=p4[c]; print(c, s.describe()[['count','mean','min','50%','max']].round(2).to_dict(), 'neg', int((s<0).sum()))
print('red_kg values', p4.red_kg.value_counts(dropna=False).to_dict())
p4['year']=p4.date.str[:4]
print(p4.groupby('year')[['pt_prev_margin','pt_best3_margin','pt_prev_time','pt_best3_time','prev_start_moisture','prev_start_sled']].apply(lambda d: d.isna().mean()).round(4))
mm=m[(m.pt_best3_margin.notna()&m.best3.notna())&((m.pt_best3_margin-m.best3).abs()>1e-6)]
print('best3 mismatch rows', len(mm)); print(mm[['rid','umaban','horse','pt_best3_margin','best3','n_prev_timed']].head(8).to_string())
print(mm.date.str[:4].value_counts().to_dict())
print('best3 smaller than tf?', (mm.pt_best3_margin<mm.best3).mean(), 'larger', (mm.pt_best3_margin>mm.best3).mean())
