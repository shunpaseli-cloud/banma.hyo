import pandas as pd, numpy as np
pd.set_option('display.width',250); pd.set_option('display.max_columns',60); pd.set_option('display.max_rows',200)
B='/home/workdir/banma-hyo/validations/'
Z=pd.read_pickle(B+'zero_base_raw_features_20261228/_zb_horses.pkl')
print('rank==model_rank', (Z['rank']==Z.model_rank).mean())
print('rank from score?', (Z.groupby('rid').score.rank(ascending=False,method='min')==Z['rank']).mean())
print(Z.archetype.value_counts(), Z.archetype_code.value_counts())
print(pd.crosstab(Z.archetype, Z.placed))
print('lowj vs jockey?', Z.groupby('jockey').lowj.mean().sort_values().tail(5))
print('mem_s==mem', (Z.mem_s==Z.mem).mean())
print(Z.period.value_counts(), Z.modeled.value_counts())
# opp_strength: opponents?
Z['t3']=(Z.finish<=3).astype(float).where(Z.finish.notna(),0)
print('opp_strength corr with own career top3', Z.opp_strength.corr(Z.career_top3))
# race mean of others career?
Z['race_sum_ct']=Z.groupby('rid').h_top3_sh.transform('sum'); Z['n']=Z.groupby('rid').h_top3_sh.transform('count')
Z['others_ct']=(Z.race_sum_ct-Z.h_top3_sh)/(Z.n-1)
print('opp_strength corr others h_top3_sh', Z.opp_strength.corr(Z.others_ct))
Z['race_sum_pf']=Z.groupby('rid').past_form.transform('sum')
Z['others_pf']=(Z.race_sum_pf-Z.past_form)/(Z.n-1)
print('opp_strength corr others past_form', Z.opp_strength.corr(Z.others_pf))
print(Z[['opp_strength','others_ct','others_pf','prev_opp_strength']].describe())
# prev_opp_strength == opp_strength of previous start?
Zs=Z.sort_values(['horse_key','date','race_no'])
Zs['opp_shift']=Zs.groupby('horse_key').opp_strength.shift(1)
print('prev_opp_strength == shifted opp_strength', np.isclose(Zs.prev_opp_strength.fillna(-9),Zs.opp_shift.fillna(-9)).mean())
# does opp_strength correlate with current race outcome of opponents? check corr with opponents' current top3
Z['race_sum_t3']=Z.groupby('rid').t3.transform('sum')
Z['others_t3']=(Z.race_sum_t3-Z.t3)/(Z.n-1)
print('opp_strength corr others current top3', Z.opp_strength.corr(Z.others_t3), '; own career corr others current', Z.others_ct.corr(Z.others_t3))
print('horse_oh nunique', Z.horse_oh.nunique(), Z.horse_oh.head(3).tolist())
print(Z[['prev_bad','prev_bad_ref','prev_dnf']].apply(lambda s: s.value_counts().to_dict()))
