import pandas as pd, numpy as np, pickle, sys
sys.path.insert(0,'/home/workdir/banma-v2-rebuild/experiments')
B='/home/workdir/banma-hyo/validations/'
S=pd.read_pickle(B+'jockey_and_sled_affinity_20261228/_starts_features.pkl')
print(S.groupby('band').moisture.agg(['min','max','count']))
print('fin_score chk', S[['finish','field','status','fin_score','top3','win']].drop_duplicates().head(8).to_string())
x=S[S.finished==1]; print('fs formula', np.allclose(x.fin_score, (x.field-x.finish)/(x.field-1)), S.loc[S.finished!=1,'fin_score'].describe().to_dict())
print(S.groupby('rel_b').rel.agg(['min','max']))
print(S.layer_ja.value_counts().to_dict(), S.layer.value_counts().to_dict())
Z=pd.read_pickle(B+'zero_base_raw_features_20261228/_zb_horses.pkl'); print(Z.sex.value_counts(dropna=False).to_dict())
rc=pd.read_csv('/home/workdir/banma-v2-rebuild/data_ro/racecards_20261228_20270102.csv')
print(rc.groupby(['rid']).agg(cond=('condition','first'),name=('race_name','first'),age=('age','min')).to_string())
print(rc.sex.value_counts().to_dict())
j26=sorted(S[S.date>='2026-06-01'].jockey.unique())
for a in sorted(rc.jockey_abbr.unique()):
  m=[j for j in j26 if j.startswith(a)]
  if len(m)!=1: print('JOCKEY', a, m)
hz=Z[Z.date>='2025-01-01'].groupby('horse').horse_key.nunique()
names=set(Z.horse)
nf=[h for h in rc.horse.unique() if h not in names]; print('horses not in hist', len(nf), nf[:10])
print('dup names', [h for h in rc.horse.unique() if hz.get(h,0)>1])
obj=pickle.load(open('/home/workdir/banma-v2-rebuild/experiments/frozen_candidate/NP_P2_rank_feat_bag_preprocessor.pkl','rb'))
print(type(obj), obj.keys() if isinstance(obj,dict) else '')
pp=obj['pp']; print(type(pp), len(pp.columns_), pp.columns_[-40:], getattr(pp,'pl_cols_',None))
