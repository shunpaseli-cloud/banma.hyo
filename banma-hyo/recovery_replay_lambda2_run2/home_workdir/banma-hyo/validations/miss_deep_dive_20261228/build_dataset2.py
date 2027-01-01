#!/usr/bin/env python3
# past_form を本番定義（2022年以降の rid < 当該 rid の完走の finScore 平均）で付与し、レース単位テーブルを作る
import json, numpy as np, pandas as pd
OUT='/home/workdir/banma-hyo/validations/miss_deep_dive_20261228'
H=pd.read_pickle(f'{OUT}/_horses.pkl')
RL=pd.read_pickle(f'{OUT}/_races.pkl')
U=pd.read_pickle(f'{OUT}/_unified_pf.pkl')
name2key=U.groupby('name').key.first().to_dict()
H['hkey']=H.horse_key
miss=H.hkey.isna()
H.loc[miss,'hkey']=H.loc[miss,'horse'].map(name2key).fillna(H.loc[miss,'horse'])
# 全履歴（2022年〜）: unified + baseline のうち unified に無い出走
A=U[['rid','u','key','ufin','ufield','status']].rename(columns={'key':'hkey','ufin':'f','ufield':'n','u':'umaban'})
late=H[~H.rid.isin(set(U.rid))][['rid','umaban','hkey','finish','field','status']].rename(columns={'finish':'f','field':'n'})
A=pd.concat([A, late], ignore_index=True).drop_duplicates(['rid','umaban'])
print('history rows', len(A), 'late', len(late))
A=A.sort_values(['hkey','rid'])
hist={}
for k,g in A.groupby('hkey', sort=False):
    hist[k]=(g.rid.values, g.f.values.astype(float), g.n.values.astype(float))
def pf_of(k, rid):
    if k not in hist: return np.nan, 0
    r,f,n=hist[k]
    j=np.searchsorted(r, rid, side='left')
    f=f[:j]; n=n[:j]
    ok=np.isfinite(f)&(f>=1)&np.isfinite(n)&(n>=1)
    if ok.sum()==0: return np.nan, 0
    return float(np.mean(1-(f[ok]-1)/np.maximum(n[ok]-1,1))), int(ok.sum())
vals=[pf_of(k,r) for k,r in zip(H.hkey, H.rid)]
H['past_form']=[v[0] for v in vals]; H['pf_n']=[v[1] for v in vals]
chk=H.merge(U[['rid','u','pf']], left_on=['rid','umaban'], right_on=['rid','u'], how='inner')
print('pf exact match vs stored', float(((chk.past_form.fillna(-1)-chk.pf.fillna(-1)).abs()<1e-9).mean()), len(chk))
print('late pf missing rate', float(H[~H.rid.isin(set(U.rid))].past_form.isna().mean()))

