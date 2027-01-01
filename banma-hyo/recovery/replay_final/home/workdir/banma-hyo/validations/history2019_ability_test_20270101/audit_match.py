
import pandas as pd, numpy as np, json
OUT='/home/workdir/banma-hyo/validations/history2019_ability_test_20270101/'
SH='/home/workdir/banma-v2-rebuild/share_for_lambda/'
res={}
h=pd.read_csv(SH+'history_2019_2021.csv', low_memory=False)
a=pd.read_csv('/home/workdir/banma-hyo/data_dig_lambda2/outputs/a_history_2019_2022_v2.csv', low_memory=False)
a19=a[a.date<'2022']
res['hist_rows']=len(h); res['hist_races']=int(h.rid.nunique()); res['hist_horses']=int(h.horse.nunique())
res['lambda2_a_2019_2021_rows']=len(a19); res['lambda2_a_2019_2021_races']=int(a19.rid.nunique())
m=h.merge(a19, on=['rid','umaban'], how='outer', suffixes=('_h','_a'), indicator=True)
res['key_merge']=m._merge.value_counts().to_dict()
both=m[m._merge=='both']
res['name_equal_rate']=float((both.horse_h==both.horse_a).mean())
res['age_equal_rate']=float((both.age==both.pre_age).mean())
fe=(both.finish.fillna(-1)==both.post_finish.fillna(-1))
res['finish_equal_rate']=float(fe.mean())
bt=both.time_sec.notna()&both.post_time_sec.notna()
res['time_both_present']=int(bt.sum())
res['time_equal_rate_within_0.05s']=float((abs(both.time_sec-both.post_time_sec)<0.05)[bt].mean())
res['time_presence_disagree']=int((both.time_sec.notna()!=both.post_time_sec.notna()).sum())
bw=both.body_weight.notna()&both.post_body_weight.notna()
res['bw_equal_rate']=float((both.body_weight==both.post_body_weight)[bw].mean())
res['sled_equal_rate']=float((both.sled_weight==both.pre_sled_kg).mean())
by=both.assign(y=both.date_h.str[:4], fe=fe)
res['finish_equal_by_year']=by.groupby('y').fe.mean().round(4).to_dict()
dis=both[~fe][['rid','umaban','horse_h','horse_a','finish','post_finish','status','time_sec','post_time_sec']]
dis.to_csv(OUT+'audit_history_finish_disagree.csv', index=False)
m[m._merge!='both'][['rid','umaban','horse_h','horse_a','_merge','status']].to_csv(OUT+'audit_history_key_unmatched.csv', index=False)
print(dis.status.value_counts(dropna=False).head(10))
print(dis.head(8).to_string())
# birth year mapping
hk=a[['horse','birth_date','horse_key']].drop_duplicates()
res['lambda2_names']=int(hk.horse.nunique()); res['lambda2_horse_keys']=int(hk.horse_key.nunique())
dupnames=hk.groupby('horse').horse_key.nunique(); res['lambda2_names_with_multiple_birth']=int((dupnames>1).sum())
# baseline
base=pd.read_pickle('/home/workdir/banma-hyo/validations/missed_horse_profile_20270101/horse_dataset.pkl')
dig=pd.read_pickle('/home/workdir/banma-hyo/validations/dug_data_effect_20270101/horse_features.pkl')
bk=dig[['rid','umaban','horse_key','horse']].drop_duplicates(['rid','umaban'])
base=base.merge(bk, on=['rid','umaban'], how='left', suffixes=('','_d'))
res['base_rows']=len(base); res['base_rows_with_horse_key']=int(base.horse_key.notna().sum())
res['base_name_eq_dig']=float((base.horse==base.horse_d).mean())
base['birth_year']=base.horse_key.str.extract(r'_(\d{4})')[0].astype(float)
# history horses in baseline
hnames=set(h.horse.dropna()); 
bh=base.drop_duplicates('horse_key')
res['base_horses']=int(bh.horse_key.nunique())
res['base_horses_in_hist2019_2021_by_name']=int(bh.horse.isin(hnames).sum())
res['hist_horses_in_base_by_name']=int(len(hnames & set(base.horse)))
# by birth year of base horses
t=bh.assign(inh=bh.horse.isin(hnames)).groupby('birth_year').inh.agg(['count','sum'])
print(t.to_string())
t.to_csv(OUT+'audit_base_horses_in_history_by_birthyear.csv')
# rows coverage by year and layer: share of base rows whose horse appears in 2019-2021 history
base['inhist']=base.horse.isin(hnames)
cov=base.groupby([base.date.str[:4],'layer']).inhist.mean().unstack().round(4)
print(cov.to_string()); cov.to_csv(OUT+'audit_history_row_coverage_by_year_layer.csv')
# debut: first appearance in history
hh=h[(h.race_status=='held')]
first=hh.groupby('horse').date.min()
# ability
ab=pd.read_csv(SH+'ability_test/ability_test_results_v3.csv')
res['ability_rows']=len(ab); res['ability_horses']=int(ab.name.nunique())
res['ability_names_with_multiple_birth_in_lambda2']=int(ab.name.drop_duplicates().isin(dupnames[dupnames>1].index).sum())
res['ability_horses_in_base']=int(ab.name.drop_duplicates().isin(set(base.horse)).sum())
base['birth_est']=base.birth_year
ab_names=set(ab.name)
base['has_ab_name']=base.horse.isin(ab_names)
# tests before race date
abd=ab.groupby('name').date.apply(list).to_dict()
def prior(n,d):
    L=abd.get(n); 
    return 0 if L is None else int(any(x<d for x in L))
base['ab_prior']=[prior(n,d) for n,d in zip(base.horse, base.date)]
base['ab_any']=[int(n in abd) for n in base.horse]
cov2=base.groupby([base.date.str[:4],'layer'])[['ab_prior','ab_any','has_ab_name']].mean().round(4)
print(cov2.to_string()); cov2.to_csv(OUT+'audit_ability_row_coverage_by_year_layer.csv')
t2=base.drop_duplicates('horse_key').groupby('birth_year').has_ab_name.agg(['count','sum'])
print(t2.to_string()); t2.to_csv(OUT+'audit_base_horses_with_ability_by_birthyear.csv')
# ability date vs debut
json.dump(res, open(OUT+'audit_match_rates.json','w'), ensure_ascii=False, indent=1, default=str)
print(json.dumps(res, ensure_ascii=False, indent=1, default=str))
base[['rid','umaban','horse','horse_key','birth_year','date','layer','ab_prior']].to_pickle(OUT+'_base_keys.pkl')
