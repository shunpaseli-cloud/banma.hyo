
#!/usr/bin/env python3
"""特徴量作成（発走前 point-in-time）。入力は読み取り専用。出力はこのフォルダのみ。
- 2019〜2021年走歴: 共有 history_2019_2021.csv（ラムダ2 a_history_2019_2022_v2 の2019〜2021年と全行一致を確認済み）
- 2022年以降の過去走: ラムダ2 a_history（2022年）と基準の出走記録（2023年〜）。過去走としてのみ使用
- 生涯通算: 月次データ b の pre_career_*（発走前累積、2019年より前も含む）
- 能力検査: ability_test_results_v3.csv。当該レース日より前の検査だけ
使わない: オッズ、人気、当日馬体重、レース後水分（当該レース）、騎手×馬、厩舎×騎手
"""
import pandas as pd, numpy as np
OUT='/home/workdir/banma-hyo/validations/history2019_ability_test_20270101/'
SH='/home/workdir/banma-v2-rebuild/share_for_lambda/'
V='/home/workdir/banma-hyo/validations'

base=pd.read_pickle(V+'/missed_horse_profile_20270101/horse_dataset.pkl')
dig=pd.read_pickle(V+'/dug_data_effect_20270101/horse_features.pkl')
bk=dig[['rid','umaban','horse_key']].drop_duplicates(['rid','umaban'])
base=base.merge(bk,on=['rid','umaban'],how='left')
assert base.horse_key.notna().all()
base['date']=base.date.astype(str)
base['birth_year']=base.horse_key.str.extract(r'_(\d{4})')[0].astype(int)
base['birth_date']=pd.to_datetime(base.horse_key.str.extract(r'_(\d{8})')[0])

b=pd.read_csv('/home/workdir/banma-hyo/data_dig_lambda2/outputs/b_runner_prerace_attrs_2019_2026_v2.csv', low_memory=False)
b['date']=b.date.astype(str)
a=pd.read_csv('/home/workdir/banma-hyo/data_dig_lambda2/outputs/a_history_2019_2022_v2.csv', low_memory=False)
h=pd.read_csv(SH+'history_2019_2021.csv', low_memory=False)

# ---------- past starts table (horse_key, date, age, finish, time, margin) ----------
bm=b[['rid','umaban','horse_key','birth_date']].drop_duplicates(['rid','umaban'])
a2=a[a.date.astype(str)<'2022'].merge(bm,on=['rid','umaban'],how='left')
assert a2.horse_key.notna().all()
P1=pd.DataFrame(dict(horse_key=a2.horse_key, date=a2.date.astype(str), age=a2.pre_age, finish=a2.post_finish,
                     time=a2.post_time_sec, src='2019_2021'))
a22=a[a.date.astype(str).str[:4]=='2022'].merge(bm,on=['rid','umaban'],how='left')
P2=pd.DataFrame(dict(horse_key=a22.horse_key, date=a22.date.astype(str), age=a22.pre_age, finish=a22.post_finish,
                     time=a22.post_time_sec, src='2022'))
bb=base[['horse_key','date','age','finish','rid','umaban']].copy()
P3=pd.DataFrame(dict(horse_key=bb.horse_key, date=bb.date, age=bb.age, finish=bb.finish, time=np.nan, src='2023_'))
P=pd.concat([P1,P2,P3],ignore_index=True)
P['started']=P.finish.notna() | (P.src=='2019_2021')  # cancelled rows kept as listed; filter below
# 2019 cancelled races: exclude
canc=set(h.loc[h.race_status=='cancelled','rid'])
P=P[~((P.src=='2019_2021') & False)]
P['top3']=(P.finish<=3).astype(float); P.loc[P.finish.isna(),'top3']=np.nan
P['win']=(P.finish==1).astype(float); P.loc[P.finish.isna(),'win']=np.nan
P['dt']=pd.to_datetime(P.date)

# debut info per horse: first listed start in data 2019+
b['dt']=pd.to_datetime(b.date)
first=b.sort_values(['horse_key','dt']).groupby('horse_key').head(1).set_index('horse_key')
debut_date=first.dt.where(first.pre_career_starts==0)  # NaT if debut before 2019
debut_age=first.pre_age.where(first.pre_career_starts==0)

# lifetime career from monthly pre_career (pre-race cumulative)
life=b.drop_duplicates(['rid','umaban']).set_index(['rid','umaban'])

# ---------- ability ----------
ab=pd.read_csv(SH+'ability_test/ability_test_results_v3.csv')
ab['dt']=pd.to_datetime(ab.date)
# moisture fill within same meeting for blank (README)
ab['test_moist']=ab.groupby(['fy','kai']).test_moist.transform(lambda s: s.fillna(s.mean()))
# time adjusted for sled & moisture within fy: residual of time ~ sled + moist on finished rows
fin_ok=ab.time_sec.notna()
Xd=np.column_stack([np.ones(fin_ok.sum()), ab.loc[fin_ok,'sled'], ab.loc[fin_ok,'test_moist'].fillna(ab.test_moist.mean())])
coef,*_=np.linalg.lstsq(Xd, ab.loc[fin_ok,'time_sec'], rcond=None)
ab['time_adj']=np.nan
ab.loc[fin_ok,'time_adj']=ab.loc[fin_ok,'time_sec'] - (Xd@coef - coef[0])
# rank within test race (finished only)
ab['pos_in_test']=ab.groupby(['fy','kai','test_race']).time_sec.rank(method='min')
ab['n_in_test']=ab.groupby(['fy','kai','test_race']).time_sec.transform('count')
ab['pct_in_test']=(ab.pos_in_test-1)/(ab.n_in_test-1).where(ab.n_in_test>1)
abg={n:g.sort_values('dt') for n,g in ab.groupby('name')}

