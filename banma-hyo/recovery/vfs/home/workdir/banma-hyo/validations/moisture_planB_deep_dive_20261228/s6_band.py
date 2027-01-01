from common import *
FITS=pickle.load(open('fits_cache.pkl','rb'))
lam,nmin,h,tb=10,1,1.0,0.5
rows=[]
for per in ['inner_train_2023_2024','train_2023_2025']:
    raw=[]
    for b in range(NB):
        f=FITS[('band',per,lam,b)]
        raw.append(dict(mode='base', w=np.nan, mult=f['mult'].copy() if f['n']>=nmin else ONE.copy(), n=f['n']))
    prm=smooth_bins(raw,h)
    prm=[dict(p, mult=(1-tb)*p['mult']+tb*ONE) for p in prm]
    for b in range(NB):
        row=dict(stage=per, moisture_bin_pct=BINS[b]/10, fit_races=raw[b]['n'])
        for j in range(29): row[FEATN[j]]=round(float(prm[b]['mult'][j]),4)
        rows.append(row)
T=pd.DataFrame(rows); T.to_csv('band_diff_only_parameters.csv',index=False,encoding='utf-8-sig')
for per,g in T.groupby('stage'):
    F=FEATN
    dev=(g[F]-1).abs()
    print(per, 'max |mult-1|', round(dev.values.max(),3), 'mean |mult-1|', round(dev.values.mean(),3))
    print(' per-feature range across bins (max-min), top:', (g[F].max()-g[F].min()).sort_values(ascending=False).head(6).round(3).to_dict())
    print(' body_weight by bin:', dict(zip(g.moisture_bin_pct, g.body_weight)))
