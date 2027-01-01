#!/usr/bin/env python3
"""Final slump analysis (read-only inputs). Builds daily table, changepoint, environment, 29-feature shift, miss patterns."""
import json, numpy as np, pandas as pd
from scipy import stats
B='/home/workdir/banma-hyo/validations/slump_29feat_20261221/'
D='/home/workdir/banma-hyo/validations/sel_pick_deploy_20261217/repo/frontend/'
LAY={'Y':'≤3歳','O_normal':'≥4歳平場','O_graded':'重賞'}
def jp(d):
    y,m,dd=str(d).split('-'); return f'{int(m)}月{int(dd)}日'
def norm(s): return '-'.join(sorted(str(s).split('-'),key=int))
rl=pd.read_csv(B+'work/race_level_env.csv').sort_values('rid').reset_index(drop=True)
rl['layer_jp']=rl.layer.map(LAY)
rl['has_pub']=rl.box_pub.notna()
rl['box_diff']=[(norm(a)!=norm(b)) if isinstance(b,str) else np.nan for a,b in zip(rl.box_repro,rl.box_pub)]
POSTHOC={'2026-11-06':'事後保存','2026-11-07':'事後保存','2026-11-14':'事後生成','2026-12-12':'事後生成','2026-12-19':'事後生成'}
def P(d):
    if d<='2026-10-31': return 'P0'
    if d<='2026-11-15': return 'P1'
    if d<='2026-12-19': return 'P2'
    return 'P3'
rl['per']=rl.date.map(P)
PN={'P0':'10月3日〜10月31日','P1':'11月1日〜11月15日','P2':'11月16日〜12月19日','P3':'12月20日〜12月21日'}
# ---------------- daily
rows=[]
for d,g in rl.groupby('date'):
    r={'日付':jp(d),'公開保存区分':(POSTHOC.get(d,'発走前保存') if g.has_pub.any() else '公開保存なし(再現のみ)') ,'R数':len(g)}
    r['公開保存版_的中']=int(g.hit_pub.sum()) if g.has_pub.any() else None
    r['公開保存版_的中率%']=round(g.hit_pub.mean()*100,1) if g.has_pub.any() else None
    r['公開保存版_参考回収率%']=round(g.pay_pub.sum()/len(g)/6,1) if g.has_pub.any() else None
    r['現行本番再現_的中']=int(g.hit_repro.sum()); r['現行本番再現_的中率%']=round(g.hit_repro.mean()*100,1); r['現行本番再現_参考回収率%']=round(g.pay_repro.sum()/len(g)/6,1)
    for L,nm in LAY.items():
        q=g[g.layer==L]
        r[f'公開保存版_{nm}']=f'{int(q.hit_pub.sum())}/{len(q)}' if g.has_pub.any() else '—'
        r[f'現行本番再現_{nm}']=f'{int(q.hit_repro.sum())}/{len(q)}'
    r['実績系列(公開優先)_的中']=int(g.hit_act.sum())
    r['公開と再現のBOX相違R数']=int(g.box_diff.sum()) if g.has_pub.any() else None
    r['推奨_的中/推奨R(公開保存版)']=f"{int(g[g.recommended==1].hit_pub.sum())}/{int((g.recommended==1).sum())}" if (g.recommended==1).any() else '—'
    r['公式水分平均%']=round(g.official.mean(),2)
    r['公式水分帯']='/'.join(f'{k}:{v}' for k,v in g.official.map(lambda x:'<1.8' if x<1.8 else ('1.8〜3.0未満' if x<3.0 else '≥3.0')).value_counts().items())
    r['前日帯yhat']=round(g.yhat.mean(),2) if g.yhat.notna().any() else None
    r['yhat−公式水分']=round((g.yhat-g.official).mean(),2) if g.yhat.notna().any() else None
    r['三連単配当中央値(円)']=int(g.tri_yen.median())
    rows.append(r)
daily=pd.DataFrame(rows)
daily.to_csv(B+'daily_oct_dec21.csv',index=False,encoding='utf-8-sig')
# ---------------- period summary
def per(df,h,p):
    o={'R数':len(df),'的中':int(df[h].sum()),'的中率%':round(df[h].mean()*100,1),'参考回収率%':round(df[p].sum()/len(df)/6,1)}
    for L,nm in LAY.items():
        q=df[df.layer==L]; o[nm]=f'{int(q[h].sum())}/{len(q)}'+(f' ({q[h].mean()*100:.1f}%)' if len(q) else '')
    return o
S=[]
def add(nm,a,b):
    q=rl[(rl.date>=a)&(rl.date<=b)]
    S.append({'期間':nm,'系列':'実績(公開保存版優先)',**per(q,'hit_act','pay_act')})
    S.append({'期間':nm,'系列':'現行本番再現',**per(q,'hit_repro','pay_repro')})
for nm,a,b in [('10月3日〜10月31日','2026-10-01','2026-10-31'),('11月1日〜11月15日','2026-11-01','2026-11-15'),('11月16日〜12月19日','2026-11-16','2026-12-19'),
               ('12月20日〜12月21日','2026-12-20','2026-12-21'),('11月全体(11月1日〜11月30日)','2026-11-01','2026-11-30'),('12月全体(12月4日〜12月21日)','2026-12-01','2026-12-21'),
               ('11月1日〜12月21日','2026-11-01','2026-12-21'),('11月16日〜12月21日','2026-11-16','2026-12-21'),('10月3日〜11月15日','2026-10-01','2026-11-15')]:
    add(nm,a,b)
