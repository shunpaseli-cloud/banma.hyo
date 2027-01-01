
import pandas as pd, numpy as np
pd.set_option('display.width', 250); pd.set_option('display.max_rows', 300); pd.set_option('display.max_columns', 30)
OUT='/home/workdir/banma-hyo/validations/rebuild_data_usability_20270101/'
D='/home/workdir/banma-v2-rebuild/data_scraped/'
h=pd.read_csv(D+'history_2019_2021.csv')
hr=pd.read_csv(D+'history_races_2019_2021.csv')
a=pd.read_csv('/home/workdir/banma-hyo/data_dig_lambda2/outputs/a_history_2019_2022.csv',low_memory=False)
a=a[a.date<='2021-12-31'].copy()
print('pdf hist', h.shape, h.date.min(), h.date.max(), 'races', h.rid.nunique(), 'days', h.date.nunique())
print('lambda2 a <=2021', a.shape, a.date.min(), a.date.max(), 'races', a.rid.nunique(), 'days', a.date.nunique())
h['ym']=h.date.str[:7]; a['ym']=a.date.str[:7]
cov=pd.DataFrame({'pdf_races':h.groupby('ym').rid.nunique(),'nar_races':a.groupby('ym').rid.nunique(),'pdf_days':h.groupby('ym').date.nunique(),'nar_days':a.groupby('ym').date.nunique()}).fillna(0).astype(int)
print(cov.to_string())
cov.to_csv(OUT+'coverage_history_2019_2021_by_month.csv')
print('status', h.status.value_counts(dropna=False).to_dict())
print('race_status', hr.race_status.value_counts(dropna=False).to_dict())
print('dup keys pdf', h.duplicated(['rid','umaban']).sum(), 'nar', a.duplicated(['rid','umaban']).sum())
j=h.merge(a,on=['rid','umaban'],how='outer',suffixes=('','_n'),indicator=True)
print('keys', j._merge.value_counts().to_dict())
b=j[j._merge=='both'].copy()
rows=[]
def add(item, n, ok, note=''):
    rows.append(dict(item=item,n=int(n),match=int(ok),rate=round(ok/max(n,1),5),note=note))
add('馬番キー（PDF側の行のうちNARにある）', (j._merge!='right_only').sum(), (j._merge=='both').sum())
add('馬名', len(b), (b.horse==b.horse_n).sum())
fn=pd.to_numeric(b.post_finish,errors='coerce')
eq=(b.finish==fn)|(b.finish.isna()&fn.isna())
add('着順', len(b), eq.sum(), '欠損同士も一致扱い')
bad=b[~eq]
print('finish mismatch', len(bad)); print(bad[['rid','umaban','horse','finish','status','post_finish']].head(15).to_string())
print(pd.crosstab(bad.status, bad.post_finish.fillna('nan')).to_string() if len(bad) else '')
# sled
add('ばんえい重量（橇）', b.sled_weight.notna().sum(), ((b.sled_weight-b.pre_sled_kg).abs()<1e-6).sum())
add('減量記号', len(b), (b.weight_reduction_mark.fillna('')==b.pre_reduction_mark.fillna('')).sum())
bb=b.body_weight.notna()&b.post_body_weight.notna()
add('馬体重（当日・レース後情報）', bb.sum(), ((b.body_weight-b.post_body_weight).abs()<1e-6)[bb].sum())
tt=b.time_sec.notna()&b.post_time_sec.notna()
add('走破タイム', tt.sum(), ((b.time_sec-b.post_time_sec).abs()<0.05)[tt].sum())
tb=b[(b.time_sec.notna()!=b.post_time_sec.notna())]
print('time nan mismatch', len(tb), tb.status.value_counts().to_dict())
add('性', len(b), (b.sex==b.pre_sex).sum())
add('年齢', len(b), (b.age==b.pre_age).sum())
# race-level
ar=a.groupby('rid').agg(moist=('post_moisture_pct','first')).reset_index()
rq=hr.merge(ar,on='rid',how='left')
mm=rq.moisture_pct_postrace.notna()&rq.moist.notna()
add('レース水分（レース後公表）', mm.sum(), ((rq.moisture_pct_postrace-rq.moist).abs()<1e-6)[mm].sum())
print('moisture missing pdf', rq.moisture_pct_postrace.isna().sum(), 'nar', rq.moist.isna().sum())
res=pd.DataFrame(rows); print(res.to_string())
res.to_csv(OUT+'cmp_history_2019_2021_vs_nar.csv',index=False)
lo=j[j._merge=='left_only']; ro=j[j._merge=='right_only']
print('pdf only', len(lo), lo.status.value_counts(dropna=False).to_dict(), lo.race_status.value_counts(dropna=False).to_dict())
print('nar only', len(ro), 'races', ro.rid.nunique(), ro.date_n.str[:4].value_counts().to_dict() if len(ro) else '')
# payouts from NAR monthly zips
import zipfile, io, glob
pays=[]
for z in sorted(glob.glob('/home/workdir/banma-hyo/data_dig_lambda2/raw/monthly/races_20{19,20,21}_*.zip')):
    with zipfile.ZipFile(z) as zf:
        for n in zf.namelist():
            if 'payback' in n:
                p=pd.read_csv(io.BytesIO(zf.read(n)),encoding='utf-8-sig')
                p=p[p['競馬場']=='帯広ば']
                pays.append(p)
pb=pd.concat(pays)
pb['rid']=pb['競走年月日'].astype(str)+'-R'+pb['レース番号'].astype(int).map('{:02d}'.format)
c=['３連単組番馬番1','３連単組番馬番2','３連単組番馬番3']
pb['tri']=pb[c].apply(lambda r: '-'.join(str(int(x)) for x in r) if r.notna().all() else '', axis=1)
print('nar payback races', pb.rid.nunique(), 'dup', pb.rid.duplicated().sum())
q=hr.merge(pb[['rid','tri','３連単払戻金（円）']],on='rid',how='left')
held=q[q.race_status=='held'] if 'held' in set(q.race_status) else q
def norm(s):
    return s.fillna('').astype(str).str.replace('－','-').str.replace(' ','')
q['tri_pdf']=norm(q.trifecta_combos)
multi=q.tri_pdf.str.contains('[/,、|]')
print('multi trifecta pdf', multi.sum())
has=q.tri.notna()
print('pdf races with NAR payback', has.sum(), '/', len(q))
okc=(q.tri_pdf==q.tri.fillna(''))
print('combo match', (okc&has).sum(), '/', has.sum())
okp=(pd.to_numeric(q.trifecta_yen_per_100,errors='coerce')==pd.to_numeric(q['３連単払戻金（円）'],errors='coerce'))
print('pay match', (okp&has).sum(), '/', has.sum())
bd=q[has&(~okc|~okp)]
print(bd[['rid','race_status','trifecta_combos','tri','trifecta_yen_per_100','３連単払戻金（円）','parse_flag']].head(20).to_string())
pd.DataFrame([dict(item='三連単組番', n=int(has.sum()), match=int((okc&has).sum())), dict(item='三連単払戻', n=int(has.sum()), match=int((okp&has).sum()))]).to_csv(OUT+'cmp_history_2019_2021_payouts_vs_nar.csv',index=False)
