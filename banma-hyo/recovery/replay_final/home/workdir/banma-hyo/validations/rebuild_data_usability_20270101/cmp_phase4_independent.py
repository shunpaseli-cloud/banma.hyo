
import pandas as pd, numpy as np
pd.set_option('display.width', 250); pd.set_option('display.max_rows', 300)
OUT='/home/workdir/banma-hyo/validations/rebuild_data_usability_20270101/'
S='/home/workdir/banma-v2-rebuild/share_for_lambda/'
p4=pd.read_csv(S+'phase4_time_components.csv.gz')
pt=pd.read_csv('/home/workdir/banma-v2-rebuild/data_ro/prerace_time_features.csv',encoding='utf-8-sig')
rt=pd.read_csv('/home/workdir/banma-v2-rebuild/data_ro/run_times_2022_2026.csv',encoding='utf-8-sig')
wr=pd.read_csv(S+'weight_reduction_marks_from_lambda.csv')
h=pd.read_pickle('/home/workdir/banma-hyo/validations/missed_horse_profile_20270101/horse_dataset.pkl')
tf=pd.read_csv('/home/workdir/banma-hyo/validations/adjusted_time_salvage_20261228/time_features.csv')
print('pt rows',len(pt),'dup',pt.duplicated(['rid','umaban']).sum(), pt.date.min(), pt.date.max())
m=p4.merge(pt,on=['rid','umaban'],how='left',suffixes=('','_pt'))
rows=[]
def cmp(a,b,name,ref,rows=rows):
    both=a.notna()&b.notna()
    eq=((a-b).abs()<1e-6)|(a.isna()&b.isna())
    rows.append(dict(col=name,ref=ref,n=len(a),match_incl_nan=round(eq.mean(),5),both_nonnull=int(both.sum()),
      match_both=round((((a-b).abs()<1e-6)&both).sum()/max(both.sum(),1),5),
      na_share=round(a.isna().mean(),5), na_ref=round(b.isna().mean(),5), na_mismatch=int((a.isna()!=b.isna()).sum()),
      corr=round(a[both].corr(b[both]),5) if both.sum()>2 else np.nan,
      maxabsdiff=(a[both]-b[both]).abs().max() if both.sum() else np.nan))
cmp(m.pt_prev_margin,m.prev_margin,'pt_prev_margin','data_ro prerace_time_features.prev_margin')
cmp(m.pt_best3_margin,m.best3_margin,'pt_best3_margin','data_ro prerace_time_features.best3_margin')
cmp(m.pt_prev_time,m.prev_time,'pt_prev_time','data_ro prerace_time_features.prev_time')
cmp(m.pt_prev_margin,m.pmargin.clip(0,30) if 'pmargin' in m else m.pt_prev_margin,'x','x')
rows.pop()
m=m.merge(tf[['rid','umaban','pmargin']],on=['rid','umaban'],how='left')
cmp(m.pt_prev_margin.clip(0,30),m.pmargin,'pt_prev_margin clipped 0-30','time_features.pmargin (clipped 0-30)')
# independent recompute from run_times
rt['umaban']=rt.umaban.astype(int)
print('rt', rt.shape, rt.date.min(), rt.date.max(), rt.status.value_counts(dropna=False).to_dict())
rt['horse_n']=rt.horse.astype(str).str.replace('　','').str.strip()
fin=rt[(rt.status=='finished')&rt.time_sec.notna()].copy()
fin['win']=fin.groupby('rid').time_sec.transform('min')
fin['mg']=fin.time_sec-fin.win
# check win_time col
print('win_time vs min', ((fin.win-fin.win_time).abs()>1e-6).sum())
fin=fin.sort_values(['horse_n','date','rid'])
# target rows: use horse name from h (p4 has NaN names)
tgt=p4[['rid','date','umaban']].merge(h[['rid','umaban','horse']],on=['rid','umaban'])
tgt['horse_n']=tgt.horse.astype(str).str.replace('　','').str.strip()
hist={k:g for k,g in fin.groupby('horse_n')}
out=[]
for r in tgt.itertuples():
    g=hist.get(r.horse_n)
    if g is None: out.append((np.nan,)*4); continue
    past=g[g.date<r.date]
    if len(past)==0: out.append((np.nan,)*4); continue
    l3=past.tail(3)
    out.append((past.mg.iloc[-1], l3.mg.min(), past.time_sec.iloc[-1], l3.time_sec.min()))
tgt[['rc_prev_margin','rc_best3_margin','rc_prev_time','rc_best3_time']]=pd.DataFrame(out,index=tgt.index)
mm=p4.merge(tgt,on=['rid','umaban'])
for c in ['prev_margin','best3_margin','prev_time','best3_time']:
    cmp(mm['pt_'+c],mm['rc_'+c],'pt_'+c,'independent recompute from run_times (finished, date<target)')
res=pd.DataFrame(rows); print(res.to_string())
res.to_csv(OUT+'cmp_phase4_time_components_independent.csv',index=False)
for c in ['prev_margin','best3_margin','prev_time','best3_time']:
    d=mm[((mm['pt_'+c]-mm['rc_'+c]).abs()>1e-6)&mm['pt_'+c].notna()&mm['rc_'+c].notna()]
    print(c,'value mismatches',len(d))
    if len(d): print(d[['rid','umaban','horse','pt_'+c,'rc_'+c]].head(6).to_string())
    d2=mm[mm['pt_'+c].isna()!=mm['rc_'+c].isna()]
    print(c,'nan mismatches',len(d2), 'p4 nan&rc val', int((d2['pt_'+c].isna()).sum()), 'p4 val&rc nan', int((d2['rc_'+c].isna()).sum()))
    if len(d2): print(d2[['rid','umaban','horse','pt_'+c,'rc_'+c]].head(6).to_string()); print(d2.date.str[:4].value_counts().to_dict())