# ---- レース単位 ----
R=RL[['rid','date','layer','hit','pay','box','placed','k_placed','n_placed','cat','trifecta_pay','race_no','moisture','field','deadheat','modeled']].copy()
R['year']=R.date.str[:4].astype(int)
R['month']=R.date.str[5:7].astype(int)
R['k']=R.k_placed.astype(int)
g=H.groupby('rid')
H['sd_race']=H.groupby('rid').score.transform('std')
rows=[]
for rid, gg in H.groupby('rid', sort=False):
    gg=gg.sort_values('rank')
    s=gg.score.values; n=len(s)
    sd=float(np.std(s)) or 1e-9
    box=gg[gg.in_box].sort_values('rank')
    out=gg[~gg.in_box]
    d=dict(rid=rid, n_runners=n, sd=sd)
    ss=np.sort(s)[::-1]
    d['gap12_sd']=(ss[0]-ss[1])/sd; d['gap13_sd']=(ss[0]-ss[2])/sd; d['gap23_sd']=(ss[1]-ss[2])/sd
    d['gap34_sd']=(ss[2]-ss[3])/sd if n>3 else np.nan
    d['gap35_sd']=(ss[2]-ss[4])/sd if n>4 else np.nan
    d['gap36_sd']=(ss[2]-ss[5])/sd if n>5 else np.nan
    d['top3_vs_rest_sd']=(ss[:3].mean()-ss[3:].mean())/sd if n>3 else np.nan
    # softmax エントロピー（温度=sd）
    p=np.exp((s-s.max())/sd); p=p/p.sum()
    d['entropy']=float(-(p*np.log(p)).sum()/np.log(n))
    p3=np.exp((ss[:3]-ss[0])/sd); d['top3_mass']=float(p3.sum()/np.exp((s-ss[0])/sd).sum())
    d['box_mean_score_z']=float((box.score.mean()-gg.score.mean())/sd)
    d['box_rank_sum']=int(box['rank'].sum())
    d['box_is_123']=int(list(box['rank'])==[1,2,3])
    # BOX 馬の状態
    b=box
    d['box_sled_up_max']=b.sled_diff.max(); d['box_sled_up_mean']=b.sled_diff.mean()
    d['box_sled_up30_n']=int((b.sled_diff>=30).sum()); d['box_sled_up50_n']=int((b.sled_diff>=50).sum())
    d['box_days_max']=b.days_since.max(); d['box_days_mean']=b.days_since.mean()
    d['box_layoff60_n']=int((b.days_since>=60).sum()); d['box_short7_n']=int((b.days_since<=7).sum())
    d['box_noprev_n']=int((b.has_prev!=1).sum())
    d['box_thin_n']=int((b.career_starts<=3).sum()); d['box_career_min']=b.career_starts.min(); d['box_career_mean']=b.career_starts.mean()
    d['box_prevwin_n']=int((b.prev_finish==1).sum()); d['box_prevtop3_n']=int((b.prev_finish<=3).sum())
    d['box_prevbad_n']=int((b.prev_bad==1).sum())
    d['box_age_mean']=b.age.mean(); d['box_age_max']=b.age.max()
    d['box_pf_mean']=b.past_form.mean(); d['box_pf_min']=b.past_form.min()
    d['box_jockey_change_n']=int((b.jockey_change==1).sum())
    d['box_opp_harder_mean']=b.opp_diff.mean()   # 正 = 今回の相手が前走より強い
    d['box_placed_n']=int(b.placed.sum()); d['box_failed_n']=int(3-b.placed.sum())
    # 軸（モデルスコア1位）
    ax=gg.iloc[0]
    d['axis_umaban']=int(ax.umaban); d['axis_pf']=ax.past_form; d['axis_mem']=bool(ax.mem) if pd.notna(ax.mem) else False
    d['race_mem']=bool(gg.mem.fillna(False).astype(bool).any())
    d['axis_rank_is_box']=int(ax.in_box)
    # レース全体
    d['race_noprev_share']=float((gg.has_prev!=1).mean()); d['race_thin_share']=float((gg.career_starts<=3).mean())
    d['race_prevbad_share']=float((gg.prev_bad==1).mean())
    d['race_career_mean']=float(gg.career_starts.mean()); d['race_age_mean']=float(gg.age.mean())
    d['out_prevbad_n']=int((out.prev_bad==1).sum())
    d['moist_absdiff_race']=gg.moist_absdiff.mean()
    rows.append(d)
RF=pd.DataFrame(rows)
R=R.merge(RF, on='rid', how='left', validate='1:1')
# 水分急変: 同日の前レースとの差、前日平均との差
R=R.sort_values(['date','race_no']).reset_index(drop=True)
R['moist_prev_race_same_day']=R.groupby('date').moisture.shift(1)
R['moist_jump_intraday']=(R.moisture-R.moist_prev_race_same_day).abs()
dm=R.groupby('date').moisture.mean()
dates=list(dm.index); prev={dates[i]:dm.iloc[i-1] for i in range(1,len(dates))}
R['moist_prevday_mean']=R.date.map(prev)
R['moist_jump_prevday']=(R.moisture-R.moist_prevday_mean).abs()
# 本番推奨ゲート（近似: 軸=H_prev_all3 スコア1位。メムロ出走時は推奨）
R['prod_reco']=(R.race_mem | (R.axis_pf.fillna(0.5)>=0.65))
# 期間
R['p_train2325']=R.year<=2025
R['p_learn2324']=R.year<=2024
R['p_val2025']=R.year==2025
R['p_test2026']=R.year==2026
R['p_check']=(R.date>='2025-01-01')&(R.date<='2026-11-07')
print(R.groupby(['p_learn2324','p_val2025','p_test2026','p_check']).size())
print('hits', R.hit.sum(), 'zero', (R.k==0).sum(), 'roi', R.pay.sum()/(len(R)*600)*100)
print('prod reco', R.prod_reco.sum(), R[R.prod_reco].hit.mean(), R[R.prod_reco].pay.sum()/(R.prod_reco.sum()*600)*100)
print(R.k.value_counts().sort_index())
H.to_pickle(f'{OUT}/_horses.pkl'); R.to_pickle(f'{OUT}/_race_features.pkl')
