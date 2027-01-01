#!/usr/bin/env python3
"""取りこぼし馬の型分析: 馬単位データセット作成（保存済み出力の結合のみ。学習・再推論なし）"""
import pandas as pd, numpy as np, json, math
V='/home/workdir/banma-hyo/validations/'
OUT=V+'missed_horse_profile_20270101/'
b=pd.read_csv(V+'adjusted_time_salvage_20261228/baseline_race_outcomes.csv',encoding='utf-8-sig')
r=pd.read_csv(V+'one_hit_vs_zero_hit_20261228/_baseline_race.csv')
hl=pd.read_csv(V+'one_hit_vs_zero_hit_20261228/_horse_level_h_prev_all3.csv')
z=pd.read_pickle(V+'zero_hit_structure_deep_dive_20261228/_horses_enriched2.pkl')
# production BOX check
inb=hl[hl.in_box==1].groupby('rid').umaban.apply(lambda s: frozenset(s.astype(int)))
bs=b.set_index('rid').box.map(lambda s: frozenset(int(x) for x in str(s).split('-')))
assert (bs==inb.reindex(bs.index)).all(), 'in_box mismatch'
assert b.hit.sum()==456 and b.zero.sum()==691

h=hl[['rid','date','layer','year','umaban','horse','jockey','age','finish','score','model_rank','in_box','placed']].copy()
h['model_rank']=h.model_rank.astype(int)
zc=['rid','umaban','sled','gate','prev_sled','sled_diff','prev_bw','prev_bw_change','jockey_change','jockey_upgrade','same_prev_jockey',
    'prev_finish','prev2_finish','prev_margin','best3_margin','days_since','prev_layer','layer_change','last5_fs_std','sled_per_bw',
    'n_runners','status','prev_dnf','career_starts','prev_moisture','moisture','j_top3_sh','h_top3_sh','opp_diff','no_prev']
h=h.merge(z[zc],on=['rid','umaban'],how='left')
p4=pd.read_csv('/home/workdir/banma-v2-rebuild/share_for_lambda/phase4_time_components.csv.gz')
h=h.merge(p4[['rid','umaban','pt_prev_margin','pt_best3_margin','pt_prev_time','pt_best3_time','prev_start_moisture','prev_start_sled','red_kg']],on=['rid','umaban'],how='left')
a=pd.read_csv('/home/workdir/banma-hyo/teammate_data/banei-anauma/anauma/hit_loop/horse_features9.csv').rename(columns={'race_id':'rid'})
ac=['form_rank','form_rank_pct','iqr10','switch10','bad6_10','class_drop','class_up','ti_last1','ti_mean5','ti_best5','perf_adj5','opp5','sled_body_ratio','rest_log','nohist']
h=h.merge(a[['rid','umaban']+ac],on=['rid','umaban'],how='left')
# popularity/odds columns are intentionally not merged.

# race info
race=b[['rid','date','layer','band','moisture','year','box','hit','pay','zero']].copy()
race=race.merge(r[['rid','pays','top3set','deadheat']],on='rid',how='left')
# pre-race moisture: prevday estimate
k=pd.read_csv('/workspace/banma_band_winner_profiles/prevday_v2/kit/races.csv')[['rid','pred_prevday_moisture','prev_meeting_last_moisture']]
race=race.merge(k,on='rid',how='left')
race['prerace_moist']=race.pred_prevday_moisture
race['prerace_src']=np.where(race.pred_prevday_moisture.notna(),'kit_pred_prevday','')
bd=json.load(open('/workspace/banma_results_20261228_publish/repo/frontend/src/data/band_prevday.json'))['days']
for d,v in bd.items():
    m=(race.date==d)&race.prerace_moist.isna()
    if v.get('yhat') is not None:
        race.loc[m,'prerace_moist']=v['yhat']; race.loc[m,'prerace_src']='saved_band_prevday'
# fallback L = previous meeting day's last available official moisture
days=sorted(race.date.unique())
race['rno']=race.rid.str[-2:].astype(int)
lastm={}
for d in days:
    dd=race[(race.date==d)&race.moisture.notna()].sort_values('rno')
    lastm[d]=dd.moisture.iloc[-1] if len(dd) else np.nan
prevL={}
for i,d in enumerate(days):
    L=np.nan
    for j in range(i-1,-1,-1):
        if not np.isnan(lastm[days[j]]):
            L=lastm[days[j]]; break
    prevL[d]=L
race['prev_meeting_L']=race.date.map(prevL)
# check kit L agreement
kk=race[race.prev_meeting_last_moisture.notna()]
print('kit L vs computed prev meeting L agree', np.isclose(kk.prev_meeting_last_moisture, kk.prev_meeting_L).mean(), len(kk))
m=race.prerace_moist.isna()&race.prev_meeting_L.notna()
race.loc[m,'prerace_moist']=race.loc[m,'prev_meeting_L']; race.loc[m,'prerace_src']='fallback_prev_meeting_L'
race.loc[race.prerace_moist.isna(),'prerace_src']='none'
def band3(x):
    if pd.isna(x): return '不明'
    return '乾<1.8' if x<1.8 else ('雨1.8-2.9' if x<3.0 else '重≥3.0')
race['band_official']=race.moisture.map(band3)
race['band_prerace']=race.prerace_moist.map(band3)
print(race.prerace_src.value_counts().to_dict())
print(pd.crosstab(race.band_official, race.band_prerace))
print(race[race.date>'2026-11-07'].groupby(['date','prerace_src']).agg(n=('rid','size'),pre=('prerace_moist','first'),L=('prev_meeting_L','first')).to_string())
race['half']=race.year.astype(str)+np.where(race.date.str[5:7].astype(int)<=6,'前半','後半')
h=h.merge(race[['rid','band_official','band_prerace','half','hit','zero']],on='rid',how='left')
# box-relative
h['in_box']=h.in_box.astype(int)
h['top3']=(h.finish<=3).astype(int)
box=h[h.in_box==1].sort_values(['rid','model_rank'])
third=box.groupby('rid').tail(1).set_index('rid')
h['box3_score']=h.rid.map(third.score); h['box3_rank']=h.rid.map(third.model_rank)
h['box3_umaban']=h.rid.map(third.umaban)
h['gap_to_box3']=h.box3_score-h.score   # positive = below the 3rd box horse
h['gap_to_box3_rel']=h.gap_to_box3/h.groupby('rid').score.transform('std')
# class direction
order={'≤3歳':0,'≥4歳平場':1,'重賞':2}
h['class_dir']=h.layer.map(order)-h.prev_layer.map(order)
h['sled_per_prevbw']=h.sled/h.prev_bw
h['layoff60']=(h.days_since>=60).astype(float).where(h.days_since.notna())
h['layoff90']=(h.days_since>=90).astype(float).where(h.days_since.notna())
h['red_any']=(h.red_kg>0).astype(float).where(h.red_kg.notna())
h['gate_rel']=h.gate/h.n_runners
h.to_pickle(OUT+'horse_dataset.pkl')
race.to_csv(OUT+'race_dataset.csv',index=False)
print('horses',h.shape,'races',len(race))
