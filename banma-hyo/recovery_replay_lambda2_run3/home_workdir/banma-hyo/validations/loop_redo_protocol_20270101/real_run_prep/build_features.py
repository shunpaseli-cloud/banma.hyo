#!/usr/bin/env python3
"""ループやり直し 実データ接続: 馬ごとの発走前特徴量を作る（入力は読むだけ、出力はこのフォルダの新規ファイル）。
- h19_*: 2019〜2021年の走歴（当該レース日より前）からの出走数・3着内率・最高タイム。history2019_ability_test の build_features.py と同じ定義。
- life_*: 月次データの発走前累積 pre_career_*
- 取消・中止: d_status_history_v4 の pre_prior_*
- 制裁・事故メモ: e_incident_notes_checked_v4 の pre_prior_note_*
- 生産牧場・馬主: f_breeder_owner_prior_v4 の縮小推定3着内率
- 騎手: g_jockey_runner_all_v4 の縮小推定3着内率
- 補正持ち時計 best3: moisture_backfill の s4_time_raw_all.pkl
オッズ・人気・当日馬体重・当該レースのレース後水分は使わない。"""
import os, numpy as np, pandas as pd
OUT=os.path.dirname(os.path.abspath(__file__)); V='/home/workdir/banma-hyo/validations'; DD='/home/workdir/banma-hyo/data_dig_lambda2/outputs'
dst=f'{OUT}/horse_features_loop_redo.pkl'
if os.path.exists(dst): raise SystemExit('already exists')
S=pd.read_csv(f'{V}/moisture_backfill_2019_2022_lambda2/horse_scores_2019_2026_v4c.csv').rename(columns={'race_id':'rid'})
C=pd.read_pickle(f'{V}/moisture_backfill_2019_2022_lambda2/C_horse_scores_v5c.pkl')
T=S[['rid','date','layer','umaban','score','pred_rank','in_box']].merge(C[['rid','umaban','mem','finish','score_o']],on=['rid','umaban'],how='left')
b=pd.read_csv(f'{DD}/b_runner_prerace_attrs_2019_2026_v2.csv',low_memory=False)
b['date']=b.date.astype(str)
bk=b.drop_duplicates(['rid','umaban'])
T=T.merge(bk[['rid','umaban','horse_key','pre_career_1st','pre_career_2nd','pre_career_3rd','pre_career_starts']],on=['rid','umaban'],how='left')
print('horse_key missing',T.horse_key.isna().sum(),'of',len(T))
st=T.pre_career_starts.astype(float)
T['life_starts']=st
T['life_top3_rate']=np.where(st>0,(T.pre_career_1st+T.pre_career_2nd+T.pre_career_3rd)/st.where(st>0),np.nan)
# h19
a=pd.read_csv(f'{DD}/a_history_2019_2022_v2.csv',low_memory=False)
a=a[a.date.astype(str)<'2022'].copy()
P=pd.DataFrame(dict(horse_key=a.horse_key,date=a.date.astype(str),finish=a.post_finish,time=a.post_time_sec))
P['dt']=pd.to_datetime(P.date)
Pg={k:g.sort_values('dt') for k,g in P.groupby('horse_key')}
hs=[];ht=[];hb=[]
for k,d in zip(T.horse_key,T.date):
    g=Pg.get(k)
    if g is None: hs.append(0); ht.append(np.nan); hb.append(np.nan); continue
    p=g[g.dt<pd.Timestamp(d)]
    v=p[p.finish.notna()]
    hs.append(len(p)); ht.append(float((v.finish<=3).mean()) if len(v) else np.nan); hb.append(float(v.time.min()) if v.time.notna().any() else np.nan)
T['h19_starts']=hs; T['h19_top3_rate']=ht; T['h19_best_time']=hb
def mg(fn,cols):
    global T
    x=pd.read_csv(f'{DD}/{fn}',usecols=['rid','umaban']+cols,low_memory=False).drop_duplicates(['rid','umaban'])
    T=T.merge(x,on=['rid','umaban'],how='left')
mg('d_status_history_v4.csv',['pre_prior_dnf_n','pre_prior_starts','pre_prior_scratch_n'])
mg('e_incident_notes_checked_v4.csv',['pre_prior_note_ability_recheck_n','pre_prior_note_diagonal_n'])
mg('f_breeder_owner_prior_v4.csv',['pre_breeder_top3_rate_shrunk','pre_owner_top3_rate_shrunk'])
mg('g_jockey_runner_all_v4.csv',['pre_jockey_prior_top3_rate_shrunk'])
T['F_dnf']=-(T.pre_prior_dnf_n.fillna(0))/(T.pre_prior_starts.fillna(0)+5)
tm=pd.read_pickle(f'{V}/moisture_backfill_2019_2022_lambda2/s4_time_raw_all.pkl')
tm=tm.drop_duplicates(['rid','umaban'])
T=T.merge(tm[['rid','umaban','best3']],on=['rid','umaban'],how='left')
T['placed']=(T.finish<=3).astype(float); T.loc[T.finish.isna(),'placed']=0.0
T.to_pickle(dst)
cov=T.assign(y=T.date.str[:4]).groupby('y')[['horse_key','life_top3_rate','h19_top3_rate','pre_prior_scratch_n','pre_prior_note_diagonal_n','pre_breeder_top3_rate_shrunk','pre_jockey_prior_top3_rate_shrunk','best3','score']].apply(lambda g:g.notna().mean().round(3))
print(cov.to_string())
# 照合: 2023年以降の h19 を既存 features_history_ability と比べる
Fh=pd.read_pickle(f'{V}/history2019_ability_test_20270101/features_history_ability.pkl')
m=T.merge(Fh[['rid','umaban','h19_starts','h19_top3_rate','h19_best_time','life_top3_rate']],on=['rid','umaban'],suffixes=('','_ref'))
for c in ['h19_starts','h19_top3_rate','h19_best_time','life_top3_rate']:
    d=(m[c]-m[c+'_ref']).abs()
    print(c,'match',round(float(((d<1e-9)|(m[c].isna()&m[c+'_ref'].isna())).mean()),4),'n',len(m))
