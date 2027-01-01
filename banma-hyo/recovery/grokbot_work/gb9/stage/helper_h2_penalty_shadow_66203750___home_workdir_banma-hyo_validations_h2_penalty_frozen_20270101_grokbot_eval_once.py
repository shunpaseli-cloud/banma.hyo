#!/usr/bin/env python3
"""手順3: frozen_rule.json の固定ルールで 2024年1月1日〜2026年12月21日 を1回だけ評価する。再実行は拒否する。"""
import json, os, time, datetime
import numpy as np, pandas as pd
from common import *
LOCK=OUT+'forward_eval.lock'
assert not (os.path.exists(LOCK) and '完了' in open(LOCK).read()) and not os.path.exists(OUT+'forward_summary.csv'), '前向き評価は実行済み。やり直し禁止。'
open(LOCK,'a').write(datetime.datetime.now().strftime('%Y-%m-%d %H:%M:%S JST')+' eval_once.py 開始\n')
rule=json.load(open(OUT+'frozen_rule.json'))
for k,v in rule['inputs'].items(): assert sha(v['path'])==v['sha256'], k
races,R,F,FR,base,ZB=load()
X,names=design(FR); assert names==rule['features']
# 固定係数で delta（再学習しない）
zb=FR.zb.to_numpy(float); layer=FR.layer_race.to_numpy(); Xl=np.column_stack([zb,X])
d=np.zeros(len(FR))
for L in LAYERS:
    m=rule['models'][L]; mod=(np.array(m['x_mean']),np.array(m['x_sd']),np.array(m['coef'])); t=layer==L
    d[t]=pred(mod,Xl[t])-pred(mod,np.column_stack([zb[t],np.zeros((t.sum(),X.shape[1]))]))
# 整合確認: 2023年で再学習した係数と一致
trm=np.isin(FR.half.to_numpy(),TRAIN_HALVES)
d_chk=raw_delta(FR,X,fit_models(FR,X,rule['lam'],trm)); assert np.allclose(d,d_chk)
adj=np.minimum(d/rule['delta_sd_2023']*rule['strength'],0.0)
race_date=np.array([rc['date'] for rc in races]); fw=np.where(race_date>='2024-01-01')[0]
assert len(fw)==5191 and max(race_date[fw].tolist())=='2026-12-21'
sc=assemble(ZB,FR,adj)
sub=[races[k] for k in fw]
h,p,z,z2,box=evaluate(sub,[sc[k] for k in fw])
bh,bp,bz,bz2,bbox=evaluate(sub,[base[k] for k in fw])
D=pd.DataFrame(dict(rid=[rc['rid'] for rc in sub],date=race_date[fw],layer=[rc['layer'] for rc in sub],
  hit=h,pay=p,zero=z,zero_recount=z2,box=box,base_hit=bh,base_pay=bp,base_zero=bz,base_zero_recount=bz2,base_box=bbox))
D['year']=D.date.str[:4]
RD=R.loc[D.rid]
D['half']=RD.half.values; D['band_prerace']=RD.band_prerace.values; D['prerace_src']=RD.prerace_src.values; D['band_official']=RD.band_official.values
D['box_changed']=(D.box!=D.base_box).astype(int)
D.to_csv(OUT+'forward_race_level.csv.gz',index=False)
# horse-level
hs=FR[['rid','umaban','layer_race','date','zb']].copy(); hs['delta_raw']=d; hs['penalty']=adj
hs[hs.date>='2024-01-01'].to_csv(OUT+'forward_horse_scores.csv.gz',index=False)
def met(g,pre=''):
    n=len(g); P=g[pre+'pay'] if pre else g.pay; H=g[pre+'hit'] if pre else g.hit
    top=np.sort(P.values)[::-1][:3]
    return dict(races=n,hits=int(H.sum()),hit_rate=round(H.mean()*100,2),roi=round(P.sum()/(n*600)*100,2),
      zero=int((g[pre+'zero'] if pre else g.zero).sum()),zero_recount=int((g[pre+'zero_recount'] if pre else g.zero_recount).sum()),
      roi_ex_top3=round((P.sum()-top.sum())/((n-3)*600)*100,2) if n>3 else None)
rows=[]
def add(dim,key,g):
    a=met(g); b=met(g,'base_')
    rows.append(dict(dim=dim,key=key,races=a['races'],hits=a['hits'],roi=a['roi'],zero=a['zero'],zero_recount=a['zero_recount'],roi_ex_top3=a['roi_ex_top3'],
      base_hits=b['hits'],base_roi=b['roi'],base_zero=b['zero'],base_zero_recount=b['zero_recount'],base_roi_ex_top3=b['roi_ex_top3'],
      d_hits=a['hits']-b['hits'],d_roi=round(a['roi']-b['roi'],2),d_zero=a['zero']-b['zero'],box_changed=int(g.box_changed.sum())))
add('全体','前向き',D)
for dim,col in [('層','layer'),('年','year'),('半期','half'),('水分帯(発走前)','band_prerace'),('水分帯(公式・参考)','band_official')]:
    for k,g in D.groupby(col): add(dim,k,g)
for (L,b),g in D.groupby(['layer','band_prerace']): add('層×水分帯(発走前)',f'{L}×{b}',g)
S=pd.DataFrame(rows); S.to_csv(OUT+'forward_summary.csv',index=False); print(S.to_string())
# bootstrap
rng=np.random.default_rng(20270101); ud=np.unique(D.date); gi=D.groupby('date')
ds=gi.size().reindex(ud).values*600.0; ph=gi.pay.sum().reindex(ud).values; pb=gi.base_pay.sum().reindex(ud).values
hh=gi.hit.sum().reindex(ud).values; hb=gi.base_hit.sum().reindex(ud).values
idx=rng.integers(0,len(ud),(1000,len(ud)))
droi=(ph[idx].sum(1)-pb[idx].sum(1))/ds[idx].sum(1)*100; dh=hh[idx].sum(1)-hb[idx].sum(1)
B=dict(meeting_days=len(ud),draws=1000,seed=20270101,
  d_roi_obs=round((ph.sum()-pb.sum())/ds.sum()*100,2),d_roi_mean=round(droi.mean(),2),d_roi_lo=round(np.percentile(droi,2.5),2),d_roi_hi=round(np.percentile(droi,97.5),2),p_d_roi_le0=round(float((droi<=0).mean()),3),
  d_hits_obs=int(hh.sum()-hb.sum()),d_hits_lo=float(np.percentile(dh,2.5)),d_hits_hi=float(np.percentile(dh,97.5)),p_d_hits_le0=round(float((dh<=0).mean()),3))
pd.DataFrame([B]).to_csv(OUT+'bootstrap_meeting_day.csv',index=False); print(B)
open(LOCK,'a').write(datetime.datetime.now().strftime('%Y-%m-%d %H:%M:%S JST')+' 完了\n')
