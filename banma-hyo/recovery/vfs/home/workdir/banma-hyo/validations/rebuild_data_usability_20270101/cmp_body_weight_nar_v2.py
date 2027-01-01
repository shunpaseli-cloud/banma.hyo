
import pandas as pd, numpy as np
pd.set_option('display.width', 250); pd.set_option('display.max_rows', 300)
OUT='/home/workdir/banma-hyo/validations/rebuild_data_usability_20270101/'
S='/home/workdir/banma-v2-rebuild/share_for_lambda/'
hl=pd.read_csv('/tmp/nar2026_12_lambda_chk/202612_horselist.csv',encoding='utf-8-sig')
rl=pd.read_csv('/tmp/nar2026_12_lambda_chk/202612_racelist.csv',encoding='utf-8-sig')
pb=pd.read_csv('/tmp/nar2026_12_lambda_chk/202612_payback.csv',encoding='utf-8-sig')
hl=hl[hl['競馬場']=='帯広ば'].copy(); rl=rl[rl['競馬場']=='帯広ば'].copy(); pb=pb[pb['競馬場']=='帯広ば'].copy()
print('NAR obihiro dates', sorted(hl['競走年月日'].unique()))
for d in (hl,rl,pb):
    d['rid']=d['競走年月日'].astype(str)+'-R'+d['レース番号'].astype(int).map('{:02d}'.format)
hl['umaban']=hl['馬番'].astype(int)
hl['nar_bw']=pd.to_numeric(hl['馬体重'],errors='coerce')
bw=pd.read_csv(S+'body_weight_20261228_20261230.csv')
bw21=pd.read_csv(S+'phase5_rebuild/fwd_bw_20261221.csv')
rows=[]
for name,src,col in [('12月28-30日 PDF',bw,'body_weight_today'),('12月21日 NAR成績ページ',bw21,'bw_official')]:
    j=src.merge(hl[['rid','umaban','馬名','nar_bw','着順','負担重量']],on=['rid','umaban'],how='outer',indicator=True)
    both=j[col].notna()&j.nar_bw.notna()
    eq=((j[col]-j.nar_bw).abs()<1e-6)
    r=dict(source=name,rows=len(src),keys_both=int((j._merge=='both').sum()),src_only=int((j._merge=='left_only').sum()),nar_only=int((j._merge=='right_only').sum()),
           both_nonnull=int(both.sum()),bw_equal=int((eq&both).sum()),bw_match_rate=round((eq&both).sum()/max(both.sum(),1),5),
           name_equal=int((j.horse==j['馬名']).sum()))
    rows.append(r); print(r)
    bad=j[both&~eq]
    if len(bad): print(bad[['rid','umaban','horse','馬名',col,'nar_bw']].to_string())
    print('nar bw missing', j.nar_bw.isna().sum(), 'src missing', j[col].isna().sum())
    print(j[j.nar_bw.isna()|j[col].isna()][['rid','umaban','horse',col,'nar_bw','着順']].to_string())
pd.DataFrame(rows).to_csv(OUT+'cmp_body_weight_vs_nar_monthly.csv',index=False)
# 12/21 finish check
j=bw21.merge(hl[['rid','umaban','着順']],on=['rid','umaban'])
# results 12/28-30 finish vs NAR
res=pd.read_csv('/home/workdir/banma-v2-rebuild/data_ro/results_20261228_20261230.csv',encoding='utf-8-sig')
k=bw.merge(res[['rid','umaban','finish','status']],on=['rid','umaban']).merge(hl[['rid','umaban','着順']],on=['rid','umaban'],how='left')
kn=pd.to_numeric(k['着順'],errors='coerce')
print('12/28-30 finish vs NAR: equal', ((k.finish==kn)|(k.finish.isna()&kn.isna())).sum(),'/',len(k))
bad=k[~((k.finish==kn)|(k.finish.isna()&kn.isna()))]
print(bad[['rid','umaban','horse','finish','status','着順']].to_string())
# sled vs burden
k['burden']=pd.to_numeric(k['weight_reduction_mark'].map(lambda x: np.nan),errors='coerce')
hl['burden']=pd.to_numeric(hl['負担重量'].astype(str).str.replace('☆','').str.replace('△',''),errors='coerce')
hl['mark']=hl['負担重量'].astype(str).str.extract(r'(☆|△)')[0]
k=k.merge(hl[['rid','umaban','burden','mark']],on=['rid','umaban'],how='left')
print('sled match', (k.sled_weight==k.burden).sum(),'/',len(k))
print('mark match', (k.weight_reduction_mark.fillna('')==k.mark.fillna('')).sum(),'/',len(k))
# payouts
pb['tri']=pb['３連単組番馬番1'].astype('Int64').astype(str)+'-'+pb['３連単組番馬番2'].astype('Int64').astype(str)+'-'+pb['３連単組番馬番3'].astype('Int64').astype(str)
rr=pd.read_csv(S+'results_races_20261228_20261230.csv')
q=rr.merge(pb[['rid','tri','３連単払戻金（円）']],on='rid',how='left')
print('trifecta combo vs NAR', (q.trifecta_combos.astype(str)==q.tri).sum(),'/',len(q), 'pay', (q.trifecta_yen_per_100==q['３連単払戻金（円）']).sum())
q=q.merge(rl[['rid','馬場']],on='rid',how='left')
print('moisture vs NAR 馬場', ((q.moisture_pct_postrace-pd.to_numeric(q['馬場'],errors='coerce')).abs()<1e-6).sum(),'/',len(q))
# 12/21 races moisture
r21=rl[rl.rid.str.startswith('20261221')][['rid','馬場','頭数']]
print(r21.to_string())
