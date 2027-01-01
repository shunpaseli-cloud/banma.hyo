import json, glob
import numpy as np, pandas as pd
D=pd.read_pickle('recon_scores.pkl')
r=pd.read_csv('../jockey_weekly_2023_2026/horse_rides_dataset.csv',encoding='utf-8-sig')
D=D.merge(r[['race_id','umaban','horse','jockey']], on=['race_id','umaban'], how='left')
D['mem']=D.horse.astype(str).str.replace(' ','').str.replace('\u3000','')=='メムロボブサップ'
snap={}
for fn in ['../pred_20261228_draft/prod_snapshot/frontend/src/data/prediction_snapshot.json']+glob.glob('../pred_20261228_draft/prod_snapshot/frontend/src/data/posthoc/*.json'):
    for x in json.load(open(fn))['races']:
        snap[x['race_id']]=x
def reco(g, col):
    g=g.copy()
    base=np.maximum(g[col].values, 0.001)
    adj=base-0.05*np.minimum(g.hws.fillna(0).values,3)*np.where(g.mem.values,0,1)
    g['adj']=adj
    g=g.sort_values(['adj','umaban'], ascending=[False,True])
    if g.mem.any():
        mi=g.index[g.mem][0]
        order=[mi]+[i for i in g.index if i!=mi]
        g=g.loc[order]
    ax=g.iloc[0]
    pf=ax.pf if pd.notna(ax.pf) else 0.5
    memrace=bool(g.mem.any())
    return (memrace or pf>=0.65), ax.umaban, pf, g.mem.any()
res=[]
for rid,g in D.groupby('race_id'):
    a=reco(g,'fs_dated'); b=reco(g,'fs_final')
    res.append(dict(race_id=rid, rec_dated=a[0], ax_dated=a[1], pf_dated=a[2], rec_final=b[0], ax_final=b[1], pf_final=b[2]))
R=pd.DataFrame(res)
ov=R[R.race_id.isin(snap)].copy()
ov['saved']=[bool(snap[x]['recommended']) for x in ov.race_id]
ov['saved_ax']=[snap[x]['selection_meta']['axis']['umaban'] for x in ov.race_id]
ov['saved_pf']=[snap[x]['selection_meta']['axis']['past_form'] for x in ov.race_id]
print(len(ov))
print(ov.to_string())
