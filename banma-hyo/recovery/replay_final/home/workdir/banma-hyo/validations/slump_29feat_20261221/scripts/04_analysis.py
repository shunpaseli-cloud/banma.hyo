#!/usr/bin/env python3
import json, pandas as pd, numpy as np
from scipy import stats
OUT='outputs/'
rl=pd.read_csv('work/race_level_oct_dec21.csv').sort_values('rid').reset_index(drop=True)
D='/home/workdir/banma-hyo/validations/sel_pick_deploy_20261217/repo/frontend/'
feat=json.load(open(D+'src/data/learned_model.json'))['features']
# finishes
R=json.load(open(D+'src/data/results_from_pdf.json'))['races']
V=json.load(open(D+'public/verified-results.json'))['races']
fin={}
for rid,rows in R.items():
    n=len(rows)
    for x in rows:
        f=x.get('finish')
        fin[(rid,int(x['umaban']))]=(float(f) if isinstance(f,(int,float)) and f>=1 else n+1, n)
for rid,v in V.items():
    if rid in R and not rid.startswith('20261221'): continue
    fs=v['finishes']; n=len(fs)
    for x in fs:
        f=x.get('finish')
        fin[(rid,int(x['umaban']))]=(float(f) if isinstance(f,(int,float)) and f>=1 else n+1, n)
LAY={'Y':'≤3歳','O_normal':'≥4歳平場','O_graded':'重賞'}
rl['layer_jp']=rl.layer.map(LAY)
# ---------- daily table
def jp(d):
    y,m,dd=d.split('-'); return f'{int(m)}月{int(dd)}日'
rows=[]
for d,g in rl.groupby('date'):
    row={'日付':jp(d),'系列':g.series.iloc[0],'R数':len(g)}
    for tag,h,p in [('実績','hit_act','pay_act'),('再現','hit_repro','pay_repro'),('公開','hit_pub','pay_pub')]:
        if tag=='公開' and g.box_pub.isna().all():
            row[f'{tag}_的中']=None; row[f'{tag}_的中率%']=None; row[f'{tag}_参考回収率%']=None; continue
        row[f'{tag}_的中']=int(g[h].sum()); row[f'{tag}_的中率%']=round(g[h].mean()*100,1); row[f'{tag}_参考回収率%']=round(g[p].sum()/len(g)/6*100,1)
    for L,nm in LAY.items():
        q=g[g.layer==L]
        row[f'実績_{nm}']=f'{int(q.hit_act.sum())}/{len(q)}' if len(q) else '0/0'
        row[f'再現_{nm}']=f'{int(q.hit_repro.sum())}/{len(q)}' if len(q) else '0/0'
    both=g.box_pub.notna()
    row['公開と再現のBOX相違R数']=int((g.loc[both,'box_pub'].map(lambda s:'-'.join(sorted(s.split('-'),key=int)))!=g.loc[both,'box_repro'].map(lambda s:'-'.join(sorted(str(s).split('-'),key=int)))).sum()) if both.any() else None
    row['公式水分平均%']=round(g.official.mean(),2)
    row['前日帯yhat']=round(g.yhat.mean(),2) if g.yhat.notna().any() else None
    row['推奨_的中/推奨R(実績)']=f"{int(g[g.recommended==1].hit_act.sum())}/{int((g.recommended==1).sum())}" if (g.recommended==1).any() else '-'
    row['三連単配当中央値']=g.tri_yen.median()
    rows.append(row)
daily=pd.DataFrame(rows)
daily.to_csv('daily_oct_dec21.csv',index=False,encoding='utf-8-sig')
# ---------- periods
def per(df,h,p):
    o={'n':len(df),'hits':int(df[h].sum()),'rate':round(df[h].mean()*100,1) if len(df) else None,'roi':round(df[p].sum()/len(df)/6*100,1) if len(df) else None}
    for L,nm in LAY.items():
        q=df[df.layer==L]; o[nm]=f'{int(q[h].sum())}/{len(q)}' + (f' ({q[h].mean()*100:.1f}%)' if len(q) else '')
    return o
P=[]
periods=[('10月3日〜10月31日','2026-10-03','2026-10-31'),('11月1日〜11月2日','2026-11-01','2026-11-02'),('11月6日〜11月15日','2026-11-06','2026-11-15'),
 ('11月16日〜12月21日','2026-11-16','2026-12-21'),('11月1日〜11月15日','2026-11-01','2026-11-15'),('11月全体','2026-11-01','2026-11-30'),('12月4日〜12月21日','2026-12-01','2026-12-21'),
 ('11月1日〜12月21日','2026-11-01','2026-12-21'),('10月3日〜11月15日','2026-10-03','2026-11-15')]
for nm,a,b in periods:
    q=rl[(rl.date>=a)&(rl.date<=b)]
    P.append({'期間':nm,'系列':'実績(公開優先)',**per(q,'hit_act','pay_act')})
    P.append({'期間':nm,'系列':'現行本番再現',**per(q,'hit_repro','pay_repro')})