ps=pd.DataFrame(S); ps.to_csv(B+'outputs/period_summary.csv',index=False,encoding='utf-8-sig')
print(ps.to_string())
# ---------------- changepoint
days=sorted(rl.date.unique()); cp=[]
def ll(x):
    n=len(x); k=x.sum(); p=k/n
    return 0 if k in (0,n) else k*np.log(p)+(n-k)*np.log(1-p)
for col in ['hit_act','hit_repro']:
    for i in range(2,len(days)-1):
        a=rl[rl.date<days[i]]; b=rl[rl.date>=days[i]]
        pv=stats.fisher_exact([[a[col].sum(),len(a)-a[col].sum()],[b[col].sum(),len(b)-b[col].sum()]])[1]
        row=dict(系列='実績(公開保存版優先)' if col=='hit_act' else '現行本番再現',分割開始日=jp(days[i]),前_的中=int(a[col].sum()),前_R=len(a),前_的中率=round(a[col].mean()*100,1),後_的中=int(b[col].sum()),後_R=len(b),後_的中率=round(b[col].mean()*100,1),fisher_p=round(pv,4),LR=round(2*(ll(a[col].values)+ll(b[col].values)-ll(rl[col].values)),2))
        for L,nm in LAY.items():
            qa=a[a.layer==L]; qb=b[b.layer==L]
            row[f'前_{nm}']=f'{int(qa[col].sum())}/{len(qa)}'; row[f'後_{nm}']=f'{int(qb[col].sum())}/{len(qb)}'
        cp.append(row)
cp=pd.DataFrame(cp); cp.to_csv(B+'outputs/changepoint_scan.csv',index=False,encoding='utf-8-sig')
# rolling windows by race
rw=[]
for col in ['hit_act','hit_repro']:
    for W in (36,60):
        for k in range(W,len(rl)+1):
            w=rl[col].iloc[k-W:k]
            rw.append(dict(系列=col,窓R=W,窓終了=rl.rid.iloc[k-1],窓開始=rl.rid.iloc[k-W],的中=int(w.sum()),的中率=round(w.mean()*100,1)))
rw=pd.DataFrame(rw); rw.to_csv(B+'outputs/rolling_windows.csv',index=False,encoding='utf-8-sig')
# streaks
st=[]
for col in ['hit_act','hit_repro']:
    s=rl[col].values;i=0
    while i<len(s):
        if s[i]==0:
            j=i
            while j<len(s) and s[j]==0: j+=1
            st.append(dict(系列=col,連続不的中R数=j-i,開始=rl.rid[i],終了=rl.rid[j-1])); i=j
        else: i+=1
st=pd.DataFrame(st).sort_values(['系列','連続不的中R数'],ascending=[True,False]); st.to_csv(B+'outputs/miss_streaks.csv',index=False,encoding='utf-8-sig')
print(st.groupby('系列').head(4).to_string())
# ---------------- environment
env=[]
for p,g in rl.groupby('per'):
    env.append({'期間':PN[p],'R数':len(g),'公式水分平均%':round(g.official.mean(),2),'公式<1.8%の割合%':round((g.official<1.8).mean()*100,1),'公式≥3.0%の割合%':round((g.official>=3).mean()*100,1),
      '前日帯yhat平均':round(g.yhat.mean(),2),'yhat−公式水分':round((g.yhat-g.official).mean(),2),'|yhat−公式|平均':round((g.yhat-g.official).abs().mean(),2),
      '特徴量est_moist平均':round(g.est.mean(),2),'est_moist−公式':round((g.est-g.official).mean(),2),
      '平均斤量kg':round(g.sled.mean(),1),'平均馬体重kg':round(g.body.mean(),1),'平均頭数':round(g.fld.mean(),2),'平均年齢':round(g.age.mean(),2),
      '≤3歳R割合%':round((g.layer=='Y').mean()*100,1),'≥4歳平場R割合%':round((g.layer=='O_normal').mean()*100,1),'重賞R数':int((g.layer=='O_graded').sum()),
      '三連単配当中央値':int(g.tri_yen.median()),'実績的中率%':round(g.hit_act.mean()*100,1),'再現的中率%':round(g.hit_repro.mean()*100,1)})
env=pd.DataFrame(env); env.to_csv(B+'outputs/environment_by_period.csv',index=False,encoding='utf-8-sig')
print(env.T.to_string())
# moisture band x hit
rl['oband']=rl.official.map(lambda x:'<1.8' if x<1.8 else ('1.8〜3.0未満' if x<3.0 else '≥3.0'))
mb=[]
for (p,ob),g in rl.groupby(['per','oband']):
    mb.append(dict(期間=PN[p],公式水分帯=ob,R数=len(g),実績的中=int(g.hit_act.sum()),再現的中=int(g.hit_repro.sum())))
mb=pd.DataFrame(mb); mb.to_csv(B+'outputs/moisture_band_hits.csv',index=False,encoding='utf-8-sig'); print(mb.to_string())
# yhat band vs official band mismatch
rl['yband']=rl.yhat.map(lambda x: None if pd.isna(x) else ('<1.8' if x<1.8 else ('1.8〜2.5未満' if x<2.5 else '≥2.5')))
print(pd.crosstab([rl.per],[rl.yband]))
# daily env
de=rl.groupby('date').agg(off=('official','mean'),yh=('yhat','mean'),sled=('sled','mean'),est=('est','mean')).round(2)
print(de.T.to_string())
