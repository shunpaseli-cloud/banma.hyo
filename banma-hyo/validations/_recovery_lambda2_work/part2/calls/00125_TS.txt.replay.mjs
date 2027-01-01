"use strict";
(async () => {
    const { shell, writeFile } = globalThis.__stub;
    const O = "/home/workdir/banma-hyo/validations/baseline_backfill_2019_2022_lambda2";
    const d = `#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""段階D: BOXと成績。BOXの決め方は本番と同じ（baseline_check.box_idx の規則）:
≥4歳平場 = PL確率で三連単3頭BOXの的中確率が最大の3頭（メムロボブサップがいれば必ず入れる）、≤3歳と重賞 = スコア上位3頭（メムロ強制）。
払戻は月次ZIPの三連単（同着は複数行）。600円/R。払戻の無いレース（中止など）と採点できないレースは除く。
出力: D_race_level.csv, horse_scores_2019_2026.csv（horse_scores 形式）, D_summary.csv, D_agreement.csv"""
import os, json, itertools
import numpy as np, pandas as pd
OUT=os.path.dirname(os.path.abspath(__file__)); V='/home/workdir/banma-hyo/validations'
S=pd.read_pickle(f'{OUT}/C_horse_scores_v4.pkl'); F=pd.read_pickle(f'{OUT}/B_feat_v3.pkl'); RR=pd.read_pickle(f'{OUT}/B_race_v3.pkl').set_index('rid')
P=pd.read_pickle(f'{OUT}/A_payouts.pkl'); pays={r:[(frozenset(c),y) for c,y in zip(g.combo,g.yen)] for r,g in P.groupby('rid')}
_C={n:list(itertools.combinations(range(n),3)) for n in range(3,19)}; _P=list(itertools.permutations(range(3)))
def plbox(u,must=None):
    u=np.asarray(u,float); p=np.exp(u-u.max()); p/=p.sum(); best=None
    for c in _C[len(u)]:
        if must is not None and must not in c: continue
        t=0.0
        for a,b,cc in _P:
            i,j,k=c[a],c[b],c[cc]; t+=p[i]*p[j]/max(1-p[i],1e-12)*p[k]/max(1-p[i]-p[j],1e-12)
        if best is None or t>best[0]: best=(t,c)
    return best[1]
def box_of(layer,u,s,mem):
    mi=int(np.where(mem)[0][0]) if mem.any() else None
    if layer=='≥4歳平場': return tuple(sorted(plbox(s,mi)))
    order=sorted(range(len(u)),key=lambda k:(-s[k],u[k]))
    if mi is not None: order=[mi]+[k for k in order if k!=mi]
    return tuple(sorted(order[:3]))
def band(m): return 'unk' if m!=m else ('乾<1.8' if m<1.8 else ('雨1.8-2.9' if m<3.0 else '重≥3.0'))
rows=[]; inbox=np.zeros(len(S),bool); rank=np.full(len(S),0)
for rid,g in S.groupby('rid',sort=True):
    rc=RR.loc[rid]
    if rid not in pays or len(g)<3 or not np.isfinite(g.score.values).all(): continue
    u=g.umaban.values; s=g.score.values; bi=box_of(rc.layer,u,s,g.mem.values)
    b=frozenset(int(u[k]) for k in bi); ps=pays[rid]; hp=[y for c,y in ps if c==b]
    t3=frozenset().union(*[c for c,y in ps]); dh=len(ps)>1
    inbox[g.index[list(bi)]]=True
    order=sorted(range(len(u)),key=lambda k:(-s[k],u[k])); rk=np.empty(len(u),int); rk[order]=np.arange(1,len(u)+1); rank[g.index.values]=rk
    rows.append(dict(rid=rid,date=rc.date,year=rc.date[:4],layer=rc.layer,band_prerace=band(rc.lag_moist),lag_moist=rc.lag_moist,moist_official=rc.moist_official,
        box='-'.join(map(str,sorted(b))),hit=int(bool(hp)),pay=float(sum(hp))*6 if False else float(sum(hp)),zero=int((not hp) and (not dh) and len(b&t3)==0),n_in=len(b&t3),deadheat=dh,
        top3set=json.dumps(sorted(int(x) for x in t3)),pays=json.dumps([[sorted(c),y] for c,y in ps])))
RL=pd.DataFrame(rows)
# 月次ZIPの払戻は100円あたり。600円/Rの回収率 = 払戻合計/(R×600)×100（100円で1組＝BOX6組のうち1組が当たる）
RL.to_csv(f'{OUT}/D_race_level.csv',index=False,encoding='utf-8-sig')
S['in_box']=inbox; S['pred_rank']=rank
HS=S.merge(F[['rid','umaban','age','sex_male','sex_gelding','female','sled_weight','jockey','body_weight']],on=['rid','umaban'],how='left')
HS['sex']=np.where(HS.sex_male==1,'牡',np.where(HS.sex_gelding==1,'セ','牝'))
HS=HS.rename(columns={'rid':'race_id','jockey':'jockey','body_weight':'body_weight_used'})
HS['weight_reduction']=np.nan; HS['body_weight_source']='前走の公式馬体重（月次ZIP）'; HS['prev_bw_race_id']=''
cols=['race_id','date','layer','umaban','name','age','sex','sled_weight','jockey','weight_reduction','score','pred_rank','in_box','body_weight_used','body_weight_source','prev_bw_race_id']
HS[cols].to_csv(f'{OUT}/horse_scores_2019_2026.csv',index=False,encoding='utf-8-sig')
def agg(m):
    x=RL[m]; n=len(x)
    if n==0: return dict(races=0)
    p=np.sort(x.pay.values)[::-1]
    return dict(races=n,hits=int(x.hit.sum()),hit_rate=round(x.hit.mean()*100,2),roi=round(x.pay.sum()/(n*600)*100,2),zero=int(x.zero.sum()),
        roi_ex_top3=round((x.pay.sum()-p[:3].sum())/((n-3)*600)*100,2) if n>3 else None)
out=[]
for yr in ['2019','2020','2021','2022','2020-2022','2023','2024','2025','2026','2024-2026(〜12/21)']:
    if yr=='2020-2022': ym=RL.year.isin(['2020','2021','2022'])
    elif yr.startswith('2024-2026'): ym=(RL.date>='2024-01-01')&(RL.date<='2026-12-21')
    else: ym=(RL.year==yr)
    if yr=='2026': ym=ym&(RL.date<='2026-12-21')
    out.append(dict(period=yr,slice='全体',**agg(ym)))
    for L in ['≤3歳','≥4歳平場','重賞']: out.append(dict(period=yr,slice=L,**agg(ym&(RL.layer==L))))
    for bd in ['乾<1.8','雨1.8-2.9','重≥3.0']: out.append(dict(period=yr,slice='水分帯 '+bd,**agg(ym&(RL.band_prerace==bd))))
SU=pd.DataFrame(out); SU.to_csv(f'{OUT}/D_summary.csv',index=False,encoding='utf-8-sig')
# 既存基準との一致
B=pd.read_csv(f'{V}/one_hit_vs_zero_hit_20261228/_baseline_race.csv')
M=B[['rid','layer','box','hit','pay','zero']].merge(RL[['rid','box','hit','pay']],on='rid',how='left',suffixes=('_base','_rep'))
M['year']=M.rid.str[:4]
def ov(a,b):
    if not isinstance(b,str): return np.nan
    return len(set(a.split('-'))&set(b.split('-')))
M['overlap']=[ov(a,b) for a,b in zip(M.box_base,M.box_rep)]
ag=[]
for (y,L),g in list(M.groupby(['year','layer']))+[(('全期間',L),g) for L,g in M.groupby('layer')]+[(('全期間','全体'),M)]:
    ag.append(dict(year=y,layer=L,races=len(g),matched_races=int(g.overlap.notna().sum()),box_same=int((g.overlap==3).sum()),box_same_rate=round((g.overlap==3).mean()*100,1),
        mean_overlap=round(g.overlap.mean(),3),hits_base=int(g.hit_base.sum()),hits_rep=int(np.nansum(g.hit_rep))))
AG=pd.DataFrame(ag); AG.to_csv(f'{OUT}/D_agreement.csv',index=False,encoding='utf-8-sig'); M.to_csv(f'{OUT}/D_agreement_by_race.csv',index=False,encoding='utf-8-sig')
pd.set_option('display.width',250)
print(SU.to_string(index=False)); print(AG.to_string(index=False))
`;
    await writeFile({ path: O + "/stageD_evaluate.py", contents: d });
    const r = await shell({ command: `cd ${O} && head -3 /home/workdir/banma-hyo/validations/one_hit_vs_zero_hit_20261228/_baseline_race.csv | cut -c1-300; PYTHONDONTWRITEBYTECODE=1 python3 stageD_evaluate.py 2>&1 | tail -90`, block_until_ms: 780000 });
    console.log(r.stdout.slice(-12000), r.stderr.slice(-1500));
})().catch(e => { console.error("CELLERR", e && e.message); });