per_df=pd.DataFrame(P); per_df.to_csv(OUT+'period_summary.csv',index=False,encoding='utf-8-sig')
print(per_df.to_string())
# weekly
rl['dt']=pd.to_datetime(rl.date)
wk=[]
for d,g in rl.groupby('date'):
    pass
# changepoint scan on actual series
days=sorted(rl.date.unique())
cp=[]
for col in ['hit_act','hit_repro']:
    for i in range(3,len(days)-2):
        a=rl[rl.date<days[i]]; b=rl[rl.date>=days[i]]
        t=[[a[col].sum(),len(a)-a[col].sum()],[b[col].sum(),len(b)-b[col].sum()]]
        pv=stats.fisher_exact(t)[1]
        cp.append(dict(series=col,split_from=jp(days[i]),h_before=int(a[col].sum()),n_before=len(a),rate_before=round(a[col].mean()*100,1),roi_before=round(a[col.replace('hit','pay')].sum()/len(a)/6*100,1),
                       h_after=int(b[col].sum()),n_after=len(b),rate_after=round(b[col].mean()*100,1),roi_after=round(b[col.replace('hit','pay')].sum()/len(b)/6*100,1),fisher_p=round(pv,4)))
cp=pd.DataFrame(cp); cp.to_csv(OUT+'changepoint_scan.csv',index=False,encoding='utf-8-sig')
for col in ['hit_act','hit_repro']:
    x=cp[cp.series==col].copy(); x['gap']=x.rate_before-x.rate_after
    print(col); print(x.sort_values('fisher_p').head(5).to_string())
# ---------- horse features
def prep(fn, variant):
    h=pd.read_csv(fn)
    h['finish']=[fin.get((r,int(n)),(np.nan,np.nan))[0] for r,n in zip(h.rid,h.no)]
    h['nf']=[-f for f in h.finish]  # higher = better
    h=h.merge(rl[['rid','layer','hit_act','hit_repro','box_repro','box_pub','series','official','yhat']],on='rid',how='inner')
    # within-race z
    for f in feat:
        g=h.groupby('rid')[f]
        sd=g.transform('std'); mu=g.transform('mean')
        h['z_'+f]=np.where(sd>0,(h[f]-mu)/sd,0.0)
        h.loc[h[f].isna(),'z_'+f]=0.0
    h['pct_rank_finish']=h.groupby('rid').finish.rank(pct=True)
    return h
full=prep('work/horse_features29_full.csv','full')
asp=prep('work/horse_features29_aspred.csv','aspred')
def period_of(d):
    if d<='2026-10-31': return 'P0_10月'
    if d<='2026-11-15': return 'P1_11月1日〜11月15日'
    return 'P2_11月16日〜12月21日'
for h in (full,asp): h['per']=h.date.map(period_of)
# Spearman feature vs finish-goodness (nf) within race, averaged
def race_corr(h):
    out=[]
    for rid,g in h.groupby('rid'):
        if g.finish.nunique()<2: continue
        row={'rid':rid}
        for f in feat:
            if g[f].nunique()<2: row[f]=np.nan
            else: row[f]=stats.spearmanr(g[f],g.nf)[0]
        out.append(row)
    c=pd.DataFrame(out).merge(rl[['rid','date','layer']],on='rid')
    c['per']=c.date.map(period_of)
    return c
cf=race_corr(full); ca=race_corr(asp)
# axis A: flown vs missed
def box_of(r, series):
    b = r.box_pub if (series=='act' and isinstance(r.box_pub,str)) else r.box_repro
    return set(int(x) for x in str(b).split('-'))
def axisA(h, series, miss_only=True):
    res=[]
    rl_idx=rl.set_index('rid')
    for rid,g in h.groupby('rid'):
        r=rl_idx.loc[rid]
        hit = r.hit_act if series=='act' else r.hit_repro
        if miss_only and hit!=0: continue
        box=box_of(r,series)
        gg=g.copy(); gg['top3']=gg.finish<=3
        flown=gg[(gg.no.isin(box))&(~gg.top3)]
        missed=gg[(~gg.no.isin(box))&(gg.top3)]
        if len(flown)==0 or len(missed)==0: continue
        row={'rid':rid,'date':r.date,'layer':r.layer,'per':period_of(r.date)}
        for f in feat:
            row['d_'+f]=missed['z_'+f].mean()-flown['z_'+f].mean()
            row['raw_m_'+f]=missed[f].mean(); row['raw_f_'+f]=flown[f].mean()
        row['flown']='-'.join(map(str,sorted(flown.no))); row['missed']='-'.join(map(str,sorted(missed.no)))
        row['n_in_top3']=int(gg[gg.no.isin(box)].top3.sum())
        res.append(row)
    return pd.DataFrame(res)