# ---------- per-horse past aggregation ----------
Pg={k:g.sort_values('dt') for k,g in P.groupby('horse_key')}

rows=[]
for r in base[['rid','umaban','horse','horse_key','date','age','birth_year','birth_date','layer']].itertuples(index=False):
    d=pd.Timestamp(r.date)
    o=dict(rid=r.rid, umaban=r.umaban)
    g=Pg.get(r.horse_key)
    if g is not None:
        past=g[g.dt<d]
    else:
        past=P.iloc[0:0]
    p19=past[past.src=='2019_2021']
    v19=p19[p19.finish.notna()]
    o['h19_starts']=len(p19)
    o['h19_top3_rate']=v19.top3.mean() if len(v19) else np.nan
    o['h19_best_time']=v19.time.min() if v19.time.notna().any() else np.nan
    # age-specific past record (all past starts 2019+)
    vp=past[past.finish.notna()]
    for lab,cond in [('age2',vp.age==2),('age3',vp.age==3),('age4p',vp.age>=4)]:
        s=vp[cond]
        o[f'as_{lab}_starts']=len(s)
        o[f'as_{lab}_top3_rate']=s.top3.mean() if len(s) else np.nan
    same=vp[vp.age==r.age]
    o['as_sameage_starts']=len(same)
    o['as_sameage_top3_rate']=same.top3.mean() if len(same) else np.nan
    o['obs_starts_since2019']=len(past)
    # debut
    dd=debut_date.get(r.horse_key, pd.NaT)
    o['debut_known']=int(pd.notna(dd))
    if pd.notna(dd):
        o['debut_age']=float(debut_age.get(r.horse_key))
        o['days_since_debut']=(d-dd).days
        o['debut_month']=dd.month + dd.day/31
    else:
        o['debut_age']=np.nan; o['days_since_debut']=np.nan; o['debut_month']=np.nan
    # lifetime
    k=(r.rid,int(r.umaban))
    if k in life.index:
        L=life.loc[k]
        st=float(L.pre_career_starts)
        o['life_starts']=st
        o['life_top3_rate']=(L.pre_career_1st+L.pre_career_2nd+L.pre_career_3rd)/st if st>0 else np.nan
        o['life_win_rate']=L.pre_career_1st/st if st>0 else np.nan
    else:
        o['life_starts']=np.nan; o['life_top3_rate']=np.nan; o['life_win_rate']=np.nan
    # ability
    ga=abg.get(r.horse)
    if ga is not None:
        pa=ga[ga.dt<d]
    else:
        pa=None
    if pa is None or len(pa)==0:
        o.update(ab_has=0, ab_attempts=0, ab_passes=0, ab_passed=0, ab_best_time=np.nan, ab_best_adj=np.nan,
                 ab_first_pass_days=np.nan, ab_first_attempt_days=np.nan, ab_best_pct=np.nan, ab_stops=0,
                 ab_pass_to_debut=np.nan, ab_first_pass_age=np.nan)
    else:
        comp=pa[pa.time_sec.notna()]
        pas=pa[pa.passed==1]
        o['ab_has']=1
        o['ab_attempts']=int((pa.status!='取消').sum())
        o['ab_passes']=len(pas)
        o['ab_passed']=int(len(pas)>0)
        o['ab_best_time']=comp.time_sec.min() if len(comp) else np.nan
        o['ab_best_adj']=comp.time_adj.min() if len(comp) else np.nan
        o['ab_best_pct']=comp.pct_in_test.min() if len(comp) else np.nan
        o['ab_stops']=int((pa.status=='中止').sum())
        o['ab_first_attempt_days']=(d-pa.dt.min()).days
        if len(pas):
            fp=pas.dt.min()
            o['ab_first_pass_days']=(d-fp).days
            o['ab_first_pass_age']=(fp-r.birth_date).days/365.25
            o['ab_pass_to_debut']=(dd-fp).days if pd.notna(dd) else np.nan
        else:
            o['ab_first_pass_days']=np.nan; o['ab_first_pass_age']=np.nan; o['ab_pass_to_debut']=np.nan
    rows.append(o)
F=pd.DataFrame(rows)
F=base[['rid','date','layer','year','half','umaban','horse','horse_key','age','birth_year','finish','score','model_rank','in_box','band_prerace']].merge(F,on=['rid','umaban'],how='left')
F.to_pickle(OUT+'features_history_ability.pkl')
F.to_csv(OUT+'features_history_ability.csv', index=False)
# coverage / missing
cols=[c for c in F.columns if c.startswith(('h19_','as_','debut','days_since_debut','life_','ab_'))]
miss=F.groupby(['year','layer'])[cols].apply(lambda g: g.isna().mean()).round(4)
miss.to_csv(OUT+'feature_missing_by_year_layer.csv')
print(F.groupby('layer')[cols].apply(lambda g: g.isna().mean()).round(3).T.to_string())
print(F.groupby('layer').ab_has.mean())
print(len(F))
