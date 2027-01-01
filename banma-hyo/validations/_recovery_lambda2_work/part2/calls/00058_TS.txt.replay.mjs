"use strict";
(async () => {
    const { writeFile } = globalThis.__stub;
    const build = `#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""血統特徴量（point-in-time）とカバー率の確認。入力は読むだけ、出力は本フォルダのみ。
血統: data_dig_lambda2/outputs/b_runner_prerace_attrs_2019_2026_v2.csv（全出走行に父・母・母父）を主に使う。
成績: 2019〜2022年は a_history_2019_2022_v2.csv（post_finish）、2023年以降は _horses_enriched2.pkl（finish）。
各特徴量は「対象レースの日付より前」の出走だけで集計（同日は含めない）。
  ex3 = 3着内(0/1) − 3/出走頭数、exw = 勝ち − 1/出走頭数 を、(合計)/(出走数 + K) で縮小（K=20）。
  sire_t3 / sire_win / damsire_t3 / sib_t3（同じ母の他の馬、本人を除く）/ sire_band（当該水分帯での父産駒ex3 − 父産駒全体ex3、K=20）
  過去レースの水分帯は、そのレースの公式水分（過去の確定情報）で判定。当該レースの帯は発走前水分（band_prerace）。
"""
import numpy as np, pandas as pd, json
V='/home/workdir/banma-hyo/validations'; OUT=f'{V}/pedigree_20270101_lambda2'
K=20
Bv=pd.read_csv('/home/workdir/banma-hyo/data_dig_lambda2/outputs/b_runner_prerace_attrs_2019_2026_v2.csv',usecols=['rid','date','umaban','horse','horse_key','pre_sire','pre_dam','pre_damsire','pre_age'])
A=pd.read_csv('/home/workdir/banma-hyo/data_dig_lambda2/outputs/a_history_2019_2022_v2.csv',usecols=['rid','umaban','pre_field_size','post_finish','post_time_sec','post_moisture_pct'])
H=pd.read_pickle(f'{V}/zero_hit_structure_deep_dive_20261228/_horses_enriched2.pkl')[['rid','umaban','finish','status','field','moisture']]
A=A.rename(columns={'pre_field_size':'field','post_finish':'finish','post_moisture_pct':'moisture'})
A['status']=np.where(pd.to_numeric(A.finish,errors='coerce').notna(),'finished','other')
R=pd.concat([A[['rid','umaban','finish','status','field','moisture']],H],ignore_index=True)
R['umaban']=R.umaban.astype(int); Bv['umaban']=Bv.umaban.astype(int)
D=Bv.merge(R,on=['rid','umaban'],how='left')
D['fin']=pd.to_numeric(D.finish,errors='coerce')
print('status values',D.status.value_counts(dropna=False).head(8).to_dict())
D['start']=D.fin.notna()|D.status.isin(['dnf','中止','DNF'])
D['top3']=(D.fin<=3).astype(float); D['win']=(D.fin==1).astype(float)
D['field']=D.groupby('rid').start.transform('sum').where(lambda s:s>0)
D['ex3']=np.where(D.start,D.top3-3/D.field,0.0); D['exw']=np.where(D.start,D.win-1/D.field,0.0); D['n']=D.start.astype(float)
D['pband']=np.select([D.moisture<1.8,D.moisture<3.0,D.moisture>=3.0],['乾<1.8','雨1.8-2.9','重≥3.0'],'不明')
D=D[D.date<='2026-12-21'].copy()
def pit(df,keys,cols):
    """keys ごとに、日付より前の累積合計（同日除外）を返す"""
    g=df.groupby(keys+['date'],sort=True)[cols].sum().reset_index().sort_values(keys+['date'])
    c=g.groupby(keys)[cols].cumsum()-g[cols]
    c.columns=[x+'_pit' for x in cols]
    return pd.concat([g[keys+['date']],c],axis=1)
cols=['n','ex3','exw']
def addfeat(D,keys,name):
    P=pit(D,keys,cols); M=D[keys+['date']].merge(P,on=keys+['date'],how='left')
    return M['n_pit'].values,M['ex3_pit'].values,M['exw_pit'].values
n,e3,ew=addfeat(D,['pre_sire'],'sire'); D['sire_n']=n; D['sire_t3']=e3/(n+K); D['sire_win']=ew/(n+K)
n,e3,ew=addfeat(D,['pre_damsire'],'ds'); D['damsire_n']=n; D['damsire_t3']=e3/(n+K)
n,e3,ew=addfeat(D,['pre_dam'],'dam'); n2,e32,_=addfeat(D,['horse_key'],'self')
D['own_n']=n2
D['sib_n']=n-n2; D['sib_t3']=(e3-e32)/(D.sib_n+K)
# sire × 帯: 当該レースの帯は発走前（2023年以降 band_prerace）
RD=pd.read_csv(f'{V}/missed_horse_profile_20270101/race_dataset.csv',encoding='utf-8-sig')[['rid','band_prerace']]
D=D.merge(RD,on='rid',how='left')
P=D.groupby(['pre_sire','pband','date'])[['n','ex3']].sum().reset_index().sort_values(['pre_sire','pband','date'])
P[['nb','eb']]=P.groupby(['pre_sire','pband'])[['n','ex3']].cumsum().values-P[['n','ex3']].values
# 当該レース日 d・帯 b に対し、d より前の (sire, b) 累積 → 日付の asof 結合
P=P.rename(columns={'pband':'band_prerace'})[['pre_sire','band_prerace','date','nb','eb']]
# 同じ (sire, band) で、対象日以前の最後の累積行（同日行の cumsum-自身 = 前日までの値）を使う
P2=P.copy(); P2['nb_incl']=P2.nb; 
D=D.sort_values('date')
out=[]
Pg={k:g.sort_values('date') for k,g in P.groupby(['pre_sire','band_prerace'])}
nbv=np.zeros(len(D)); ebv=np.zeros(len(D))
# 当日を含めた累積（nb+n）を日付ごとに作り、対象日より前の最後の値を取る
Pfull=D.groupby(['pre_sire','pband','date'])[['n','ex3']].sum().groupby(level=[0,1]).cumsum().reset_index().rename(columns={'pband':'band_prerace','n':'cn','ex3':'ce'})
Pfull=Pfull.sort_values('date')
DD=D[['pre_sire','band_prerace','date']].reset_index()
DD=DD.sort_values('date')
DD['date_dt']=pd.to_datetime(DD.date); Pfull['date_dt']=pd.to_datetime(Pfull.date)-pd.Timedelta(days=0)
Pfull['key']=Pfull.pre_sire+'|'+Pfull.band_prerace; DD['key']=DD.pre_sire.astype(str)+'|'+DD.band_prerace.astype(str)
Pfull=Pfull.sort_values('date_dt'); DD=DD.sort_values('date_dt')
M=pd.merge_asof(DD,Pfull[['key','date_dt','cn','ce']],on='date_dt',by='key',allow_exact_matches=False)
M=M.set_index('index').loc[D.index]
D['sireband_n']=M.cn.fillna(0).values; sb=M.ce.fillna(0).values/(D.sireband_n.values+K)
D['sire_band']=sb-D.sire_t3.values
D.loc[D.band_prerace.isna()|(D.band_prerace=='不明'),'sire_band']=0.0
FEATS=['sire_t3','sire_win','damsire_t3','sib_t3','sire_band']
# 基準の出走馬にそろえる
BH=pd.read_csv(f'{V}/one_hit_vs_zero_hit_20261228/_baseline_horse_scores.csv'); BH['umaban']=BH.umaban.astype(int)
T=BH.merge(D[['rid','umaban','horse','horse_key','pre_sire','pre_dam','pre_damsire','pre_age','own_n','sire_n','damsire_n','sib_n','sireband_n']+FEATS],on=['rid','umaban'],how='left')
assert len(T)==len(BH)
print('baseline rows',len(T),'pedigree matched',T.pre_sire.notna().mean())
for f in FEATS:
    v=T[f].fillna(0.0); g=v.groupby(T.rid); mu=g.transform('mean'); sd=g.transform('std').fillna(0)
    T['z_'+f]=np.where(sd>1e-12,(v-mu)/sd.where(sd>1e-12,1),0.0)
T['z_combo']=T[['z_sire_t3','z_damsire_t3','z_sib_t3']].mean(axis=1)
g=T.groupby('rid').z_combo; sd=g.transform('std'); T['z_combo']=np.where(sd>1e-12,(T.z_combo-g.transform('mean'))/sd.where(sd>1e-12,1),0.0)
T.to_pickle(f'{OUT}/_pedigree_features.pkl'); T.drop(columns=[]).to_csv(f'{OUT}/pedigree_features.csv',index=False,encoding='utf-8-sig')
print(T[['own_n','sire_n','damsire_n','sib_n','sireband_n']+FEATS].describe().round(3).to_string())
# ---- pedigree.csv カバー率 ----
P=pd.read_csv('/home/workdir/banma-v2-rebuild/share_for_lambda/pedigree.csv')
names=set(P.horse)
T['in_pedcsv']=T.horse.isin(names)
T['year']=T.rid.str[:4]
T['fin']=T.finish if 'finish' in T else np.nan
cov=T.groupby('year').in_pedcsv.mean().round(4).to_dict()
per=(T.rid>='20240101')
res=dict(rows_all=len(T),cov_all=float(T.in_pedcsv.mean()),cov_2024_2026=float(T.in_pedcsv[per].mean()),cov_by_year=cov,
         horses_all=int(T.horse.nunique()),horses_in_pedcsv=int(T[T.in_pedcsv].horse.nunique()))
# 偏り: カバー有無で3着内率
E=pd.read_pickle(f'{V}/zero_hit_structure_deep_dive_20261228/_horses_enriched2.pkl')[['rid','umaban','finish','age','layer']]
E['umaban']=E.umaban.astype(int); T2=T.merge(E,on=['rid','umaban'],how='left')
T2['t3']=(pd.to_numeric(T2.finish,errors='coerce')<=3)
res['top3_rate_covered']=float(T2.t3[T2.in_pedcsv].mean()); res['top3_rate_uncovered']=float(T2.t3[~T2.in_pedcsv].mean())
res['cov_by_layer']=T2.groupby('layer').in_pedcsv.mean().round(4).to_dict()
# 血統の一致（b_ と pedigree.csv）
Q=T[['horse','pre_sire','pre_dam','pre_damsire']].drop_duplicates('horse').merge(P[['horse','sire','dam','dams_sire']],on='horse')
norm=lambda s:s.astype(str).str.replace(r'\\s','',regex=True)
res['pedigree_agree']=dict(n=len(Q),sire=float((norm(Q.pre_sire)==norm(Q.sire)).mean()),dam=float((norm(Q.pre_dam)==norm(Q.dam)).mean()),damsire=float((norm(Q.pre_damsire)==norm(Q.dams_sire)).mean()))
json.dump(res,open(f'{OUT}/coverage_pedcsv.json','w'),ensure_ascii=False,indent=1)
print(json.dumps(res,ensure_ascii=False,indent=1))
`;
    await writeFile({ path: O + "/build_pedigree_features.py", contents: build });
    const r2 = await shell({ command: `cd ${O} && PYTHONDONTWRITEBYTECODE=1 python3 build_pedigree_features.py 2>&1 | tail -70`, block_until_ms: 600000 });
    console.log(r2.stdout);
})().catch(e => { console.error("CELLERR", e && e.message); });