A_full_act=axisA(full,'act'); A_asp_act=axisA(asp,'act'); A_full_repro=axisA(full,'repro')
# model weights
MN=json.load(open(D+'src/data/learned_model.json'))['final']['finish']; MR=json.load(open(D+'src/data/learned_model_rain.json'))['final']['finish']
rows=[]
for j,f in enumerate(feat):
    row={'特徴':f,'雨モデル重み':round(MR['b'][j+1],4),'通常モデル重み':round(MN['b'][j+1],4)}
    for nm,c in [('full',cf),('aspred',ca)]:
        for p in ['P0_10月','P1_11月1日〜11月15日','P2_11月16日〜12月21日']:
            v=c[c.per==p][f].dropna()
            row[f'相関_{nm}_{p}']=round(v.mean(),3)
        v0=c[c.per=='P0_10月'][f].dropna(); v2=c[c.per=='P2_11月16日〜12月21日'][f].dropna(); vnd=c[c.date>='2026-11-01'][f].dropna()
        row[f'相関変化_10月→不調期_{nm}']=round(v2.mean()-v0.mean(),3)
        row[f'相関_11月1日〜12月21日_{nm}']=round(vnd.mean(),3)
        try: row[f'変化p_{nm}']=round(stats.mannwhitneyu(v0,v2)[1],3)
        except: row[f'変化p_{nm}']=None
        row[f'符号反転_{nm}']=bool(np.sign(v0.mean())!=np.sign(v2.mean()) and abs(v0.mean())>0.03)
    for nm,A in [('full',A_full_act),('aspred',A_asp_act)]:
        for p,lab in [(None,'全期間外れ'),('P2_11月16日〜12月21日','不調期外れ'),('P0_10月','10月外れ')]:
            a=A if p is None else A[A.per==p]
            v=a['d_'+f].dropna()
            row[f'激走−飛び_{nm}_{lab}']=round(v.mean(),3) if len(v) else None
            row[f'同方向割合%_{nm}_{lab}']=round((np.sign(v)==np.sign(v.mean())).mean()*100,1) if len(v) else None
        a=A[A.per=='P2_11月16日〜12月21日']
        # contribution difference: weight(rain) * z diff (rain model used for published)
        row[f'寄与差_雨重み×z差_{nm}_不調期外れ']=round(MR['b'][j+1]*a['d_'+f].mean(),4)
    # distribution shift of raw feature means
    for nm,h in [('full',full),('aspred',asp)]:
        row[f'平均値_10月_{nm}']=round(h[h.per=='P0_10月'][f].mean(),3)
        row[f'平均値_不調期_{nm}']=round(h[h.per=='P2_11月16日〜12月21日'][f].mean(),3)
        s=h[h.per=='P0_10月'][f].std()
        row[f'分布シフトSD単位_{nm}']=round((h[h.per=='P2_11月16日〜12月21日'][f].mean()-h[h.per=='P0_10月'][f].mean())/s,3) if s and s>0 else None
    rows.append(row)
F29=pd.DataFrame(rows)
F29.to_csv('feature_29_shift.csv',index=False,encoding='utf-8-sig')
# miss race patterns
mp=A_full_act[['rid','date','layer','per','flown','missed','n_in_top3']].copy()
for _,r in mp.iterrows():
    a=A_full_act[A_full_act.rid==r.rid].iloc[0]
    # which feature 'explains' missed horses: direction aligned with October correlation sign
    sc={}
    for j,f in enumerate(feat):
        base=cf[cf.per=='P0_10月'][f].mean()
        sc[f]=a['d_'+f]*np.sign(base) if not np.isnan(a['d_'+f]) else 0
    srt=sorted(sc.items(), key=lambda kv: kv[1])
    mp.loc[_,'10月基準で逆行した特徴上位3']=', '.join(f'{k}({v:+.2f})' for k,v in srt[:3])
    mp.loc[_,'激走馬が飛び馬より大きかった特徴上位3']=', '.join(f"{k}({a['d_'+k]:+.2f})" for k in sorted(feat,key=lambda k:-a['d_'+k])[:3])
mp=mp.merge(rl[['rid','box_pub','box_repro','hit_act','hit_repro','series','tri_yen','official']],on='rid')
mp['日付']=mp.date.map(jp); mp['層']=mp.layer.map(LAY)
mp.to_csv('miss_race_patterns.csv',index=False,encoding='utf-8-sig')
A_full_act.to_csv('work/axisA_full_act.csv',index=False); A_asp_act.to_csv('work/axisA_aspred_act.csv',index=False); A_full_repro.to_csv('work/axisA_full_repro.csv',index=False)
cf.to_csv('work/race_corr_full.csv',index=False); ca.to_csv('work/race_corr_aspred.csv',index=False)
full.to_csv('work/horse_full_with_finish.csv',index=False); asp.to_csv('work/horse_aspred_with_finish.csv',index=False)
print('miss races A', len(A_full_act), A_full_act.groupby('per').size().to_dict())
print('finish missing', int(full.finish.isna().sum()), len(full))
